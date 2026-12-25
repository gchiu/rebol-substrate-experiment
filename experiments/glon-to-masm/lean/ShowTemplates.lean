/- ShowTemplates.lean - the code that is proved right, as text, for check-templates.py.  Each line has a source, or the name of a word of
support.glon, then | and the code; `f` is the function shown, and names with a colon are labels. -/
import Fib
import Cells
open Glon I R
def ks : List Int := [0, 1, 5, -1, -5, 536870911, 536870912, -536870912, 1099511627776, -1099511627776, 576460752303423487, -576460752303423488]
/-- A function: with the check for room if it may call itself. -/
def fn (n : Nat) (body : String) (itself : Bool := false) : String :=
  s!"F: {text ((enter n).filter (fun i => i ≠ room || itself))} {body} fin: {text leave}"
def line (source code : String) : IO Unit := IO.println s!"{source} | {code}"
def loop (test body : List I) : String := s!"top: {text (rounds test body "top")} out: NONE"
def main : IO Unit := do
  let two := load 0 ++ load 1
  for (o, w) in [("+", "add"), ("-", "subtract"), ("*", "multiply"), ("/", "divide")] do
    line s!"[f: func [a b] [{o} a b]]" (fn 2 (text (two ++ [jsr w])))
    line s!"[f: func [a b] [{o} a b] g: func [] [f none 0]]" (fn 2 (text (two ++ [lit (["+", "-", "*", "/"].idxOf o), jsr "integers", jsr w])))
  for k in ks do
    line s!"[f: func [a] [+ a {k}]]" (fn 1 (text (load 0 ++ addK k)))
    if k ≠ -576460752303423488 then line s!"[f: func [a] [- a {k}]]" (fn 1 (text (load 0 ++ addK (-k))))
    else line s!"[f: func [a] [- a {k}]]" (fn 1 (text (load 0 ++ [int k, jsr "subtract"])))
    line s!"[f: func [a] [* a {k}]]" (fn 1 (text (load 0 ++ [int k, jsr "multiply"])))
    line s!"[f: func [a] [/ a {k}]]" (fn 1 (text (load 0 ++ if k = 0 ∨ k = -1 then [int k, jsr "divide"] else divK k)))
  for (o, id) in [("<", 8), (">", 9), ("<=", 10), (">=", 11), ("=", 6)] do
    line s!"[f: func [a b] [{o} a b]]" (fn 2 (text (two ++ Glon.compare id)))
    for k in ks do line s!"[f: func [a] [{o} a {k}]]" (fn 1 (text (load 0 ++ compareK id k)))
  line "[f: func [a b] [= a b] g: func [] [f none none]]" (fn 2 (text (two ++ [jsr "equal", lit 16, op 2])))
  for (w, c) in [("add", add), ("subtract", subtract), ("multiply", multiply), ("divide", divide), ("integers", integers), ("integer", integer), ("equal", equal), ("over", over),
      ("block-at", blockAt), ("block-len", blockLen), ("hold", hold), ("run", runWord)] do
    line w (text c)
  for (w, c) in words do line w (text c)
  let branch (yes no : List I) := s!"{text ([zb "other"] ++ yes ++ [go "end"])} other: {text no} end:"
  line "[f: func [a] [either a [1] [2]]]" (fn 1 s!"{text (load 0)} {branch [int 1] [int 2]}")
  line "[f: func [a] [either a [1] [2]] g: func [] [f none]]" (fn 1 s!"{text (load 0 ++ Glon.isTrue)} {branch [int 1] [int 2]}")
  line "[f: func [a] [x: a x]]" (fn 1 (text (load 0 ++ assign 1 ++ [drop] ++ load 1)))
  line "[f: func [a] [either a [x: 1] [2] x]]"
    (fn 1 s!"{text ([lit (-2), I.set (v 1)] ++ load 0)} {branch ([int 1] ++ assign 1) [int 2]} {text ([drop] ++ loadUnsure 1 "x")}")
  line "[f: func [a] [+ 1 return a]]" (fn 1 (text ([int 1, lit 77777, I.set R.site] ++ load 0 ++ under 1 ++ [go "fin", jsr "add"])))
  line "[f: func [a] [return g a] g: func [b] [return b]]" (fn 1 (text ([lit 77777, I.set R.site] ++ load 0 ++ [jsr "G"] ++ stray 77777 ++ under 0 ++ [go "fin"])))
  line "[f: func [a] [* 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 * 1 return a]]"
    (fn 1 (text (List.replicate 11 (int 1) ++ [lit 77777, I.set R.site] ++ load 0 ++ under 11 ++ [go "fin"] ++ List.replicate 11 (jsr "multiply"))))
  line "[f: func [a b] [either a [+ f - a 1 b b] [0]]]"
    (fn 2 s!"{text (load 0)} {branch (callCode [v 1, ret] (load 0 ++ addK (-1) ++ load 1) "F" ++ load 1 ++ [jsr "add"]) [int 0]}" true)
  line "[f: func [a b] [either a [+ f - a 1 b: 3 b] [0]]]"
    (fn 2 s!"{text (load 0)} {branch (callLate [v 1, ret] (load 0 ++ addK (-1) ++ [int 3] ++ assign 1) 2 "F" ++ load 1 ++ [jsr "add"]) [int 0]}" true)
  line "[f: func [a] [g a] g: func [b] [b]]" (fn 1 (text (callCode [] (load 0) "G")))
  line "[f: func [a] [loop/repeat a [1]]]" (fn 1 s!"{text (load 0 ++ [I.set (v 1)])} {loop (repeatTest 1 "out") [int 1]}")
  line "[f: func [a] [loop/repeat a [1]] g: func [] [f none]]" (fn 1 s!"{text (load 0 ++ [lit 9, jsr "integer", I.set (v 1)])} {loop (repeatTest 1 "out") [int 1]}")
  line "[f: func [a] [loop/range 'i 0 a [i]]]" (fn 1 s!"{text ([int 0] ++ load 0 ++ [I.set (v 3), I.set (v 2)])} {loop (rangeTest 2 3 1 "out") (load 1)}")
  line "[f: func [a] [loop/while [< a 3] [1]]]" (fn 1 s!"{loop (load 0 ++ [int 3, op 8] ++ [zb "out"]) [int 1]}")
  line "[f: func [b i] [block-at b i]]" (fn 2 (text (two ++ [jsr "block-at"])))
  line "[f: func [b] [block-len b]]" (fn 1 (text (load 0 ++ [jsr "block-len"])))
  line "[f: func [b i] [x: block-at b i x]]" (fn 2 (text (two ++ [jsr "block-at", jsr "hold"] ++ assign 2 ++ [drop] ++ load 2)))
  let put := s!"put!: masm 3 [ {text (putWord ++ [exit])} ]"
  line s!"[{put} f: func [b i x] [put! b i x]]" (fn 3 (text (two ++ load 2 ++ wordCall 88888 ++ [lit (-1)])))
  line s!"[{put} f: func [b i] [put! b i 5 block-at b i]]" (fn 2 (text (two ++ [int 5] ++ wordCall 88888 ++ [lit (-1), drop] ++ two ++ [jsr "block-at"])))
  line "programs/fib.glon" s!"F: {text fib1} L2: {text (fib2 ++ [jsr "F"] ++ fib3 ++ [jsr "F"] ++ fib4 ++ [jsr "add"])} L3: fin: {text leave}"
