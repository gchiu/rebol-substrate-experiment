#!/usr/bin/env python3
"""Create a small, renderable CantoFont subset from the supplied source TTF.

The distributed CantoMem "VF Cantonese Large Jyutping" file carries hinting
bytecode that FreeType rejects for every glyph (FT_Load_Char returns error 140),
so browsers draw nothing or crash while loading the 34 MB file.  No font
tooling is available in the build image, so this script performs the small
subset itself:

  * keep only the glyphs needed for the given characters (plus composite
    components and .notdef);
  * drop the broken hinting tables and tables that only reference old glyph
    ids (GSUB/GPOS/GDEF/SVG);
  * rebuild loca, hmtx, cmap (formats 4 and 12), maxp, hhea and post;
  * write long loca offsets and a fresh head.checkSumAdjustment.

Usage:
    python3 subset-canto-font.py SOURCE.ttf CHARS.txt OUT.ttf
"""

import struct
import sys


def read_tables(data):
    num = struct.unpack(">H", data[4:6])[0]
    tables = {}
    for i in range(num):
        off = 12 + 16 * i
        tag = data[off:off + 4].decode("latin1")
        _checksum, offset, length = struct.unpack(">III", data[off + 4:off + 16])
        tables[tag] = data[offset:offset + length]
    return tables


def cmap12(tables):
    cmap = tables["cmap"]
    count = struct.unpack(">H", cmap[2:4])[0]
    base = None
    for i in range(count):
        _pid, _eid, offset = struct.unpack(">HHI", cmap[4 + 8 * i:4 + 8 * i + 8])
        if struct.unpack(">H", cmap[offset:offset + 2])[0] == 12:
            base = offset
            break
    if base is None:
        raise SystemExit("no cmap format 12")
    groups = struct.unpack(">I", cmap[base + 12:base + 16])[0]

    def lookup(codepoint):
        lo, hi = 0, groups - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            start, end, gid = struct.unpack(">III", cmap[base + 16 + mid * 12:base + 28 + mid * 12])
            if codepoint < start:
                hi = mid - 1
            elif codepoint > end:
                lo = mid + 1
            else:
                return gid + codepoint - start
        return 0

    return lookup


def composite_components(glyph):
    if len(glyph) < 10 or struct.unpack(">h", glyph[0:2])[0] >= 0:
        return []
    components = []
    pos = 10
    while pos + 4 <= len(glyph):
        flags, gid = struct.unpack(">HH", glyph[pos:pos + 4])
        components.append((pos + 2, gid))
        pos += 4
        pos += 4 if flags & 0x0001 else 2
        if flags & 0x0008:
            pos += 2
        elif flags & 0x0040:
            pos += 4
        elif flags & 0x0080:
            pos += 8
        if not flags & 0x0020:
            break
    return components


def build_glyph(old_glyph, remap):
    if not old_glyph:
        return b""
    out = bytearray(old_glyph)
    for offset, old_gid in composite_components(old_glyph):
        new_gid = remap[old_gid]
        out[offset:offset + 2] = struct.pack(">H", new_gid)
    return bytes(out)


def pad4(data):
    return data + b"\0" * ((-len(data)) % 4)


def checksum(data):
    data = pad4(data)
    return sum(struct.unpack(">%dI" % (len(data) // 4), data)) & 0xFFFFFFFF


def cmap_table(mapping):
    # mapping: codepoint -> new gid
    items = sorted(mapping.items())
    bmp = [(cp, gid) for cp, gid in items if cp <= 0xFFFF]

    # format 4, one segment per codepoint plus the mandatory 0xFFFF segment
    segments = [(cp, cp, gid) for cp, gid in bmp]
    segments.append((0xFFFF, 0xFFFF, 0))
    seg_count = len(segments)
    seg_x2 = seg_count * 2
    pow2 = 1 << (seg_count.bit_length() - 1)
    search_range = pow2 * 2
    entry_selector = pow2.bit_length() - 1
    range_shift = seg_x2 - search_range
    header = struct.pack(">HHHHHHH", 4, 16 + 4 * seg_x2, 0, seg_x2, search_range, entry_selector, range_shift)
    end_codes = b"".join(struct.pack(">H", end) for _start, end, _gid in segments)
    header += end_codes + struct.pack(">H", 0)
    start_codes = b"".join(struct.pack(">H", start) for start, _end, _gid in segments)
    deltas = b"".join(struct.pack(">H", (gid - cp) & 0xFFFF) for cp, _end, gid in segments)
    range_offsets = b"\0\0" * seg_count
    fmt4 = header + start_codes + deltas + range_offsets

    # format 12, one group per codepoint
    groups = [(cp, cp, gid) for cp, gid in items]
    fmt12 = struct.pack(">HHIII", 12, 0, 16 + 12 * len(groups), 0, len(groups))
    fmt12 += b"".join(struct.pack(">III", *g) for g in groups)

    sub_offsets = []
    body = b""
    for sub in (fmt4, fmt12):
        sub_offsets.append(4 + 8 * 4 + len(body))
        body += sub
    # records: 0/3 -> fmt4, 0/4 -> fmt12, 3/1 -> fmt4, 3/10 -> fmt12
    records = [(0, 3, sub_offsets[0]), (0, 4, sub_offsets[1]),
               (3, 1, sub_offsets[0]), (3, 10, sub_offsets[1])]
    head = struct.pack(">HH", 0, len(records))
    head += b"".join(struct.pack(">HHI", *r) for r in records)
    return head + body


def main():
    if len(sys.argv) != 4:
        raise SystemExit("usage: subset-canto-font.py SOURCE.ttf CHARS.txt OUT.ttf")
    source, chars_path, output = sys.argv[1:]
    data = open(source, "rb").read()
    tables = read_tables(data)
    lookup = cmap12(tables)
    chars = open(chars_path, encoding="utf-8").read()
    chars = "".join(ch for ch in chars if ch not in "\r\n")
    chars = "".join(dict.fromkeys(chars))

    wanted = {0}
    char_gid = {}
    for ch in chars:
        gid = lookup(ord(ch))
        if gid:
            char_gid[ch] = gid
            wanted.add(gid)

    glyf = tables["glyf"]
    loca = tables["loca"]
    num_glyphs = struct.unpack(">H", tables["maxp"][4:6])[0]
    index_to_loc = struct.unpack(">h", tables["head"][50:52])[0]
    if index_to_loc == 0:
        offsets = [struct.unpack(">H", loca[2 * i:2 * i + 2])[0] * 2 for i in range(num_glyphs + 1)]
    else:
        offsets = [struct.unpack(">I", loca[4 * i:4 * i + 4])[0] for i in range(num_glyphs + 1)]

    def old_glyph(gid):
        return glyf[offsets[gid]:offsets[gid + 1]]

    # Pull in composite components.
    pending = list(wanted)
    while pending:
        gid = pending.pop()
        for _offset, component in composite_components(old_glyph(gid)):
            if component not in wanted:
                wanted.add(component)
                pending.append(component)

    ordered = sorted(wanted)
    remap = {old: new for new, old in enumerate(ordered)}

    new_glyf = bytearray()
    new_offsets = [0]
    for old_gid in ordered:
        new_glyf += pad4(build_glyph(old_glyph(old_gid), remap))
        new_offsets.append(len(new_glyf))
    new_loca = b"".join(struct.pack(">I", offset) for offset in new_offsets)

    old_hmtx = tables["hmtx"]
    new_hmtx = bytearray()
    advances = []
    lsbs = []
    for old_gid in ordered:
        advance, lsb = struct.unpack(">Hh", old_hmtx[4 * old_gid:4 * old_gid + 4])
        advances.append(advance)
        lsbs.append(lsb)
        new_hmtx += struct.pack(">Hh", advance, lsb)

    head = bytearray(tables["head"])
    head[8:12] = b"\0\0\0\0"  # checkSumAdjustment
    head[50:52] = struct.pack(">h", 1)  # long loca

    hhea = bytearray(tables["hhea"])
    hhea[34:36] = struct.pack(">H", len(ordered))
    hhea[10:12] = struct.pack(">H", max(advances))  # advanceWidthMax
    hhea[12:14] = struct.pack(">h", min(lsbs))      # minLeftSideBearing
    hhea[14:16] = struct.pack(">h", 0)              # minRightSideBearing
    hhea[16:18] = struct.pack(">h", max(advances))  # xMaxExtent

    maxp = bytearray(tables["maxp"])
    maxp[4:6] = struct.pack(">H", len(ordered))

    os2 = bytearray(tables["OS/2"])
    bmp = [ord(ch) for ch in char_gid if ord(ch) <= 0xFFFF]
    if len(os2) >= 68 and bmp:
        os2[64:66] = struct.pack(">H", min(bmp))
        os2[66:68] = struct.pack(">H", max(bmp))

    post = struct.pack(">IIhhIIIII", 0x00030000, 0, -100, 50, 0, 0, 0, 0, 0)

    out = {
        "cmap": cmap_table({ord(ch): remap[gid] for ch, gid in char_gid.items()}),
        "glyf": bytes(new_glyf),
        "head": bytes(head),
        "hhea": bytes(hhea),
        "hmtx": bytes(new_hmtx),
        "loca": new_loca,
        "maxp": bytes(maxp),
        "name": tables["name"],
        "OS/2": bytes(os2),
        "post": post,
    }

    tags = sorted(out)
    count = len(tags)
    pow2 = 1 << (count.bit_length() - 1)
    search_range = pow2 * 16
    entry_selector = pow2.bit_length() - 1
    range_shift = count * 16 - search_range
    font = bytearray(struct.pack(">IHHHH", 0x00010000, count, search_range, entry_selector, range_shift))
    offset = 12 + 16 * count
    directory = bytearray()
    payload = bytearray()
    head_offset = None
    for tag in tags:
        body = out[tag]
        directory += struct.pack(">4sIII", tag.encode("latin1"), checksum(body), offset, len(body))
        if tag == "head":
            head_offset = offset
        payload += pad4(body)
        offset += len(pad4(body))
    font += directory + payload

    if head_offset is not None:
        total = checksum(bytes(font))
        adjustment = (0xB1B0AFBA - total) & 0xFFFFFFFF
        font[head_offset + 8:head_offset + 12] = struct.pack(">I", adjustment)

    open(output, "wb").write(font)
    print("glyphs=%d chars=%d bytes=%d" % (len(ordered), len(char_gid), len(font)))


if __name__ == "__main__":
    main()
