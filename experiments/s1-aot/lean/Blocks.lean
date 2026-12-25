/-
Blocks.lean - translate.py's translation of one block of S1 code, in Lean, and what the
translated text means.  BlocksProof.lean proves it right against the pinned model;
CheckBlocks.lean compares a file made by translate.py with it, text by text.

`St` and `End` are the statements translate.py writes, and `print` gives their C text.
`run` is what they are taken to mean.  That the C text means that is trusted, not proved.
-/
import Wrap
open S1
namespace Aot
variable {c : Cfg}

/-! ## The statements of a block -/

inductive Val where
  | k (v : Int)            -- a number known when translating
  | t (n : Nat)            -- the C variable t<n>
  deriving DecidableEq, Repr

inductive St where
  | load (t : Nat) (off : Int)                       -- cell t = M[sp + off];
  | push (off : Int) (v : Val)                       -- M[sp + off] = v;
  | getSp (t : Nat) (off : Int)                      -- cell t = sp + off;
  | plain (x : Val) (a off : Int)                    -- if (ODD(!PLAIN(x))) HAND_OVER(a, off);
  | fetch (t : Nat) (x : Val)                        -- cell t = M[x];
  | free (x : Val) (o : Int) (n : Nat) (a off : Int) -- if (ODD(!FREE(x) || x is one of n cells at sp + o)) HAND_OVER
  | store (x v : Val)                                -- M[x] = v;
  | low (x : Int) (v : Val)                          -- M[x] = v;   x in 2..255
  | neg (t : Nat) (x : Val)                          -- cell t = W_SUB(0, x);
  | divisor (x : Val) (a off : Int)                  -- if (ODD((ucell)x + 1 <= 1)) HAND_OVER(a, off);
  | bin (t : Nat) (id : Int) (x y : Val)             -- cell t = x OP y;
  deriving DecidableEq, Repr

inductive End where
  | go (off a : Int)                                 -- sp += off; GO(n, a);
  | goAny (off : Int) (v : Val)                      -- sp += off; GO_ANY(v);
  | setSp (v : Val) (a : Int)                        -- sp = v; GO_ANY(a);
  | branch (off : Int) (x : Val) (a b : Int)         -- sp += off; if (x == 0) GO(n, a); GO(n, b);
  | handOver (a off : Int)                           -- HAND_OVER(a, off);
  | halt (a off : Int)                               -- ip = a; sp += off; SYNC(ip, sp); return;
  deriving DecidableEq, Repr

/-! ## What they mean

`CE` is CODE_END, `sp` the C variable when the block is entered: it changes only at the end. -/

abbrev Env := Nat → Int
def Env.set (e : Env) (n : Nat) (v : Int) : Env := fun i => if i = n then v else e i
def Val.get (e : Env) : Val → Int
  | .k v => v
  | .t n => e n

structure L (c : Cfg) where
  e : Env
  m : Mem c

/-- `wrap` is what the W_ macros do. -/
def arith (c : Cfg) (id a b : Int) : Int :=
  if id = 0 then wrap c (a + b) else if id = 1 then wrap c (a - b) else if id = 2 then wrap c (a * b)
  else if id = 3 then a.tdiv b else if id = 4 then a.tmod b
  else if id = 6 then flag (a == b) else if id = 7 then flag (a != b)
  else if id = 8 then flag (decide (a < b)) else if id = 9 then flag (decide (a > b))
  else if id = 10 then flag (decide (a ≤ b)) else flag (decide (a ≥ b))

abbrev Plain (c : Cfg) (a : Int) : Prop := 2 ≤ a ∧ a < c.N
abbrev Free (c : Cfg) (CE a : Int) : Prop := (CE ≤ a ∧ a < c.N) ∨ (2 ≤ a ∧ a < 256)

/-- One statement: go on, or leave with `HAND_OVER(a, off)`. -/
def St.run (CE sp : Int) (l : L c) : St → L c ⊕ (L c × Int × Int)
  | .load t off => .inl { l with e := l.e.set t (l.m.rd (sp + off)) }
  | .push off v => .inl { l with m := l.m.wr (sp + off) (v.get l.e) }
  | .getSp t off => .inl { l with e := l.e.set t (sp + off) }
  | .plain x a off => if Plain c (x.get l.e) then .inl l else .inr (l, a, off)
  | .fetch t x => .inl { l with e := l.e.set t (l.m.rd (x.get l.e)) }
  | .free x o n a off =>
      let d := x.get l.e - (sp + o)
      if Free c CE (x.get l.e) ∧ ¬ (0 ≤ d ∧ d < n) then .inl l else .inr (l, a, off)
  | .store x v => .inl { l with m := l.m.wr (x.get l.e) (v.get l.e) }
  | .low x v => .inl { l with m := l.m.wr x (v.get l.e) }
  | .neg t x => .inl { l with e := l.e.set t (wrap c (0 - x.get l.e)) }
  | .divisor x a off => if x.get l.e = 0 ∨ x.get l.e = -1 then .inr (l, a, off) else .inl l
  | .bin t id x y => .inl { l with e := l.e.set t (arith c id (x.get l.e) (y.get l.e)) }

def runs (CE sp : Int) : List St → L c → L c ⊕ (L c × Int × Int)
  | [], l => .inl l
  | s :: r, l => match s.run CE sp l with
    | .inl l => runs CE sp r l
    | .inr x => .inr x

/-- How a block is left: with the C variables `ip` and `sp`, and M, in which cells 0 and 1 are
old.  `halted`: s1_run returns.  `slow`: HAND_OVER, the instruction at `ip` is still to be done. -/
structure Exit (c : Cfg) where
  halted : Bool
  slow : Bool
  ip : Int
  sp : Int
  m : Mem c

/-- The machine at that point: what SYNC(ip, sp) makes of M. -/
def Exit.state (x : Exit c) : Mem c := (x.m.wr 0 x.ip).wr 1 x.sp

def End.run (sp : Int) (l : L c) : End → Exit c
  | .go off a => ⟨false, false, a, sp + off, l.m⟩
  | .goAny off v => ⟨false, false, v.get l.e, sp + off, l.m⟩
  | .setSp v a => ⟨false, false, a, v.get l.e, l.m⟩
  | .branch off x a b => ⟨false, false, if x.get l.e = 0 then a else b, sp + off, l.m⟩
  | .handOver a off => ⟨false, true, a, sp + off, l.m⟩
  | .halt a off => ⟨true, false, a, sp + off, l.m⟩

/-! ## The translation -/

/-- translate.py's `Block` while it works.  `held` has the top of the stack first. -/
structure G where
  ip : Int
  held : List Val
  down : Nat
  names : Nat

def G.off (g : G) : Int := g.down - g.held.length

def G.pop (g : G) : Val × List St × G :=
  match g.held with
  | v :: r => (v, [], { g with held := r })
  | [] => (.t (g.names + 1), [.load (g.names + 1) g.down], { g with down := g.down + 1, names := g.names + 1 })

def G.push (g : G) (v : Val) : List St × G :=
  let g := { g with held := v :: g.held }
  ([.push g.off v], g)

/-- `/` and `%` hand over a divisor of 0 or -1, unless it is known and neither. -/
def guard (id : Int) (y : Val) (a off : Int) : List St :=
  if id = 3 ∨ id = 4 then
    match y with
    | .k b => if b = 0 ∨ b = -1 then [.divisor y a off] else []
    | .t _ => [.divisor y a off]
  else []

/-- One instruction.  An `End` if it ends the block. -/
def one (g0 : G) (op arg : Int) : List St × G × Option End :=
  let size : Int := if op = 0 ∨ op = 5 ∨ op = 6 then 2 else 1
  let g := { g0 with ip := g0.ip + size }
  let after := g.ip
  if op = 0 then
    let (p, g) := g.push (.k arg); (p, g, none)
  else if op = 1 then
    let (x, l, g) := g.pop
    let (p, g) := G.push { g with held := x :: g.held } x; (l ++ p, g, none)
  else if op = 2 then
    match g.held with
    | _ :: r => ([], { g with held := r }, none)
    | [] => ([], { g with down := g.down + 1 }, none)
  else if op = 3 then
    let (x, l, g) := g.pop
    if x = .k 0 then let (p, g) := g.push (.k after); (l ++ p, g, none)
    else
      let t := g.names + 1
      let g' := { g with names := t }
      if x = .k 1 then let (p, g') := g'.push (.t t); (l ++ .getSp t g.off :: p, g', none)
      else let (p, g') := g'.push (.t t); (l ++ .plain x g0.ip g0.off :: .fetch t x :: p, g', none)
  else if op = 4 then
    let (x, l, g) := g.pop
    let (v, l', g) := g.pop
    if x = .k 0 then
      match v with
      | .k a => (l ++ l', g, some (.go g.off a))
      | .t _ => (l ++ l', g, some (.goAny g.off v))
    else if x = .k 1 then (l ++ l', g, some (.setSp v after))
    else
      let hard := (l ++ (l' ++ [.free x g.off g.held.length g0.ip g0.off, .store x v]), g, none)
      match x with
      | .k a => if 2 ≤ a ∧ a < 256 then (l ++ (l' ++ [.low a v]), g, none) else hard
      | .t _ => hard
  else if op = 5 then
    let (x, l, g) := g.pop
    (l, g, some (.branch g.off x arg after))
  else if op = 6 then
    if arg = 5 then
      let (x, l, g) := g.pop
      let t := g.names + 1
      let (p, g) := G.push { g with names := t } (.t t); (l ++ .neg t x :: p, g, none)
    else if 0 ≤ arg ∧ arg ≤ 11 then
      let (y, l, g) := g.pop
      let (x, l', g) := g.pop
      let t := g.names + 1
      let (p, g) := G.push { g with names := t } (.t t)
      (l ++ (l' ++ (guard arg y g0.ip g0.off ++ .bin t arg x y :: p)), g, none)
    else ([], g, some (.handOver g0.ip g0.off))
  else ([], g, some (.halt after g0.off))

/-- After one instruction: its end, or whatever `k` makes of the rest. -/
def follow (r : List St × G × Option End) (k : G → List St × G × End) : List St × G × End :=
  match r with
  | (l, g, some e) => (l, g, e)
  | (l, g, none) => let q := k g; (l ++ q.1, q.2.1, q.2.2)

/-- The cells of a block.  When they are used up: `true`, another block starts there;
`false`, no whole instruction does.  An unknown opcode is never inside a block. -/
def block (more : Bool) : Nat → G → List Int → List St × G × End
  | 0, g, _ => ([], g, .handOver g.ip g.off)
  | n + 1, g, cells =>
    match cells with
    | [] => ([], g, if more then .go g.off g.ip else .handOver g.ip g.off)
    | op :: rest =>
      if op = 0 ∨ op = 5 ∨ op = 6 then
        match rest with
        | arg :: rest => follow (one g op arg) (fun g => block more n g rest)
        | [] => ([], g, .handOver g.ip g.off)
      else if 0 ≤ op ∧ op ≤ 7 then follow (one g op 0) (fun g => block more n g rest)
      else ([], g, .handOver g.ip g.off)

def pushesOf : List St → List Int
  | [] => []
  | .push off _ :: r => off :: pushesOf r
  | _ :: r => pushesOf r

/-- What BEGIN asks for: `up` free cells above the stack, `down` cells inside M. -/
def upOf (l : List St) : Nat := (pushesOf l).foldr (fun off u => max u (-off).toNat) 0

structure Block where
  at_ : Int
  up : Nat
  down : Nat
  body : List St
  last : End

def translate (more : Bool) (start : Int) (cells : List Int) : Block :=
  let (l, g, e) := block more (cells.length + 1) ⟨start, [], 0, 0⟩ cells
  ⟨start, upOf l, g.down, l, e⟩

/-- BEGIN, the statements, and the end. -/
def Block.run (b : Block) (CE sp : Int) (l : L c) : Exit c :=
  if CE + b.up ≤ sp ∧ sp ≤ c.N - b.down then
    match runs CE sp b.body l with
    | .inl l => b.last.run sp l
    | .inr (l, a, off) => ⟨false, true, a, sp + off, l.m⟩
  else ⟨false, true, b.at_, sp, l.m⟩

/-! ## The C text -/

def num (v : Int) : String :=
  if v > -2 ^ 31 then s!"({v})" else if v = -2 ^ 63 then "INTPTR_MIN" else s!"((cell){v}LL)"
def Val.show : Val → String
  | .k v => num v
  | .t n => s!"t{n}"
def opText (id : Int) (a b : String) : String :=
  if id = 0 then s!"W_ADD({a}, {b})" else if id = 1 then s!"W_SUB({a}, {b})" else if id = 2 then s!"W_MUL({a}, {b})"
  else a ++ (if id = 3 then " / " else if id = 4 then " % " else if id = 6 then " == " else if id = 7 then " != "
    else if id = 8 then " < " else if id = 9 then " > " else if id = 10 then " <= " else " >= ") ++ b

def St.show : St → List String
  | .load t off => [s!"cell t{t} = M[sp + {off}];"]
  | .push off v => [s!"M[sp + {off}] = {v.show};"]
  | .getSp t off => [s!"cell t{t} = sp + {off};"]
  | .plain x a off => [s!"if (ODD(!PLAIN({x.show}))) HAND_OVER({a}, {off});"]
  | .fetch t x => [s!"cell t{t} = M[{x.show}];"]
  | .free x o n a off =>
      let hit := if n = 0 then "" else s!" || (ucell)({x.show} - (sp + {o})) < {n}"
      [s!"if (ODD(!FREE({x.show}){hit})) HAND_OVER({a}, {off});"]
  | .store x v => [s!"M[{x.show}] = {v.show};"]
  | .low x v => [s!"M[{x}] = {v.show};"]
  | .neg t x => [s!"cell t{t} = W_SUB(0, {x.show});"]
  | .divisor x a off => [s!"if (ODD((ucell){x.show} + 1 <= 1)) HAND_OVER({a}, {off});"]
  | .bin t id x y => [s!"cell t{t} = {opText id x.show y.show};"]

/-- `jump a` is `GO(n, a);` or `GO_ANY(a);`: both go on at `a`. -/
def End.show (jump : Int → String) : End → List String
  | .go off a => [s!"sp += {off};", jump a]
  | .goAny off v => [s!"sp += {off}; GO_ANY({v.show});"]
  | .setSp v a => [s!"sp = {v.show}; GO_ANY({a});"]
  | .branch off x a b => [s!"sp += {off};", s!"if ({x.show} == 0)", jump a, jump b]
  | .handOver a off => [s!"HAND_OVER({a}, {off});"]
  | .halt a off => [s!"ip = {a}; sp += {off}; SYNC(ip, sp); return;"]

def Block.show (b : Block) (n : Nat) (jump : Int → String) : String :=
  s!"case {n}: BEGIN({n}, {b.at_}, {b.up}, {b.down}) \{\n  " ++
    String.intercalate "\n  " (b.body.flatMap St.show ++ b.last.show jump) ++ " }"

end Aot
