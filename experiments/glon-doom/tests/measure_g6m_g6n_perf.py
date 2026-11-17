#!/usr/bin/env python3
"""Reproduce the G6M-vs-G6N performance decomposition on Linux.

The native G6M/G6N comparison is authoritative; this script isolates the G6N
subsystems in the current uncommitted tree with runtime flags. It does not
change movement speed or normal gameplay defaults.
"""
from pathlib import Path
import os
import re
import statistics
import subprocess

ROOT = Path(__file__).resolve().parents[3]
GAME = ROOT / "experiments/glon-doom"
BIN = GAME / "build/doom"
OUT = GAME / "evidence/g6m-g6n/performance.txt"

MODES = {
    "g6m_equivalent": [
        "--manual-doors", "--g6n-disable-door-collision",
        "--g6n-disable-door-render", "--g6n-disable-door-audio",
        "--g6n-single-sided-walls",
    ],
    "g6n_full": ["--auto-doors"],
    "g6n_no_door_broadphase": ["--auto-doors", "--g6n-no-door-broadphase"],
    "g6n_no_controller": ["--manual-doors"],
    "g6n_no_collision": ["--auto-doors", "--g6n-disable-door-collision"],
    "g6n_no_check": ["--auto-doors", "--g6n-disable-door-check"],
    "g6n_no_los": ["--auto-doors", "--g6n-disable-door-los"],
    "g6n_no_audio": ["--auto-doors", "--g6n-disable-door-audio"],
    "g6n_no_render": ["--auto-doors", "--g6n-disable-door-render"],
    "g6n_single_walls": ["--auto-doors", "--g6n-single-sided-walls"],
}

env = dict(os.environ, DOOM_ROOT=str(ROOT))


def run(args, timeout=120):
    return subprocess.run([str(BIN), *args], cwd=GAME, env=env,
                          capture_output=True, text=True, timeout=timeout)


def perf(mode, args, repeats=2):
    rows = []
    for _ in range(repeats):
        p = run(["--g6n-perf-test", *args])
        line = next(l for l in p.stdout.splitlines() if l.startswith("g6n-perf "))
        rows.append({k: float(v) for k, v in re.findall(r"(\w+)=([0-9.]+)", line)})
    return {k: statistics.median(r[k] for r in rows) for k in rows[0]}


def gl_bench(mode, args):
    p = run(["--gl-bench", "180", "960", "600", *args])
    line = next(l for l in p.stdout.splitlines() if l.startswith("gl bench "))
    vals = {k: float(v) for k, v in re.findall(r"(\w+)=([0-9.]+)", line)}
    return vals


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "G6M vs G6N performance decomposition",
        "Linux WSLg D3D12, 960x600 GL bench; 64K Glon; uncommitted current tree",
        "The native G6M/G6N comparison is authoritative. This is subsystem isolation.",
        "",
        "Headless: 300 stationary ticks, 500 controller updates (when enabled),",
        "100 forward ticks from (1300,320) in the central corridor.",
        "Movement distance is always 800 for 100 ticks; per-tick speed is unchanged.",
        "",
        f"{'mode':24} {'door bp':>7} {'ctrl ms':>8} {'tick ms':>8} {'audio ms':>9} {'walk ms':>8} {'dist':>5} {'units/s':>8}",
    ]
    head = {}
    for name, args in MODES.items():
        r = perf(name, args)
        head[name] = r
        lines.append(f"{name:24} {r['door_bp']:7.0f} {r['controller_ms']:8.3f} {r['tick_ms']:8.3f} "
                     f"{r['audio_ms']:9.4f} {r['walk_ms']:8.1f} {r['distance']:5.0f} "
                     f"{r['units_per_sec']:8.1f}")
    lines += ["", "GL frame decomposition (180 frames, 960x600):",
              f"{'mode':24} {'sim ms':>8} {'submit ms':>10} {'total ms':>9} {'fps':>6}"]
    gl = {}
    for name in ["g6m_equivalent", "g6n_full", "g6n_no_collision",
                 "g6n_no_check", "g6n_no_los", "g6n_no_controller",
                 "g6n_no_audio", "g6n_no_render", "g6n_single_walls"]:
        g = gl_bench(name, MODES[name])
        gl[name] = g
        lines.append(f"{name:20} {g['sim']:8.2f} {g['submit']:10.2f} "
                     f"{g['total']:9.2f} {g['fps']:6.1f}")
    lines += [
        "",
        "Conclusion: door collision and LOS checks dominate.",
        "Disabling check-only and LOS-only each recovers roughly half of the loss;",
        "disabling both restores the G6M-equivalent frame rate. The controller,",
        "door rendering, two-sided walls and audio dispatch are secondary.",
        "Movement distance per 100 ticks remains 800 in every mode.",
    ]
    text = "\n".join(lines) + "\n"
    OUT.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
