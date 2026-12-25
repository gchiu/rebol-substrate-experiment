#!/usr/bin/env python3
"""Character data files (characters/data/XXXX.json) for characters the course lacks.

Adapted from the FSI 29/30 builder (genchars.py, 2026-12-10). Stroke geometry from
Make Me a Hanzi (graphics.txt, dictionary.txt; Arphic Public License); readings,
radicals and variants from Unicode Unihan.

  make_characters.py --src /var/tmp/glon-char-src --base BASE_WEB --overlay OVERLAY
writes OVERLAY/characters/data/XXXX.json for every Han character in
OVERLAY/lexicon-overlay.json that has no file in BASE_WEB/characters/data.
"""
import argparse, json, re, sys, zipfile
from pathlib import Path

_ap = argparse.ArgumentParser()
_ap.add_argument("--src", required=True)
_ap.add_argument("--base", required=True)
_ap.add_argument("--overlay", required=True)
ARGS = _ap.parse_args()
SRC = Path(ARGS.src)
OUT = Path(ARGS.overlay) / "characters" / "data"
DICT = {}
for line in (SRC / 'dictionary.txt').read_text(encoding='utf-8').splitlines():
    try:
        d = json.loads(line)
    except Exception:
        continue
    DICT[d['character']] = d

z = zipfile.ZipFile(SRC / 'Unihan.zip')
def unihan(name):
    out = {}
    for line in z.read(name).decode('utf-8').splitlines():
        if line.startswith('#') or not line.strip():
            continue
        cp, key, val = line.split('\t', 2)
        out.setdefault(cp, {})[key] = val
    return out
READ = unihan('Unihan_Readings.txt')
IRG = unihan('Unihan_IRGSources.txt')

RADICALS = '一丨丶丿乙亅二亠人儿入八冂冖冫几凵刀力勹匕匚匸十卜卩厂厶又口囗土士夂夊夕大女子宀寸小尢尸屮山巛工己巾干幺广廴廾弋弓彐彡彳心戈戶手支攴文斗斤方无日曰月木欠止歹殳毋比毛氏气水火爪父爻爿片牙牛犬玄玉瓜瓦甘生用田疋疒癶白皮皿目矛矢石示禾穴立竹米糸缶网羊羽老而耒耳聿肉臣自至臼舌舛舟艮色艸虍虫血行衣襾見角言谷豆豕豸貝赤走足身車辛辰辵邑酉釆里金長門阜隶隹雨靑非面革韋韭音頁風飛食首香馬骨高髟鬥鬯鬲鬼魚鳥鹵鹿麥麻黃黍黑黹黽鼎鼓鼠鼻齊齒龍龜龠'

GRAPH = {}
for line in (SRC / 'graphics.txt').read_text(encoding='utf-8').splitlines():
    try:
        d = json.loads(line)
    except Exception:
        continue
    GRAPH[d['character']] = d

SIMP = {
    '傷':'伤','匯':'汇','嚴':'严','廳':'厅','斷':'断','決':'决','灣':'湾','燙':'烫',
    '環':'环','發':'发','腳':'脚','華':'华','萬':'万','裝':'装','褲':'裤','親':'亲',
    '錶':'表','險':'险','風':'风','懶':'懒','掃':'扫','燈':'灯','盞':'盏','約':'约',
    '聞':'闻','費':'费','趕':'赶','辦':'办','連':'连','運':'运','頸':'颈','嘩':'哗',
    '爭':'争','買':'买','錢':'钱','為':'为','會':'会','對':'对','開':'开','關':'关',
    '門':'门','問':'问','間':'间','點':'点','麼':'么','雖':'虽','醫':'医',
}


def variants(cp):
    simp = trad = None
    ch = chr(int(cp[2:], 16))
    if ch in SIMP:
        return SIMP[ch], None
    for key, val in IRG.get(cp, {}).items():
        if key == 'kSimplifiedVariant':
            m = re.search(r'U\+([0-9A-F]+)', val)
            if m: simp = chr(int(m.group(1), 16))
        if key == 'kTraditionalVariant':
            m = re.search(r'U\+([0-9A-F]+)', val)
            if m: trad = chr(int(m.group(1), 16))
    return simp, trad

def build(ch, want=''):
    cp = 'U+%04X' % ord(ch)
    g = GRAPH.get(ch)
    dd = DICT.get(ch, {})
    r = READ.get(cp, {})
    i = IRG.get(cp, {})
    # the reading the lessons teach, else Unihan's first Cantonese reading
    jy = want or ((r.get('kCantonese') or '').split()[0] if r.get('kCantonese') else '')
    mandarin = r.get('kMandarin') or (dd.get('pinyin') or [None])[0]
    radical = dd.get('radical')
    if not radical:
        rs = i.get('kRSUnicode', '')
        m = re.match(r'(\d+)', rs)
        radical = RADICALS[int(m.group(1)) - 1] if m else None
    simp, trad = variants(cp)
    forms = {
        'traditional': trad or ch,
        'simplified': simp or ch,
        'colloquial': ch,
    }
    decomp = dd.get('decomposition') or None
    ety = dd.get('etymology') or None
    stroke_count = len(g['strokes']) if g else (int(i['kTotalStrokes'].split()[0]) if i.get('kTotalStrokes') else 0)
    d = {
        'char': ch,
        'codepoint': cp,
        'strokeData': bool(g),
        'strokeConvention': 'Make Me a Hanzi / Arphic Kaiti (dataset default; regional variants require review)' if g else None,
        'strokes': g['strokes'] if g else [],
        'medians': g['medians'] if g else [],
        'strokeCount': stroke_count,
        'radical': radical,
        'decomposition': decomp,
        'etymology': ety,
        'jyutping': jy,
        'mandarin': mandarin,
        'forms': forms,
        'mnemonic': None,
        'sources': (['hanzi-writer-data 2.0.1 (Make Me a Hanzi graphics)'] if g else ['Unihan metadata only', 'Unicode Unihan metadata']),
        'license': 'Arphic Public License (stroke graphics); Unicode License (Unihan metadata)',
    }
    if not g:
        d['strokeDataReason'] = 'No verified stroke geometry in Make Me a Hanzi / hanzi-writer-data 2.0.1.'
    elif not mandarin and dd:
        pass
    if mandarin is None:
        d['mandarin'] = None
    return d

if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    ov = json.loads((Path(ARGS.overlay) / "lexicon-overlay.json").read_text(encoding="utf-8"))
    chars = sorted({c for w in ov["words"] for c in re.findall(r"[\u3400-\u9fff]", w["traditional"])})
    have = Path(ARGS.base) / "characters" / "data"
    todo = [c for c in chars if not (have / ("%04X.json" % ord(c))).exists()]
    taught = {}
    for w in sorted(ov["words"], key=lambda w: len(w["traditional"])):    # single characters first
        han = re.findall(r"[\u3400-\u9fff]", w["traditional"])
        syl = [x for x in re.split(r"[^a-z0-9]+", w["jyutping"]) if x]
        if len(han) == len(syl) and w.get("pos") != "sentence":
            for c, y in zip(han, syl):
                taught.setdefault(c, y)
    for ch in todo:
        d = build(ch, taught.get(ch, ""))
        (OUT / ('%04X.json' % ord(ch))).write_text(json.dumps(d, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('wrote', len(todo), ''.join(todo))
