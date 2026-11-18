#!/usr/bin/env python3
"""Assemble a GCS scene from approved library recipes.

Only reads material recipes and metadata; it does not alter the frozen engine.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAT = ROOT / "materials"
SCENES = ROOT / "scenes"

CONFIGS = {
    "clean": {
        "scene": "gcs7-clean-laboratory",
        "room": (10.0, 8.0, 4.0),
        "materials": [
            # role, material id, repeat, normal
            ("wall", "steel-brushed", 3.0, True),
            ("floor", "floor-industrial", 4.0, True),
            ("ceiling", "aluminium-machined", 3.5, True),
            ("door", "bulkhead-recessed", 2.5, True),
            ("panel", "bulkhead-recessed", 2.0, True),
            ("bed", "steel-brushed", 2.5, True),
        ],
    },
    "worn": {
        "scene": "gcs7-worn-industrial",
        "room": (12.0, 9.0, 4.2),
        "materials": [
            ("wall", "steel-corroded", 3.5, True),
            ("floor", "floor-industrial", 3.2, True),
            ("ceiling", "vent-grille", 2.4, True),
            ("door", "door-armoured", 2.2, False),
            ("panel", "paint-worn", 2.8, False),
            ("bed", "steel-corroded", 3.0, True),
        ],
    },
    "ai-authored": {
        "scene": "gcs7-ai-authored-bay",
        "room": (9.0, 7.0, 3.8),
        "materials": [
            ("wall", "bulkhead-recessed", 2.5, True),
            ("floor", "floor-industrial", 3.6, True),
            ("ceiling", "aluminium-machined", 3.0, True),
            ("door", "door-armoured", 2.2, False),
            ("panel", "steel-brushed", 2.6, False),
            ("bed", "steel-brushed", 2.6, False),
        ],
    },
}


def extract(path):
    graphs = {}
    current = None
    for line in path.read_text().splitlines():
        if line.startswith("openktg "):
            current = line.split()[1]
            graphs[current] = [line]
        elif line.startswith(("oktg_node ", "oktg_output ")) and current:
            graphs[current].append(line)
        elif line.startswith("material "):
            break
    return graphs


def material_record(mid, meta, repeat, normal):
    s = f"material {mid} type=openktg graph={meta['graph']}"
    if normal:
        s += f" normal={meta['graph']}-normal"
    s += f" repeat={repeat:.3f}"
    return s


def main():
    kind = sys.argv[1] if len(sys.argv) > 1 else "clean"
    cfg = CONFIGS[kind]
    metas = {}
    for m in json.loads((MAT / "catalogue.json").read_text())["materials"]:
        metas[m["id"]] = m
    out = [f"scene {cfg['scene']}", f"room width={cfg['room'][0]:.1f} depth={cfg['room'][1]:.1f} height={cfg['room'][2]:.1f}",
           "spawn x=0.0 y=1.7 z=0.0 yaw=0",
           "component door 0 host=door.0 init=0",
           f"place door 0 x=0.0 y=0.0 z={-cfg['room'][1]/2:.2f} rotation=0 width=2.5",
           "component switch 0 host=switch.0 init=0",
           f"place switch 0 x={-cfg['room'][0]/2+1.8:.2f} y=1.2 z={-cfg['room'][1]/2+0.15:.2f} rotation=0 width=0.4",
           "component light 0 host=light.0 init=0",
           f"place light 0 x=0.0 y={cfg['room'][2]-0.4:.2f} z=0.0 rotation=0 width=2.2",
           "link switch 0 light 0"]
    unique = {}
    materials = []
    for mid, (role, ident, repeat, normal) in enumerate(cfg["materials"]):
        meta = metas[ident]
        blocks = extract(MAT / ident / "recipe.gcs")
        if meta["graph"] not in blocks:
            raise SystemExit(f"missing graph {meta['graph']} in {ident}")
        unique.setdefault(meta["graph"], blocks[meta["graph"]])
        if normal:
            nname = meta["graph"] + "-normal"
            if nname not in blocks:
                raise SystemExit(f"missing normal graph {nname} in {ident}")
            unique.setdefault(nname, blocks[nname])
        materials.append(material_record(mid, meta, repeat, normal))
    for block in unique.values():
        out.extend(block)
    out.extend(materials)
    roles = ["wall", "floor", "ceiling", "door", "bed", "panel"]
    # map role to material id; last occurrence wins
    role_id = {}
    for mid, (role, ident, repeat, normal) in enumerate(cfg["materials"]):
        role_id[role] = mid
    for role in roles:
        if role in role_id:
            out.append(f"surface {role} material={role_id[role]}")
    out.append("")
    text = "\n".join(out)
    SCENES.mkdir(exist_ok=True)
    path = SCENES / f"{kind}.gcs"
    path.write_text(text)
    graphs_count = len(unique)
    print(f"wrote {path} graphs={graphs_count} materials={len(materials)}")
    if graphs_count > 8:
        raise SystemExit("graph budget exceeded")


if __name__ == "__main__":
    main()
