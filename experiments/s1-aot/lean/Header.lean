/-
Header.lean - reads a file made by translate.py, as it is given to the C compiler, and compares it with
Blocks.lean's translation.  It takes the table and the cells from the file, translates them again
with the translation that BlocksProof.lean proves right, and compares the text of all blocks,
character by character.  translate.py is then not trusted for this file.
For CheckBlocks.lean and TraceRuntime.lean.
-/
import RuntimeProof
open Aot

def tokens (s : String) : List String :=
  (s.map fun ch => if ch.isAlphanum || ch == '-' || ch == '_' then ch else ' ').splitOn " " |>.filter (· ≠ "")

/-- What `num` writes; `(cell)` and `LL` around large numbers. -/
def cellOf (t : String) : Except String Int :=
  if t = "INTPTR_MIN" then .ok (-2 ^ 63) else
  let t := if t.endsWith "LL" then (t.dropEnd 2).toString else t
  match t.toInt? with
  | some v => .ok v
  | none => .error s!"not a cell: {t}"

def between (s a b : String) : Except String String :=
  match s.splitOn a with
  | _ :: r :: more =>
    match (String.intercalate a (r :: more)).splitOn b with
    | x :: _ :: _ => .ok x
    | _ => .error s!"no {b}"
  | _ => .error s!"no {a}"

/-- CODE_END, the blocks, the `link` of Runtime.lean's `turn`, and how many cells the blocks have. -/
structure Header where
  ce : Nat
  blocks : List Blk
  link : Nat → Int → Option Nat
  cells : Nat

/-- What it accepts meets the conditions of `s1_run_correct`: `InCode`, and `CE ≤ c.N` by an assertion in s1_aot.c. -/
def check (s : String) : Except String Header := do
  let ends ← between s "enum { " " };"
  let rec find (k : String) : List String → Except String Nat
    | a :: b :: r => if a = k then match b.toNat? with | some v => .ok v | none => .error k else find k (b :: r)
    | _ => .error s!"no {k}"
  let ce ← find "CODE_END" (tokens ends)
  let count ← find "BLOCKS" (tokens ends)
  let table ← between s "block[BLOCKS + 1] = { {0, 0, 0, 0},\n" "\n};\n"
  let was := (← ((tokens (← between s "was[] = {\n" "\n};\n")).filter (· ≠ "cell")).mapM cellOf).toArray
  let rows ← (table.splitOn "\n").mapM fun l => match tokens l with
    | a :: n :: w :: _ => match a.toNat?, n.toNat?, w.toNat? with
      | some a, some n, some w => .ok (a, n, w)
      | _, _, _ => .error s!"not a row: {l}"
    | _ => .error s!"not a row: {l}"
  if count > 65535 then throw "native[] and covered[] have 16 bits"
  if rows.length ≠ count then throw s!"{rows.length} rows, {count} blocks"
  let mut at_ : Array (List Nat) := Array.replicate (ce + 1) []
  let mut n := 0
  for (a, _, _) in rows do
    n := n + 1
    if a > ce then throw s!"block {n} is outside the code"
    at_ := at_.modify a (n :: ·)
  let jump (a : Int) : String :=
    match (if 0 ≤ a then at_[a.toNat]?.getD [] else []) with
    | [n] => s!"GO({n}, {a});"
    | _ => s!"GO_ANY({num a});"
  let mut left := (← between s "};\n#else\n" "#endif").splitOn "\ncase "
  n := 0
  let mut size := 0
  let mut blocks : Array Blk := #[]
  for (a, k, w) in rows do
    n := n + 1
    -- `InCode`, and room for BEGIN's subtraction (s1_aot.c asserts the other half)
    let cells := (was.extract w (w + k)).toList
    if k = 0 ∨ cells.length ≠ k then throw s!"block {n}: its cells are not there"
    if a < 256 ∨ a + k > ce then throw s!"block {n}: outside the code"
    let texts := [true, false].map fun more =>
      let b := translate more a cells
      (b.show n jump, b.up + b.down, more)
    match left with
    | [] => throw s!"block {n} is missing"
    | got :: r =>
      let got := (if n = 1 then got else "case " ++ got)
      let got := if r.isEmpty then (got.dropEnd 1).toString else got
      match texts.find? (·.1 = got) with
      | none => throw s!"block {n}: the file has\n{got}\nnot\n{texts.head!.1}"
      | some (_, room, more) =>
        if room > 4096 then throw s!"block {n}: needs {room} cells of stack"
        blocks := blocks.push ⟨a, cells, more⟩
      left := r
    size := size + k
  if ¬ left.isEmpty then throw "text behind the last block"
  let ends := blocks.map fun b => (translate b.more b.at_ b.cells).last
  let link (n : Nat) (a : Int) : Option Nat :=
    match ends[n - 1]?, (if 0 ≤ a then at_[a.toNat]?.getD [] else []) with
    | some (.go ..), [k] | some (.branch ..), [k] => some k
    | _, _ => none
  return ⟨ce, blocks.toList, link, size⟩
