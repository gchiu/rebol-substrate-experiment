/-
CheckBlocks.lean HEADER... - is each file made by translate.py the one Blocks.lean gives?  Header.lean.
-/
import Header

def main (files : List String) : IO UInt32 := do
  let mut bad : UInt32 := 0
  for f in files do
    match check ((← IO.FS.readFile f).replace "\r\n" "\n") with
    | .ok h => IO.println s!"{f}: {h.blocks.length} blocks ({h.cells} cells{if h.wide then ", 64 bits only" else ""}): all as proved"
    | .error e => IO.println s!"{f}: NOT PROVED: {e}"; bad := 1
  return bad
