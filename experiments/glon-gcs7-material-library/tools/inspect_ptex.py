#!/usr/bin/env python3
"""Inspect a Material Maker .ptex graph without running Material Maker.

This is an acquisition utility, not a runtime dependency. It recursively lists
node names, types, parameters and connections so source recipes can be compared
and translated manually.
"""
import json
import sys
from pathlib import Path


def walk(nodes, connections, prefix=""):
    for node in nodes:
        name = node.get("name", "?")
        kind = node.get("type", "?")
        params = node.get("parameters", {})
        print(f"{prefix}{name}  type={kind}  params={json.dumps(params, sort_keys=True)}")
        if node.get("nodes"):
            walk(node["nodes"], connections, prefix + "  ")
        for c in connections:
            if c.get("from") == name or c.get("to") == name:
                print(f"{prefix}  edge {c}")


def main():
    if len(sys.argv) != 2:
        print("usage: inspect_ptex.py FILE.ptex", file=sys.stderr)
        return 2
    data = json.loads(Path(sys.argv[1]).read_text())
    # Material Maker .ptex is normally the graph object itself; exported API
    # values wrap the graph in a JSON string field called json.
    if isinstance(data, dict) and "json" in data:
        data = json.loads(data["json"])
    print(f"name={data.get('name')} label={data.get('label')} type={data.get('type')}")
    walk(data.get("nodes", []), data.get("connections", []))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
