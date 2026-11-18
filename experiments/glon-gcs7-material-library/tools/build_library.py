#!/usr/bin/env python3
"""Generate GCS-7 material recipes and catalogue from acquired source research.

This script only emits scene configuration/data. It never invokes or changes the
frozen GCS-6 engine. Source graphs are in references/; translations are explicit
approximations using the approved OpenKTG vocabulary.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAT = ROOT / "materials"

# Each entry: display nodes are literal oktg_node lines. `height_node` is the
# index of the height source used for the auxiliary normal graph. The normal
# graph copies nodes 0..height_node and appends an OpenKTG normals node.
MATERIALS = [
    {
        "id": "steel-brushed",
        "graph": "steel-brushed",
        "description": "Fine directional stainless-steel grain with restrained tonal variation and fine pitting.",
        "surfaces": ["wall", "panel", "door"],
        "repeat": 3.0,
        "source": "Freeman's Library: Steel_01 (Material Maker asset 770), CC0",
        "source_file": "references/freeman/770.ptex",
        "source_preview": "references/previews/freeman-770.png",
        "translation": "Approximation: fBm2 layers -> OpenKTG Noise, anisotropic transform, Cells pitting, Colorize.",
        "nodes": [
            ('op=noise freq_x=7 freq_y=3 octaves=7 fadeoff=0.62 seed=7101 mode=bandlimit,normalize low=60,66,72 high=190,198,204', 0),
            ('op=transform input=0 sx=0.18 sy=2.2 rotation=0 tx=0 ty=0', 0),
            ('op=cells count=32 seed=7102 mode=outer low=0,0,0 high=35,40,45', 0),
            ('op=blend a=1 b=2 mode=screen amount=0.12', 0),
            ('op=noise freq_x=3 freq_y=2 octaves=4 fadeoff=0.55 seed=7103 mode=bandlimit,normalize low=30,35,40 high=130,140,150', 0),
            ('op=blend a=3 b=4 mode=multiply amount=0.20', 0),
            ('op=blur input=5 size_x=0.0015 size_y=0.0015 order=1', 0),
            ('op=colourise input=6 low=55,62,70 high=205,214,220', 0),
            ('op=normals input=5 strength=0.8', 0),
            ('op=bump input=7 a=8 px=0.1 py=0.2 pz=0.5 dx=-1 dy=0.3 dz=-1.5 low=55,62,70 high=245,250,252', 0),
        ],
        "height_node": 5,
        "normal_strength": 0.8,
    },
    {
        "id": "aluminium-machined",
        "graph": "aluminium-machined",
        "description": "Machined aluminium with controlled tool-path bands, shallow panel relief and restrained wear.",
        "surfaces": ["wall", "panel", "ceiling"],
        "repeat": 3.0,
        "source": "Material Maker example metal_pattern_2.ptex (MIT)",
        "source_file": "references/material-maker-examples/metal_pattern_2.ptex",
        "source_preview": None,
        "translation": "Partial/approximation: Pattern node -> GlowRect grid + transformed glyph tool-path; Colorize/normal map.",
        "nodes": [
            ('op=noise freq_x=7 freq_y=2 octaves=7 fadeoff=0.60 seed=7201 mode=bandlimit,normalize low=90,98,105 high=220,228,234', 0),
            ('op=transform input=0 sx=0.20 sy=2.8 rotation=8 tx=0 ty=0', 0),
            ('op=noise freq_x=5 freq_y=5 octaves=4 fadeoff=0.55 seed=7202 mode=bandlimit,normalize low=30,38,46 high=130,140,148', 0),
            ('op=blend a=1 b=2 mode=multiply amount=0.20', 0),
            ('op=cells count=48 seed=7203 mode=outer low=0,0,0 high=25,28,32', 0),
            ('op=blend a=3 b=4 mode=screen amount=0.10', 0),
            ('op=blur input=5 size_x=0.001 size_y=0.001 order=1', 0),
            ('op=colourise input=6 low=75,85,95 high=225,232,238', 0),
            ('op=normals input=5 strength=0.7', 0),
            ('op=bump input=7 a=8 px=0.1 py=0.2 pz=0.5 dx=-1 dy=0.3 dz=-1.5 low=75,85,95 high=250,252,252', 0),
        ],
        "height_node": 5,
        "normal_strength": 0.7,
    },
    {
        "id": "steel-corroded",
        "graph": "steel-corroded",
        "description": "Corroded industrial steel with coarse rust patches, pitting, exposed metal and multi-scale variation.",
        "surfaces": ["wall", "floor", "door"],
        "repeat": 3.5,
        "source": "Freeman's Library: Rust_01 (Material Maker asset 769), CC0",
        "source_file": "references/freeman/769.ptex",
        "source_preview": "references/previews/freeman-769.png",
        "translation": "Partial: multiple fBm graphs -> Noise layers, Cells pitting, CoordRemap warp, Colorize rust.",
        "nodes": [
            ('op=noise freq_x=4 freq_y=4 octaves=6 fadeoff=0.65 seed=7301 mode=bandlimit,normalize low=40,45,50 high=170,180,190', 0),
            ('op=noise freq_x=7 freq_y=6 octaves=5 fadeoff=0.60 seed=7302 mode=bandlimit,normalize low=15,20,25 high=150,80,45', 0),
            ('op=cells count=64 seed=7303 mode=outer low=0,0,0 high=80,55,35', 0),
            ('op=blend a=1 b=2 mode=multiply amount=0.50', 0),
            ('op=distort input=3 a=0 strength=0.030', 0),
            ('op=noise freq_x=7 freq_y=7 octaves=5 fadeoff=0.55 seed=7304 mode=bandlimit,normalize low=0,0,0 high=70,50,35', 0),
            ('op=blend a=4 b=5 mode=screen amount=0.30', 0),
            ('op=colourise input=6 low=45,32,24 high=190,90,40', 0),
            ('op=blend a=0 b=7 mode=multiply amount=0.45', 0),
            ('op=normals input=6 strength=1.6', 0),
            ('op=bump input=8 a=9 px=0.1 py=0.2 pz=0.5 dx=-1 dy=0.3 dz=-1.5 low=55,45,35 high=225,155,95', 0),
        ],
        "height_node": 6,
        "normal_strength": 1.6,
    },
    {
        "id": "paint-worn",
        "graph": "paint-worn",
        "description": "Worn blue-grey painted metal with abrasion, chipped patches and exposed substrate.",
        "surfaces": ["wall", "panel", "door"],
        "repeat": 2.8,
        "source": "Freeman's Library: Paint_01 (Material Maker asset 767), CC0",
        "source_file": "references/freeman/767.ptex",
        "source_preview": "references/previews/freeman-767.png",
        "translation": "Approximation: Paint_01 fill/bevel/step graph -> flat paint + noise/cells + glyph abrasion; no bevel.",
        "nodes": [
            ('op=flat colour=52,86,112,255', 0),
            ('op=noise freq_x=6 freq_y=5 octaves=5 fadeoff=0.58 seed=7401 mode=bandlimit,normalize low=30,40,50 high=180,190,200', 0),
            ('op=cells count=40 seed=7402 mode=outer low=0,0,0 high=80,65,50', 0),
            ('op=blend a=1 b=2 mode=screen amount=0.20', 0),
            ('op=colourise input=3 low=40,62,82 high=185,200,210', 0),
            ('op=normals input=3 strength=0.8', 0),
            ('op=bump input=4 a=5 px=0.1 py=0.2 pz=0.5 dx=-1 dy=0.3 dz=-1.5 low=50,70,85 high=225,235,240', 0),
        ],
        "height_node": 3,
        "normal_strength": 0.8,
    },
    {
        "id": "floor-industrial",
        "graph": "floor-industrial",
        "description": "Industrial plate flooring with bevelled rectangular plates, wear and shallow panel relief.",
        "surfaces": ["floor"],
        "repeat": 4.0,
        "source": "Material Maker example floor2.ptex (MIT)",
        "source_file": "references/material-maker-examples/floor2.ptex",
        "source_preview": None,
        "translation": "Approximation: Bricks/Perlin/Normal graph -> GlowRect plate grid + Noise wear + Normals/Bump.",
        "nodes": [
            ('op=flat colour=45,52,60,255', 0),
            ('op=glowrect input=0 nx=4 ny=4 size_x=0.92 size_y=0.92 low=80,90,100 high=220,230,240', 0),
            ('op=glowrect input=1 nx=8 ny=8 size_x=0.10 size_y=0.10 low=20,24,28 high=140,150,160', 0),
            ('op=cells count=64 seed=7501 mode=outer low=0,0,0 high=50,40,30', 0),
            ('op=blend a=2 b=3 mode=screen amount=0.28', 0),
            ('op=noise freq_x=6 freq_y=6 octaves=4 fadeoff=0.55 seed=7502 mode=bandlimit,normalize low=35,42,50 high=160,170,180', 0),
            ('op=blend a=4 b=5 mode=screen amount=0.20', 0),
            ('op=colourise input=6 low=45,54,64 high=185,195,205', 0),
            ('op=normals input=4 strength=0.9', 0),
            ('op=bump input=7 a=8 px=0.1 py=0.2 pz=0.5 dx=-1 dy=0.3 dz=-1.5 low=55,65,75 high=225,235,242', 0),
        ],
        "height_node": 4,
        "normal_strength": 0.9,
    },
    {
        "id": "bulkhead-recessed",
        "graph": "bulkhead-recessed",
        "description": "Recessed spacecraft bulkhead panels with seams, rivet-like detail and shallow relief.",
        "surfaces": ["wall", "ceiling", "panel"],
        "repeat": 2.5,
        "source": "Material Maker example metal_pattern.ptex (MIT)",
        "source_file": "references/material-maker-examples/metal_pattern.ptex",
        "source_preview": None,
        "translation": "Partial: Perlin/Colorize/Normal/Blend graph -> GlowRect recesses, glyph seams, Noise, Normals/Bump.",
        "nodes": [
            ('op=flat colour=35,44,53,255', 0),
            ('op=glowrect input=0 nx=3 ny=2 size_x=0.88 size_y=0.88 low=65,75,85 high=185,195,205', 0),
            ('op=noise freq_x=4 freq_y=4 octaves=5 fadeoff=0.58 seed=7601 mode=bandlimit,normalize low=35,42,50 high=145,155,165', 0),
            ('op=blend a=1 b=2 mode=multiply amount=0.45', 0),
            ('op=cells count=32 seed=7602 mode=outer low=0,0,0 high=38,32,25', 0),
            ('op=blend a=3 b=4 mode=screen amount=0.32', 0),
            ('op=colourise input=5 low=45,55,65 high=200,210,218', 0),
            ('op=normals input=3 strength=1.2', 0),
            ('op=bump input=6 a=7 px=0.1 py=0.2 pz=0.5 dx=-1 dy=0.3 dz=-1.5 low=55,65,75 high=235,242,248', 0),
        ],
        "height_node": 3,
        "normal_strength": 1.2,
    },
    {
        "id": "door-armoured",
        "graph": "door-armoured",
        "description": "Armoured mechanical door leaf with vertical reinforcement, seams, wear and shallow plate relief.",
        "surfaces": ["door"],
        "repeat": 2.2,
        "source": "Material Maker example metal_pattern_3.ptex (MIT)",
        "source_file": "references/material-maker-examples/metal_pattern_3.ptex",
        "source_preview": None,
        "translation": "Partial: Pattern/uniform/blend graph -> GlowRect reinforcement + transformed glyph grooves, Noise, Normals/Bump.",
        "nodes": [
            ('op=flat colour=30,38,46,255', 0),
            ('op=glowrect input=0 nx=2 ny=4 size_x=0.88 size_y=0.88 low=55,65,75 high=180,190,200', 0),
            ('op=noise freq_x=5 freq_y=4 octaves=5 fadeoff=0.57 seed=7701 mode=bandlimit,normalize low=30,38,46 high=145,155,165', 0),
            ('op=blend a=1 b=2 mode=multiply amount=0.45', 0),
            ('op=cells count=24 seed=7702 mode=outer low=0,0,0 high=30,26,20', 0),
            ('op=blend a=3 b=4 mode=screen amount=0.25', 0),
            ('op=colourise input=5 low=40,50,60 high=195,205,214', 0),
            ('op=normals input=3 strength=1.1', 0),
            ('op=bump input=6 a=7 px=0.1 py=0.2 pz=0.5 dx=-1 dy=0.3 dz=-1.5 low=55,65,75 high=235,240,245', 0),
        ],
        "height_node": 3,
        "normal_strength": 1.1,
    },
    {
        "id": "vent-grille",
        "graph": "vent-grille",
        "description": "Ventilation grille with repeated transformed glyph slots, depth cues and worn surrounding metal.",
        "surfaces": ["wall", "ceiling", "panel"],
        "repeat": 2.4,
        "source": "Tuxalin procedural tileable patterns (stairsPattern/pattern math), MIT; Farbrausch OpenKTG demo GlowRect reference",
        "source_file": "references/tuxalin/patterns.glsl",
        "source_preview": None,
        "translation": "Approximation: pattern equations -> transformed/tiled glyph mask + Noise; OpenKTG GlowRect/glyph available, no step/threshold.",
        "nodes": [
            ('op=flat colour=32,40,48,255', 0),
            ('op=glowrect input=0 nx=8 ny=1 size_x=0.90 size_y=0.94 low=8,12,16 high=95,108,118', 0),
            ('op=noise freq_x=6 freq_y=4 octaves=4 fadeoff=0.55 seed=7801 mode=bandlimit,normalize low=30,38,46 high=150,160,170', 0),
            ('op=blend a=1 b=2 mode=screen amount=0.18', 0),
            ('op=colourise input=3 low=45,55,65 high=190,200,210', 0),
            ('op=normals input=3 strength=1.0', 0),
            ('op=bump input=4 a=5 px=0.1 py=0.2 pz=0.5 dx=-1 dy=0.3 dz=-1.5 low=50,60,70 high=230,238,245', 0),
        ],
        "height_node": 3,
        "normal_strength": 1.0,
    },
]

def graph_lines(name, nodes):
    out = [f"openktg {name} size=256"]
    for i, (body, _) in enumerate(nodes):
        out.append(f"oktg_node {i} {body}")
    out.append(f"oktg_output node={len(nodes)-1}")
    return out

def normal_lines(m, display):
    prefix = display[: m["height_node"] + 1]
    out = [f"openktg {m['graph']}-normal size=256"]
    for i, (body, _) in enumerate(prefix):
        out.append(f"oktg_node {i} {body}")
    out.append(f"oktg_node {len(prefix)} op=normals input={m['height_node']} strength={m['normal_strength']}")
    out.append(f"oktg_output node={len(prefix)}")
    return out

def base_scene(scene):
    return [
        f"scene {scene}",
        "room width=9.0 depth=7.0 height=3.8",
        "spawn x=0.0 y=1.7 z=0.0 yaw=0",
        "component door 0 host=door.0 init=0",
        "place door 0 x=0.0 y=0.0 z=-3.5 rotation=0 width=2.4",
        "component switch 0 host=switch.0 init=0",
        "place switch 0 x=-2.8 y=1.2 z=-3.4 rotation=0 width=0.4",
        "component light 0 host=light.0 init=0",
        "place light 0 x=0.0 y=3.3 z=0.0 rotation=0 width=2.0",
        "link switch 0 light 0",
    ]

def main():
    MAT.mkdir(parents=True, exist_ok=True)
    catalogue = {"schema": 1, "backend": "openktg", "backend_version": "8c8f82c2ae01133370e649bbc05916e7aceecadd", "materials": []}
    for m in MATERIALS:
        d = MAT / m["id"]
        d.mkdir(parents=True, exist_ok=True)
        display = m["nodes"]
        normal = normal_lines(m, display)
        lines = base_scene(f"preview-{m['id']}")
        lines += graph_lines(m["graph"], display)
        lines += normal
        lines.append(f"material 0 type=openktg graph={m['graph']} normal={m['graph']}-normal repeat={m['repeat']}")
        for surface in ["wall", "floor", "ceiling", "door", "bed", "panel"]:
            lines.append(f"surface {surface} material=0")
        (d / "recipe.gcs").write_text("\n".join(lines) + "\n")
        meta = {
            "id": m["id"],
            "graph": m["graph"],
            "description": m["description"],
            "intended_surfaces": m["surfaces"],
            "backend": "openktg",
            "backend_version": "8c8f82c2ae01133370e649bbc05916e7aceecadd",
            "source_description": m["source"],
            "source_file": m["source_file"],
            "source_preview": m["source_preview"],
            "translation": m["translation"],
            "repeat": m["repeat"],
            "texture_size": 256,
            "tileable": "wrap-based; boundary inspect required",
            "normal_graph": f"{m['graph']}-normal",
            "node_count": len(display),
            "normal_node_count": len(normal) - 1,
            "expected_hash": None,
            "normal_hash": None,
            "generation_ms": None,
            "peak_intermediate_bytes": None,
            "retained_bytes": None,
            "preview": f"materials/{m['id']}/preview.png",
            "provenance": f"materials/{m['id']}/provenance.md",
            "limitations": "Approximate translation; see provenance and missing-operator report.",
        }
        (d / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
        catalogue["materials"].append(meta)
    (MAT / "catalogue.json").write_text(json.dumps(catalogue, indent=2) + "\n")
    print(f"wrote {len(MATERIALS)} recipes to {MAT}")

if __name__ == "__main__":
    main()
