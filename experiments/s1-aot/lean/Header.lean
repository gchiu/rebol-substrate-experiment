/-
Header.lean - is a file made by translate.py, as it is given to the C compiler, the one that Blocks.lean
gives?  It takes the table and the cells from the file, makes the whole file again from them with
the translation that BlocksProof.lean proves right, and wants the same text, character by character.
How the table was read does not matter then: what C reads is what was written here, by `num` and `row`.
translate.py is not trusted for this file.
For CheckBlocks.lean and TraceRuntime.lean.
-/
import RuntimeProof
import Inside
open Aot

/-- What the theorems need, and what turn needs to know: CODE_END, the blocks, `link`. -/
structure Header where
  ce : Nat
  blocks : List Blk
  link : Nat → Int → Option Nat
  cells : Nat
  wide : Bool                                              -- for cells of 64 bits only
  inCode : InCode blocks ce                                -- for `s1_run_correct`; `CE ≤ c.N` is an assertion in s1_aot.c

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

def natOf (t : String) : Except String Nat := match t.toNat? with | some v => .ok v | none => .error s!"not a number: {t}"

def hexDigits (s : String) : Bool := s.length > 0 && s.all fun ch => ch.isDigit || ('a' ≤ ch && ch ≤ 'f')

def sixteens : Nat → List String → List (List String)
  | 0, _ => []
  | _, [] => []
  | n + 1, l => l.take 16 :: sixteens n (l.drop 16)

def firstDifference (a b : String) : String := Id.run do
  let mut n := 0
  for (x, y) in (a.splitOn "\n").zip (b.splitOn "\n") do
    n := n + 1
    if x ≠ y then return s!"line {n} of the file is\n{x}\nnot\n{y}"
  return s!"the file has {(a.splitOn "\n").length} lines, not {(b.splitOn "\n").length}"

def good (ce : Nat) (b : Blk) : Bool := decide (256 ≤ b.at_ ∧ b.stop ≤ ce ∧ b.cells ≠ [])

theorem good_inCode {ce : Nat} {l : List Blk} (h : l.all (good ce) = true) : InCode l ce := by
  intro n b hb
  have := List.all_eq_true.mp h b (List.mem_of_getElem? hb)
  simpa [good] using this

def check (s : String) : Except String Header := do
  let id ← between s "#define S1_AOT_ID \"" "\"\n"
  if ¬ (hexDigits id ∧ id.length = 16) then throw "no id"
  let ends ← (tokens (← between s "enum { " " };")).filterMapM fun t => return t.toNat?
  let [ce, evaluator, count, images] := ends | throw "enum: not four numbers"
  let names ← ((← between s "image[] = { " " };\n").splitOn "}, {").mapM fun t => match tokens t with
    | [n, e] => return (n, ← natOf e)
    | _ => .error s!"not an image: {t}"
  let table ← between s "block[BLOCKS + 1] = { {0, 0, 0, 0},\n" "\n};\n"
  let was := (← ((tokens (← between s "was[] = {\n" "\n};\n")).filter (· ≠ "cell")).mapM cellOf).toArray
  let rows ← (table.splitOn "\n").mapM fun l => match tokens l with
    | [a, n, w, i] => return (← natOf a, ← natOf n, ← natOf w, i)
    | _ => .error s!"not a row: {l}"
  if count > 65535 then throw "native[] and covered[] have 16 bits"
  if rows.length ≠ count then throw s!"{rows.length} rows, {count} blocks"
  let mut at_ : Array (List Nat) := Array.replicate (ce + 1) []
  let mut n := 0
  for (a, k, w, i) in rows do
    n := n + 1
    if a > ce then throw s!"block {n} is outside the code"
    if w + k > was.size then throw s!"block {n}: its cells are not there"
    if ¬ (i.startsWith "0x" ∧ hexDigits (i.drop 2).toString) then throw s!"block {n}: images"
    at_ := at_.modify a (n :: ·)
  let jump (a : Int) : String :=
    match (if 0 ≤ a then at_[a.toNat]?.getD [] else []) with
    | [n] => s!"GO({n}, {a});"
    | _ => s!"GO_ANY({num a});"
  let has := (← between s "};\n#else\n" "\n#endif").splitOn "\ncase "
  if has.length ≠ count then throw s!"{has.length} cases, {count} blocks"
  let mut blocks : Array Blk := #[]
  let mut texts : Array String := #[]
  let mut size := 0
  n := 0
  for ((a, k, w, _), got) in rows.zip has do
    n := n + 1
    let cells := (was.extract w (w + k)).toList
    let got := if n = 1 then got else "case " ++ got
    let make (more : Bool) := translate more a cells
    let more := (make true).show n jump = got
    let b := make more
    if b.up + b.down > 4096 then throw s!"block {n}: needs {b.up + b.down} cells of stack"        -- s1_aot.c asserts the other half
    if ¬ inside b.up b.down none b.body then throw s!"block {n}: may leave M"
    blocks := blocks.push ⟨a, cells, more⟩
    texts := texts.push (b.show n jump)
    size := size + k
  -- the whole file again
  let wide := was.any fun v => ¬ (-2 ^ 31 ≤ v ∧ v < 2 ^ 31)
  let again := String.intercalate "\n" <|
    ["/* made by translate.py; do not edit */", "#ifdef S1_AOT_TABLES", s!"#define S1_AOT_ID \"{id}\"",
      s!"enum \{ CODE_END = {ce}, EVALUATOR_END = {evaluator}, BLOCKS = {count}, IMAGES = {images} };"] ++
    (if wide then ["_Static_assert(sizeof(cell) == 8, \"these numbers need cells of 64 bits\");"] else []) ++
    ["static const struct { const char *name; int end; } image[] = { " ++
        String.intercalate ", " (names.map fun (n, e) => "{\"" ++ n ++ s!"\", {e}}") ++ " };",
      "static const struct s1_block block[BLOCKS + 1] = { {0, 0, 0, 0},"] ++
    rows.map (fun (a, k, w, i) => "  {" ++ s!"{a}, {k}, {w}, {i}" ++ "},") ++
    ["};", "static const cell was[] = {"] ++
    (sixteens was.size (was.toList.map num)).map (fun l => "  " ++ String.intercalate ", " l ++ ",") ++
    ["};", "#else"] ++ texts.toList ++ ["#endif", ""]
  if again ≠ s then throw (firstDifference s again)
  let ends := blocks.map fun b => (translate b.more b.at_ b.cells).last
  let link (n : Nat) (a : Int) : Option Nat :=
    match ends[n - 1]?, (if 0 ≤ a then at_[a.toNat]?.getD [] else []) with
    | some (.go ..), [k] | some (.branch ..), [k] => some k
    | _, _ => none
  if h : blocks.toList.all (good ce) = true then return ⟨ce, blocks.toList, link, size, wide, good_inCode h⟩
  else throw "a block is empty, or outside the code"
