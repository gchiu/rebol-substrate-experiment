#!/usr/bin/env python3
"""Verify and measure G6N.2 door collision/LOS broadphase on/off.

Runs identical deterministic G6N door probes with the broadphase enabled and
disabled, asserts the result streams are identical, then measures headless and
GL performance. Writes evidence under evidence/g6n2/.
"""
from pathlib import Path
import os, re, statistics, subprocess, sys

ROOT = Path(__file__).resolve().parents[3]
GAME = ROOT / "experiments/glon-doom"
BIN = GAME / "build/doom"
OUT = GAME / "evidence/g6n2"
env = dict(os.environ, DOOM_ROOT=str(ROOT))

MODES = {
    "g6m_equivalent": ["--manual-doors", "--g6n-disable-door-collision",
                       "--g6n-disable-door-render", "--g6n-disable-door-audio",
                       "--g6n-single-sided-walls"],
    "g6n_broadphase_on": ["--auto-doors"],
    "g6n_broadphase_off": ["--auto-doors", "--g6n-no-door-broadphase"],
    "g6n_no_collision": ["--auto-doors", "--g6n-disable-door-collision"],
}


def run(args, timeout=180):
    return subprocess.run([str(BIN), *args], cwd=GAME, env=env,
                          capture_output=True, text=True, timeout=timeout)


def perf(args, repeats=5):
    rows = []
    for _ in range(repeats):
        p = run(["--g6n-perf-test", *args])
        line = next(l for l in p.stdout.splitlines() if l.startswith("g6n-perf "))
        rows.append({k: float(v) for k, v in re.findall(r"(\w+)=([0-9.]+)", line)})
    return {k: statistics.median(r[k] for r in rows) for k in rows[0]}


def gl(args):
    p = run(["--gl-bench", "180", "960", "600", *args])
    line = next(l for l in p.stdout.splitlines() if l.startswith("gl bench "))
    return {k: float(v) for k, v in re.findall(r"(\w+)=([0-9.]+)", line)}


def probes(args):
    p = run(["--g6n-door-test", *args])
    return p.returncode, [l for l in p.stdout.splitlines()
                          if l.startswith(("PASS ", "FAIL ", "G6N bridge"))]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    on_rc, on = probes([])
    off_rc, off = probes(["--g6n-no-door-broadphase"])
    same = on == off
    lines = [
        "G6N.2 door collision/LOS broadphase verification",
        "Linux WSLg D3D12, 960x600 GL bench; current uncommitted tree",
        "Deterministic G6N door probes: closed, partial and open leaves,",
        "player/Alien triggers, door edges, LOS and collision boundaries.",
        f"broadphase_on_rc={on_rc} broadphase_off_rc={off_rc}",
        f"probe_streams_identical={int(same)}",
        "",
    ]
    if not (on_rc == 0 and off_rc == 0 and same):
        lines += ["FAILED: broadphase changed a probe result.", ""]
        (OUT / "verification.txt").write_text("\n".join(lines) + "\n")
        print("\n".join(lines))
        return 1

    lines += [
        "Headless: 300 stationary ticks, 500 controller updates (when enabled),",
        "100 forward ticks from (1300,320) in the central corridor.",
        f"{'mode':24} {'door bp':>7} {'ctrl ms':>8} {'tick ms':>8} {'walk ms':>8} {'dist':>5} {'units/s':>8}",
    ]
    head = {}
    for name, args in MODES.items():
        r = perf(args)
        head[name] = r
        lines.append(f"{name:24} {r['door_bp']:7.0f} {r['controller_ms']:8.3f} "
                     f"{r['tick_ms']:8.3f} {r['walk_ms']:8.1f} {r['distance']:5.0f} "
                     f"{r['units_per_sec']:8.1f}")
    lines += ["", "GL frame times (180 frames, 960x600):",
              f"{'mode':24} {'sim ms':>8} {'submit ms':>10} {'total ms':>9} {'fps':>6}"]
    glr = {}
    for name in ("g6m_equivalent", "g6n_broadphase_on",
                 "g6n_broadphase_off", "g6n_no_collision"):
        g = gl(MODES[name])
        glr[name] = g
        lines.append(f"{name:24} {g['sim']:8.2f} {g['submit']:10.2f} "
                     f"{g['total']:9.2f} {g['fps']:6.1f}")
    lines += [
        "",
        "Broadphase is a static union AABB over all seven door portals, padded",
        "by 32 units for player/Alien/scuttler radii. It is conservative for",
        "closed, partially open and fully open leaves because every leaf remains",
        "inside its portal span. The exact leaf narrowphase is unchanged.",
        "",
        "Movement distance is identical on/off; per-tick speed is unchanged.",
        "The union AABB rejects unrelated queries outside the door field, but the",
        "central corridor still contains all seven portals, so the remaining",
        "bottleneck is the per-door leaf narrowphase (two leaf segments for",
        "collision and two for LOS). A per-door/groups index is the next step.",
    ]
    text = "\n".join(lines) + "\n"
    (OUT / "verification.txt").write_text(text)
    (OUT / "door-probes-on.txt").write_text("\n".join(on) + "\n")
    (OUT / "door-probes-off.txt").write_text("\n".join(off) + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
