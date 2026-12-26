/-
Compose.lean - whole programs.  The other files prove pieces of code, each whatever the code inside it is.  Here is a small compiler that puts
them together, for the part of Glon that has integers, variables, either, loop/while, return and functions that call each other and
themselves, and a proof that what it makes of ANY such program does what the evaluator's rules say: `compiler_correct`.

It decides as reference.py does what each call must keep: what is wanted after it (`live`), and only if the call may come back to
the function it is in (`reach`).  prove.sh compares its text with what reference.py writes, for random programs.

The evaluator's rules are `Ev`.  A program that never ends has no result by these rules, so nothing is claimed of it; the same for one that uses
a variable before it has a value, or takes anything but an integer for one: the compiler puts checks there, which are proved apart in Templates.lean.
-/
import Flow
open S1 Aot
namespace Glon
set_option linter.unusedSimpArgs false
set_option linter.unusedVariables false
open I hiding none
open R hiding v

/-! ## The language -/

inductive Op | add | sub | mul | div | lt | gt | le | ge | eq deriving DecidableEq, Repr
def Op.id : Op → Int | .lt => 8 | .gt => 9 | .le => 10 | .ge => 11 | _ => 6
def Op.flag : Op → Bool | .add | .sub | .mul | .div => false | _ => true

/-- A block is `seq`, of its first expression and the rest; the arguments of a call are `arg`, ending in `nil`. -/
inductive E
  | num (k : Int) | var (i : Nat) | set (i : Nat) (e : E) | op (o : Op) (a b : E) | ite (c a b : E) | seq (a b : E) | loop (c b : E) | ret (e : E)
  | call (g : Nat) (as : E) | nil | arg (a as : E)
  deriving DecidableEq, Repr

/-- The variables of a function, by number: its parameters first. -/
abbrev Env := Nat → Option Int
def Env.put (σ : Env) (i : Nat) (c : Int) : Env := fun j => if j = i then some c else σ j

/-- What an expression comes to: values, as cells (one, but for arguments); or it leaves the function; or an error, as `Rule` has it, with its first argument. -/
inductive Res | vals (cs : List Int) | ret (c : Int) | err (n a : Int)
def Res.stops : Res → Prop | .vals _ => False | _ => True
/-- What a function gives. -/
def Res.gives : Res → Int → Prop | .vals [c], x => c = x | .ret c, x => c = x | _, _ => False

def Op.rule (o : Op) (x y : Int) : Rule := match o with
  | .add => sum (x + y) | .sub => sum (x - y) | .mul => sum (x * y) | .div => quotient x y
  | .eq => .value (16 * truth (x = y)) | o => .value (16 * truth (Holds o.id x y))
def Rule.res (r : Rule) (first : Int) : Res := match r with | .value v => .vals [v] | .error n => .err n first

abbrev Program := Nat → Option (Nat × E)      -- how many parameters, and the body

inductive Ev (F : Program) : E → Env → Res → Env → Prop
  | num {σ k} : Ok k → Ev F (.num k) σ (.vals [16 * k]) σ
  | var {σ i c} : σ i = some c → Ev F (.var i) σ (.vals [c]) σ
  | set {σ σ' i e c} : Ev F e σ (.vals [c]) σ' → Ev F (.set i e) σ (.vals [c]) (σ'.put i c)
  | setX {σ σ' i e r} : Ev F e σ r σ' → r.stops → Ev F (.set i e) σ r σ'
  | op {σ σ1 σ2 o a b x y} : Ev F a σ (.vals [16 * x]) σ1 → Ev F b σ1 (.vals [16 * y]) σ2 → Ok x → Ok y → Ev F (.op o a b) σ ((o.rule x y).res (16 * x)) σ2
  | opX {σ σ1 o a b r} : Ev F a σ r σ1 → r.stops → Ev F (.op o a b) σ r σ1
  | opY {σ σ1 σ2 o a b c r} : Ev F a σ (.vals [c]) σ1 → Ev F b σ1 r σ2 → r.stops → Ev F (.op o a b) σ r σ2
  | yes {σ σ1 σ2 c a b x r} : Ev F c σ (.vals [16 * x]) σ1 → x ≠ 0 → Ev F a σ1 r σ2 → Ev F (.ite c a b) σ r σ2
  | no {σ σ1 σ2 c a b r} : Ev F c σ (.vals [0]) σ1 → Ev F b σ1 r σ2 → Ev F (.ite c a b) σ r σ2
  | iteX {σ σ1 c a b r} : Ev F c σ r σ1 → r.stops → Ev F (.ite c a b) σ r σ1
  | seq {σ σ1 σ2 a b c r} : Ev F a σ (.vals [c]) σ1 → Ev F b σ1 r σ2 → Ev F (.seq a b) σ r σ2
  | seqX {σ σ1 a b r} : Ev F a σ r σ1 → r.stops → Ev F (.seq a b) σ r σ1
  | out {σ σ1 c b} : Ev F c σ (.vals [0]) σ1 → Ev F (.loop c b) σ (.vals [1]) σ1
  | round {σ σ1 σ2 σ3 c b x y r} : Ev F c σ (.vals [16 * x]) σ1 → x ≠ 0 → Ev F b σ1 (.vals [y]) σ2 → Ev F (.loop c b) σ2 r σ3 → Ev F (.loop c b) σ r σ3
  | loopX {σ σ1 c b r} : Ev F c σ r σ1 → r.stops → Ev F (.loop c b) σ r σ1
  | loopY {σ σ1 σ2 c b x r} : Ev F c σ (.vals [16 * x]) σ1 → x ≠ 0 → Ev F b σ1 r σ2 → r.stops → Ev F (.loop c b) σ r σ2
  | ret {σ σ1 e c} : Ev F e σ (.vals [c]) σ1 → Ev F (.ret e) σ (.ret c) σ1
  | retX {σ σ1 e r} : Ev F e σ r σ1 → r.stops → Ev F (.ret e) σ r σ1
  | nil {σ} : Ev F .nil σ (.vals []) σ
  | arg {σ σ1 σ2 a as c cs} : Ev F a σ (.vals [c]) σ1 → Ev F as σ1 (.vals cs) σ2 → Ev F (.arg a as) σ (.vals (c :: cs)) σ2
  | argX {σ σ1 a as r} : Ev F a σ r σ1 → r.stops → Ev F (.arg a as) σ r σ1
  | argY {σ σ1 σ2 a as c r} : Ev F a σ (.vals [c]) σ1 → Ev F as σ1 r σ2 → r.stops → Ev F (.arg a as) σ r σ2
  /- a function has variables of its own at every call -/
  | call {σ σ1 σ2 g as cs body r c} : Ev F as σ (.vals cs) σ1 → F g = some (cs.length, body) → Ev F body (fun i => cs[i]?) r σ2 → r.gives c → Ev F (.call g as) σ (.vals [c]) σ1
  | callE {σ σ1 σ2 g as cs body n a} : Ev F as σ (.vals cs) σ1 → F g = some (cs.length, body) → Ev F body (fun i => cs[i]?) (.err n a) σ2 → Ev F (.call g as) σ (.err n a) σ1
  | callX {σ σ1 g as r} : Ev F as σ r σ1 → r.stops → Ev F (.call g as) σ r σ1

/-! ## What is wanted -/

/-- A variable; or none, where the function goes back to. -/
abbrev V := Option Nat
def cell (f : Nat) : V → R | some i => .loc f i | none => .home f

/-- In the order of the variables, the way back last; each once. -/
def want (o : List V) : List V := (o.mergeSort (fun a b => a.getD 1000 ≤ b.getD 1000)).eraseDups
theorem mem_want {o : List V} {v : V} : v ∈ want o ↔ v ∈ o := by simp [want, List.mem_eraseDups, List.mem_mergeSort]

def sets : E → Bool
  | .set _ _ => true
  | .op _ a b | .seq a b | .loop a b | .arg a b => sets a || sets b
  | .ite c a b => sets c || sets a || sets b
  | .ret e | .call _ e => sets e
  | _ => false

/-- Until nothing is added: a loop wants what its next round wants. -/
def settle (step : List V → List V) : Nat → List V → List V
  | 0, X => X
  | n + 1, X => let X' := want (step X); if X' = X then X else settle step n X'

/-- `live f e out`: what must be right in the cells of f before e, if `out` is wanted after it. -/
def live (reach : Nat → Nat → Bool) (f : Nat) : E → List V → List V
  | .num _, o | .nil, o => o
  | .var i, o => some i :: o
  | .set i e, o => live reach f e (o.filter (· ≠ some i))
  | .op _ a b, o | .seq a b, o | .arg a b, o => live reach f a (live reach f b o)
  | .ite c a b, o => live reach f c (live reach f a o ++ live reach f b o)
  | .loop c b, o => settle (fun X => live reach f c (o ++ live reach f b X)) 40 []
  | .ret e, _ => live reach f e [none]
  | .call g as, o => if reach g f then (if sets as then live reach f as o else o ++ live reach f as []) else live reach f as o

/-- Every loop did settle. -/
def settled (reach : Nat → Nat → Bool) (f : Nat) : E → List V → Bool
  | .num _, _ | .nil, _ | .var _, _ => true
  | .set i e, o => settled reach f e (o.filter (· ≠ some i))
  | .op _ a b, o | .seq a b, o | .arg a b, o => settled reach f a (live reach f b o) && settled reach f b o
  | .ite c a b, o => settled reach f c (live reach f a o ++ live reach f b o) && settled reach f a o && settled reach f b o
  | .loop c b, o => let X := live reach f (.loop c b) o
      (live reach f c (o ++ live reach f b X)).all (X.contains ·) && settled reach f c (o ++ live reach f b X) && settled reach f b X
  | .ret e, _ => settled reach f e [none]
  | .call g as, o => if reach g f then (if sets as then settled reach f as o else settled reach f as []) else settled reach f as o

/-- How many arguments, and are they that? -/
def args : E → Nat | .arg _ as => args as + 1 | _ => 0
def isArgs : E → Bool | .arg _ as => isArgs as | .nil => true | _ => false

/-- Every function that is called is one that f reaches, and what it is called with are arguments. -/
def calls (reach : Nat → Nat → Bool) (f : Nat) : E → Bool
  | .num _ | .nil | .var _ => true
  | .set _ e | .ret e => calls reach f e
  | .op _ a b | .seq a b | .arg a b | .loop a b => calls reach f a && calls reach f b
  | .ite c a b => calls reach f c && calls reach f a && calls reach f b
  | .call g as => reach f g && calls reach f as && isArgs as

/-! ## The compiler -/

/-- An instruction, or a label. -/
inductive J | i (x : I) | mark (l : String)
def is (c : List I) : List J := c.map .i
def size : List J → Nat | [] => 0 | .i _ :: c => size c + 1 | .mark _ :: c => size c

/-- Between a comparison and ZBRANCH the 0 or 1 need not become a value. -/
def tags (tag : Bool) : List I := if tag then [lit 16, op 2] else []
def opCode (tag : Bool) : Op → List I
  | .add => [jsr "add"] | .sub => [jsr "subtract"] | .mul => [jsr "multiply"] | .div => [jsr "divide"] | o => op o.id :: tags tag
def opK (tag : Bool) (k : Int) : Op → List I
  | .add => addK k
  | .sub => if k = -576460752303423488 then [int k, jsr "subtract"] else addK (-k)
  | .mul => [int k, jsr "multiply"]
  | .div => if k = 0 ∨ k = -1 then [int k, jsr "divide"] else divK k
  | o => int k :: op o.id :: tags tag

def L1 (n : Nat) : String := s!"L{n}"
def finL (f : Nat) : String := s!"fin{f}"
def funL (f : Nat) : String := s!"F{f}"
def labels : E → Nat
  | .num _ | .nil | .var _ => 0
  | .set _ e | .ret e | .call _ e => labels e
  | .op _ a b | .seq a b | .arg a b => labels a + labels b
  | .loop a b => labels a + labels b + 2
  | .ite c a b => labels c + labels a + labels b + 2

/-- The code of an expression in f.  tag: is it to be a value, or only 0 or not 0?  n: the number of its first label; k: how many values f has on
the stack before it; out: what is wanted after it. -/
def comp (reach : Nat → Nat → Bool) (f : Nat) : E → Bool → Nat → Nat → List V → List J
  | .num k, _, _, _, _ => [.i (int k)]
  | .var i, _, _, _, _ => [.i (get (cell f (some i)))]
  | .set i e, _, n, k, o => comp reach f e true n k (o.filter (· ≠ some i)) ++ is [dup, I.set (cell f (some i))]
  | .op p a b, tag, n, k, o => comp reach f a true n k (live reach f b o) ++
      (match b with | .num j => is (opK tag j p) | b => comp reach f b true (n + labels a) (k + 1) o ++ is (opCode tag p))
  | .ite c a b, _, n, k, o => comp reach f c false (n + 2) k (live reach f a o ++ live reach f b o) ++ ([.i (zb (L1 n))] ++ (comp reach f a true (n + 2 + labels c) k o ++
      ([.i (go (L1 (n + 1))), .mark (L1 n)] ++ (comp reach f b true (n + 2 + labels c + labels a) k o ++ [.mark (L1 (n + 1))]))))
  | .seq a b, _, n, k, o => comp reach f a true n k (live reach f b o) ++ ([.i drop] ++ comp reach f b true (n + labels a) k o)
  | .loop c b, _, n, k, o => let X := live reach f (.loop c b) o
      [.mark (L1 n)] ++ (comp reach f c false (n + 2) k (o ++ live reach f b X) ++ ([.i (zb (L1 (n + 1)))] ++ (comp reach f b true (n + 2 + labels c) k X ++
        [.i drop, .i (go (L1 n)), .mark (L1 (n + 1)), .i I.none])))
  | .ret e, _, n, k, _ => comp reach f e true n k [none] ++ is (under k ++ [go (finL f)])
  | .nil, _, _, _, _ => []
  | .arg a as, _, n, k, o => comp reach f a true n k (live reach f as o) ++ comp reach f as true (n + labels a) (k + 1) o
  | .call g as, _, n, k, o =>
      if reach g f then
        if sets as then comp reach f as true n k o ++ is (((want o).map (cell f)).map get ++ again ((want o).map (cell f)) (args as) ++ [jsr (funL g)] ++ restore ((want o).map (cell f)) (args as))
        else is (((want o).map (cell f)).map get) ++ (comp reach f as true n (k + (want o).length) [] ++ is ([jsr (funL g)] ++ restore ((want o).map (cell f)) 0))
      else comp reach f as true n k o ++ is [jsr (funL g)]

/-- A function: whether it may come back to itself says if it needs a check for room, which the machine here does not have. -/
def fnCode (reach : Nat → Nat → Bool) (itself : Bool) (g arity : Nat) (body : E) (n : Nat) : List J :=
  [.mark (funL g)] ++ (is (I.set (.home g) :: ((if itself then [room] else []) ++ ((List.range arity).map (R.loc g)).reverse.map I.set)) ++
    (comp reach g body true n 0 [none] ++ ([.mark (finL g)] ++ is [get (.home g), back])))

/-! ## Code in its place -/

variable {P : Nat → Option I} {L : String → Nat} {reach : Nat → Nat → Bool} {F : Program}

def AtM (P : Nat → Option I) (L : String → Nat) : Nat → List J → Prop
  | _, [] => True
  | pc, .i x :: c => P pc = some x ∧ AtM P L (pc + 1) c
  | pc, .mark l :: c => L l = pc ∧ AtM P L pc c
theorem size_append (c c' : List J) : size (c ++ c') = size c + size c' := by
  induction c with
  | nil => simp [size]
  | cons j c ih => cases j <;> simp [size, ih] <;> omega
theorem size_is (c : List I) : size (is c) = c.length := by
  induction c with
  | nil => rfl
  | cons j c ih => simp only [is, List.map_cons, size, List.length_cons] at ih ⊢; omega
theorem AtM.append {pc : Nat} {c c' : List J} : AtM P L pc (c ++ c') ↔ AtM P L pc c ∧ AtM P L (pc + size c) c' := by
  induction c generalizing pc with
  | nil => simp [AtM, size]
  | cons j c ih => cases j <;> simp only [List.cons_append, AtM, ih, size, and_assoc]
                   rw [show pc + 1 + size c = pc + (size c + 1) by omega]
theorem AtM.is {pc : Nat} {c : List I} : AtM P L pc (is c) ↔ At P pc c := by
  induction c generalizing pc with
  | nil => simp [Glon.is, AtM, At]
  | cons j c ih => simp only [Glon.is, List.map_cons, AtM, At] at ih ⊢; rw [ih]

/-! ## What is right when -/

/-- The variables wanted have in the cells of f what the evaluator has, and f knows the way back, if that is wanted. -/
def Agree (f : Nat) (g : Int) (o : List V) (σ : Env) (m : M) : Prop :=
  (∀ i c, some i ∈ o → σ i = some c → m (.loc f i) = c) ∧ (Option.none ∈ o → m (.home f) = g)
theorem Agree.less {f g o o' σ} {m : M} (h : Agree f g o σ m) (s : ∀ v ∈ o', v ∈ o) : Agree f g o' σ m :=
  ⟨fun i c a b => h.1 i c (s _ a) b, fun a => h.2 (s _ a)⟩
theorem Agree.cells {f g o σ} {m m' : M} (h : Agree f g o σ m) (s : ∀ w ∈ o, m' (cell f w) = m (cell f w)) : Agree f g o σ m' :=
  ⟨fun i c a b => (s _ a).trans (h.1 i c a b), fun a => (s _ a).trans (h.2 a)⟩

/-- No function that f does not reach has lost a cell. -/
def Frame (reach : Nat → Nat → Bool) (f : Nat) (m m' : M) : Prop := ∀ h w, h ≠ f → reach f h = false → m' (cell h w) = m (cell h w)
theorem Frame.refl {f} (m : M) : Frame reach f m m := fun _ _ _ _ => rfl
theorem Frame.trans {f} {m m' m'' : M} (h : Frame reach f m m') (h' : Frame reach f m' m'') : Frame reach f m m'' :=
  fun a w b c => (h' a w b c).trans (h a w b c)
theorem same_cell {m m' : M} (h : Same m m') (f : Nat) (w : V) : m' (cell f w) = m (cell f w) := by cases w <;> exact h _ (by simp [cell]) (by simp [cell]) (by simp [cell]) (by simp [cell])
theorem Same.frame {f} {m m' : M} (h : Same m m') : Frame reach f m m' := fun a w _ _ => same_cell h a w
theorem cell_inj {f h : Nat} {w w' : V} (e : cell f w = cell h w') : f = h ∧ w = w' := by cases w <;> cases w' <;> simp_all [cell]
theorem cell_A (f : Nat) (w : V) : cell f w ≠ .A := by cases w <;> simp [cell]

/-- What is on the stack for what the evaluator has: the same; or, where only 0 or not 0 matters, that. -/
def Shown (tag : Bool) (cs cs' : List Int) : Prop := cs' = cs ∨ (tag = false ∧ ∃ c t, cs = [c] ∧ cs' = [t] ∧ (t = 0 ↔ c = 0))

/-- What the code of an expression, from pc to pc', must do if the evaluator comes to r: go on after it with the values on the stack; or leave the function,
with the one value in place of the k that f had on the stack; or raise the error. -/
def Post (P : Nat → Option I) (L : String → Nat) (reach : Nat → Nat → Bool) (f : Nat) (g : Int) (tag : Bool) (pc pc' : Nat) (o : List V) (k : Nat) (st : List Int) (m : M) (σ' : Env) : Res → Prop
  | .vals cs => ∃ cs' m', Goes P L pc ⟨st, m⟩ pc' ⟨cs'.reverse ++ st, m'⟩ ∧ Shown tag cs cs' ∧ Agree f g o σ' m' ∧ Frame reach f m m'
  | .ret c => ∀ junk base, st = junk ++ base → junk.length = k → ∃ m', Goes P L pc ⟨st, m⟩ (L (finL f)) ⟨c :: base, m'⟩ ∧ m' (.home f) = g ∧ Frame reach f m m'
  | .err n a => ∃ st' m', Goes P L pc ⟨st, m⟩ (L "raise") ⟨n :: st', m'⟩ ∧ m' .A = a

variable {f : Nat} {g : Int} {tag tag' : Bool} {pc pc' pc1 pc2 : Nat} {o o' : List V} {k : Nat} {st : List Int} {m m1 : M} {σ1 σ2 : Env} {r : Res}

/-- What leaves or raises does not care what would have come next. -/
theorem Post.stop (h : r.stops) (p : Post P L reach f g tag pc pc1 o k st m σ1 r) : Post P L reach f g tag' pc pc2 o' k st m σ2 r := by
  cases r <;> first | exact h.elim | exact p
/-- Something is done before; it leaves j on the stack. -/
theorem Post.after {j : List Int} (s : Goes P L pc ⟨st, m⟩ pc1 ⟨j ++ st, m1⟩) (fr : Frame reach f m m1) (h : r.stops)
    (p : Post P L reach f g tag pc1 pc2 o (k + j.length) (j ++ st) m1 σ1 r) : Post P L reach f g tag' pc pc' o' k st m σ2 r := by
  cases r with
  | vals => exact h.elim
  | ret c => intro junk base e l
             obtain ⟨m', a, b, c⟩ := p (j ++ junk) base (by rw [e, List.append_assoc]) (by simp; omega)
             exact ⟨m', s.trans a, b, fr.trans c⟩
  | err n a => obtain ⟨st', m', a, b⟩ := p; exact ⟨st', m', s.trans a, b⟩
/-- The same, with nothing left, for any result. -/
theorem Post.then' (s : Goes P L pc ⟨st, m⟩ pc1 ⟨st, m1⟩) (fr : Frame reach f m m1) (p : Post P L reach f g tag pc1 pc2 o k st m1 σ1 r) :
    Post P L reach f g tag pc pc2 o k st m σ1 r := by
  cases r with
  | vals cs => obtain ⟨cs', m', a, b, c, d⟩ := p; exact ⟨cs', m', s.trans a, b, c, fr.trans d⟩
  | ret c => intro junk base e l; obtain ⟨m', a, b, c⟩ := p junk base e l; exact ⟨m', s.trans a, b, fr.trans c⟩
  | err n a => obtain ⟨st', m', a, b⟩ := p; exact ⟨st', m', s.trans a, b⟩
theorem Post.count {k' : Nat} (e : k = k') (p : Post P L reach f g tag pc pc1 o k st m σ1 r) : Post P L reach f g tag pc pc1 o k' st m σ1 r := e ▸ p

/-! ## Arithmetic and comparison -/

/-- support.glon's words are in their places. -/
structure Support (P : Nat → Option I) (L : String → Nat) : Prop where
  placed : Placed P L
  add : At P (L "add") add
  subtract : At P (L "subtract") subtract
  multiply : At P (L "multiply") multiply
  divide : At P (L "divide") divide
  over : At P (L "over") Glon.over

def Did (P : Nat → Option I) (L : String → Nat) (tag : Bool) (pc pc' : Nat) (s : S) (st : List Int) (m : M) (first : Int) : Rule → Prop
  | .value v => ∃ t m', Goes P L pc s pc' ⟨t :: st, m'⟩ ∧ Shown tag [v] [t] ∧ Same m m'
  | .error n => ∃ st' m', Goes P L pc s (L "raise") ⟨n :: st', m'⟩ ∧ m' .A = first

theorem did_routine (hp : Placed P L) {n : Nat} {l : String} {c : List I} {args : List Int} {first : Int} {rule : Rule} (h : At P pc [jsr l]) (hc : At P (L l) c)
    (y : Gives (runs prog n c ⟨((pc + 1 : Nat) : Int) :: args, m⟩) ((pc + 1 : Nat) : Int) st m first rule) : Did P L tag pc (pc + 1) ⟨args, m⟩ st m first rule := by
  have := routine_correct hp h hc y
  cases rule with
  | value v => obtain ⟨m', a, b⟩ := this; exact ⟨v, m', a, .inl rfl, b⟩
  | error e => exact this
theorem did_does (hs : Support P L) {c : List I} {s : S} {first : Int} {rule : Rule} (h : At P pc c) (d : Does (run c s) st m first rule) :
    Did P L tag pc (pc + c.length) s st m first rule := by
  match rule, d with
  | .value v, d => exact ⟨v, m, Goes.done h d, .inl rfl, same_refl m⟩
  | .error 64, ⟨st', d⟩ => exact ⟨st', m.put .A first, (Goes.goes h d).trans (Goes.goes hs.over (over_correct m st' first)), by simp [M.put]⟩
theorem did_first {c : List I} {s s' : S} {first : Int} {rule : Rule} (h : At P pc c) (d : run c s = .done s') (x : Did P L tag (pc + c.length) pc' s' st m first rule) :
    Did P L tag pc pc' s st m first rule := by
  cases rule with
  | value v => obtain ⟨t, m', a, b⟩ := x; exact ⟨t, m', (Goes.done h d).trans a, b⟩
  | error e => obtain ⟨t, m', a, b⟩ := x; exact ⟨t, m', (Goes.done h d).trans a, b⟩

theorem did_compare {x y v : Int} {id first : Int} (h : At P pc (op id :: tags tag)) (hv : v = 0 ∨ v = 1)
    (e : run [op id] ⟨16 * y :: 16 * x :: st, m⟩ = .done ⟨v :: st, m⟩) : Did P L tag pc (pc + (op id :: tags tag).length) ⟨16 * y :: 16 * x :: st, m⟩ st m first (.value (16 * v)) := by
  have e' : ∀ c, run (op id :: c) ⟨16 * y :: 16 * x :: st, m⟩ = run c ⟨v :: st, m⟩ := by
    intro c; simp only [run] at e ⊢; split at e
    · simp at e
    · rename_i q; simp only [Out.done.injEq, S.mk.injEq, List.cons.injEq, and_true] at e; rw [if_neg q, e]
  cases tag with
  | true => exact ⟨16 * v, m, Goes.done h (by rw [e']; rcases hv with rfl | rfl <;> simp [tags, run, arith, w0, w16]), .inl rfl, same_refl m⟩
  | false => exact ⟨v, m, Goes.done h (by rw [e']; simp [tags, run]), .inr ⟨rfl, _, _, rfl, rfl, by omega⟩, same_refl m⟩

theorem flag_op (o : Op) (hf : o.flag = true) (x y : Int) : ∃ v : Int, (v = 0 ∨ v = 1) ∧ o.rule x y = .value (16 * v) ∧
    ∀ st m, run [op o.id] ⟨16 * y :: 16 * x :: st, m⟩ = .done ⟨v :: st, m⟩ := by
  cases o <;> simp [Op.flag] at hf
  case eq => by_cases h : x = y <;> simp [Op.rule, Op.id, run, arith, flag_eq, truth, h]
             intro q; exact absurd (by omega) h
  case lt => by_cases h : x < y <;> simp [Op.rule, Op.id, run, arith, flag_eq, truth, Holds, h] <;> omega
  case gt => by_cases h : x > y <;> simp [Op.rule, Op.id, run, arith, flag_eq, truth, Holds, h] <;> omega
  case le => by_cases h : x ≤ y <;> simp [Op.rule, Op.id, run, arith, flag_eq, truth, Holds, h] <;> omega
  case ge => by_cases h : x ≥ y <;> simp [Op.rule, Op.id, run, arith, flag_eq, truth, Holds, h] <;> omega

theorem opCode_correct (hs : Support P L) (o : Op) {x y : Int} (hx : Ok x) (hy : Ok y) (h : At P pc (opCode tag o)) :
    Did P L tag pc (pc + (opCode tag o).length) ⟨16 * y :: 16 * x :: st, m⟩ st m (16 * x) (o.rule x y) := by
  by_cases hf : o.flag = true
  · obtain ⟨v, a, b, c⟩ := flag_op o hf x y
    have e : opCode tag o = op o.id :: tags tag := by cases o <;> simp_all [Op.flag, opCode]
    rw [e] at h ⊢; rw [b]; exact did_compare h a (c st m)
  · cases o <;> simp [Op.flag] at hf
    case add => exact did_routine hs.placed h hs.add (add_correct _ _ x y _ hx hy)
    case sub => exact did_routine hs.placed h hs.subtract (subtract_correct _ _ x y _ hx hy)
    case mul => exact did_routine hs.placed h hs.multiply (multiply_correct _ _ x y _ hy)
    case div => exact did_routine hs.placed h hs.divide (divide_correct _ _ x y _ hx)

theorem opK_correct (hs : Support P L) (o : Op) {x y : Int} (hx : Ok x) (hy : Ok y) (h : At P pc (opK tag y o)) :
    Did P L tag pc (pc + (opK tag y o).length) ⟨16 * x :: st, m⟩ st m (16 * x) (o.rule x y) := by
  have two : ∀ c, At P pc (int y :: c) → Did P L tag (pc + 1) (pc + 1 + c.length) ⟨16 * y :: 16 * x :: st, m⟩ st m (16 * x) (o.rule x y) →
      Did P L tag pc (pc + (int y :: c).length) ⟨16 * x :: st, m⟩ st m (16 * x) (o.rule x y) := fun c h d => by
    have e : pc + (int y :: c).length = pc + 1 + c.length := by simp; omega
    rw [e]; exact did_first (c := [int y]) ⟨h.1, trivial⟩ (by simp [run]) d
  by_cases hf : o.flag = true
  · have e : opK tag y o = int y :: opCode tag o := by cases o <;> simp_all [Op.flag, opCode, opK]
    rw [e] at h ⊢; exact two _ h (opCode_correct hs o hx hy h.2)
  · cases o <;> simp [Op.flag] at hf
    case add => exact did_does hs h (addK_correct _ _ x hx y hy)
    case mul => exact two _ h (opCode_correct (tag := tag) hs .mul hx hy h.2)
    case sub =>
      by_cases e : y = -576460752303423488
      · simp only [opK, if_pos e] at h ⊢; exact two _ h (opCode_correct (tag := tag) hs .sub hx hy h.2)
      · simp only [opK, if_neg e] at h ⊢
        have := addK_correct m st x hx (-y) (by omega)
        rw [show x + -y = x - y by omega] at this; exact did_does hs h this
    case div =>
      by_cases e : y = 0 ∨ y = -1
      · simp only [opK, if_pos e] at h ⊢; exact two _ h (opCode_correct (tag := tag) hs .div hx hy h.2)
      · simp only [opK, if_neg e] at h ⊢; exact did_does hs h (divK_correct _ _ x hx y (by omega) (by omega))

/-! ## The whole -/

/-- A program in its place: each function's code, made by the compiler with any first label; calls go only to what `reach` says, and all loops did settle. -/
structure Linked (F : Program) (reach : Nat → Nat → Bool) (P : Nat → Option I) (L : String → Nat) : Prop where
  self : ∀ a, reach a a = true
  trans : ∀ a b c, reach a b = true → reach b c = true → reach a c = true
  code : ∀ h a b, F h = some (a, b) → ∃ n itself, AtM P L (L (funL h)) (fnCode reach itself h a b n)
  calls : ∀ h a b, F h = some (a, b) → calls reach h b = true
  settled : ∀ h a b, F h = some (a, b) → settled reach h b [Option.none] = true

/-- What the theorem says of one expression. -/
def Right (reach : Nat → Nat → Bool) (P : Nat → Option I) (L : String → Nat) (e : E) (σ : Env) (r : Res) (σ' : Env) : Prop :=
  ∀ (f : Nat) (g : Int) (tag : Bool) (pc n k : Nat) (o : List V) (st : List Int) (m : M), calls reach f e = true → settled reach f e o = true →
    AtM P L pc (comp reach f e tag n k o) → Agree f g (live reach f e o) σ m →
    Post P L reach f g tag pc (pc + size (comp reach f e tag n k o)) o k st m σ' r

theorem Post.one {c : Int} (p : Post P L reach f g true pc pc' o k st m σ1 (.vals [c])) :
    ∃ m', Goes P L pc ⟨st, m⟩ pc' ⟨c :: st, m'⟩ ∧ Agree f g o σ1 m' ∧ Frame reach f m m' := by
  obtain ⟨cs', m', a, b, c, d⟩ := p; rcases b with rfl | ⟨h, _⟩
  · exact ⟨m', a, c, d⟩
  · cases h
theorem Post.all {cs : List Int} (p : Post P L reach f g true pc pc' o k st m σ1 (.vals cs)) :
    ∃ m', Goes P L pc ⟨st, m⟩ pc' ⟨cs.reverse ++ st, m'⟩ ∧ Agree f g o σ1 m' ∧ Frame reach f m m' := by
  obtain ⟨cs', m', a, b, c, d⟩ := p; rcases b with rfl | ⟨h, _⟩
  · exact ⟨m', a, c, d⟩
  · cases h
theorem Post.test {c : Int} (p : Post P L reach f g tag pc pc' o k st m σ1 (.vals [c])) :
    ∃ t m', Goes P L pc ⟨st, m⟩ pc' ⟨t :: st, m'⟩ ∧ (t = 0 ↔ c = 0) ∧ Agree f g o σ1 m' ∧ Frame reach f m m' := by
  obtain ⟨cs', m', a, b, c, d⟩ := p; rcases b with rfl | ⟨h, x, t, e, rfl, i⟩
  · exact ⟨_, m', a, Iff.rfl, c, d⟩
  · cases e; exact ⟨t, m', a, i, c, d⟩
theorem Post.value {c : Int} (s : Goes P L pc ⟨st, m⟩ pc' ⟨c :: st, m1⟩) (a : Agree f g o σ1 m1) (fr : Frame reach f m m1) : Post P L reach f g tag pc pc' o k st m σ1 (.vals [c]) :=
  ⟨[c], m1, s, .inl rfl, a, fr⟩

theorem Ev.still {e : E} {σ σ' : Env} (h : Ev F e σ r σ') : sets e = false → σ' = σ := by
  induction h <;> intro s <;> simp_all [sets]

/-- A function, if its body is right: called with its arguments and where to go on, it goes there with its value in their place, and only what it reaches has changed. -/
theorem function_right (lk : Linked F reach P L) {h : Nat} {cs : List Int} {body : E} {σ' : Env} (hF : F h = some (cs.length, body))
    (ih : Right reach P L body (fun i => cs[i]?) r σ') (b : Nat) (st : List Int) (m : M) :
    (∀ c, r.gives c → ∃ m', Goes P L (L (funL h)) ⟨(b : Int) :: cs.reverse ++ st, m⟩ b ⟨c :: st, m'⟩ ∧ ∀ a w, reach h a = false → m' (cell a w) = m (cell a w)) ∧
    (∀ n a, r = .err n a → ∃ st' m', Goes P L (L (funL h)) ⟨(b : Int) :: cs.reverse ++ st, m⟩ (L "raise") ⟨n :: st', m'⟩ ∧ m' .A = a) := by
  obtain ⟨n, itself, at0⟩ := lk.code _ _ _ hF
  unfold fnCode at at0; rw [AtM.append, AtM.append, AtM.append, AtM.append, AtM.is, AtM.is] at at0
  obtain ⟨-, a1, a2, ⟨a3, -⟩, a4⟩ := at0
  simp only [size, size_is, Nat.add_zero] at a1 a2 a3 a4
  let vals : R → Int := fun r => match r with | .loc _ i => cs.getD i 0 | _ => 0
  let rs := (List.range cs.length).map (R.loc h)
  have ev : rs.map vals = cs := by
    apply List.ext_getElem <;> simp [rs, vals]
    intro i hi; simp [hi]
  let m1 := puts (m.put (.home h) b) rs.reverse vals
  have run1 : run (I.set (.home h) :: ((if itself then [room] else []) ++ rs.reverse.map I.set)) ⟨(b : Int) :: cs.reverse ++ st, m⟩ = .done ⟨st, m1⟩ := by
    have r := run_sets rs.reverse vals [] st (m.put (.home h) b)
    rw [List.map_reverse, List.map_reverse, ev] at r
    simp only [List.append_nil] at r
    rw [← List.map_reverse] at r
    cases itself <;> simpa [run] using r
  have mh : m1 (.home h) = b := by simp [m1, rs, puts, M.put]
  have ml : ∀ i (_ : i < cs.length), m1 (.loc h i) = cs[i] := by intro i hi; simp [m1, rs, puts, hi, vals]
  have mo : ∀ a w, a ≠ h → m1 (cell a w) = m (cell a w) := by intro a w ne; cases w <;> simp [m1, rs, puts, cell, M.put, ne, Ne.symm ne]
  have s1 := Goes.done (L := L) a1 run1
  have p := ih h b true _ n 0 [Option.none] st m1 (lk.calls _ _ _ hF) (lk.settled _ _ _ hF) a2
    ⟨fun i c _ e => by obtain ⟨hi, e⟩ := List.getElem?_eq_some_iff.mp e; rw [ml i hi, e], fun _ => mh⟩
  have ne : ∀ a, reach h a = false → a ≠ h := fun a ha e => by rw [e, lk.self] at ha; cases ha
  have fin : ∀ (c : Int) m', m' (.home h) = (b : Int) → Goes P L (L (finL h)) ⟨c :: st, m'⟩ b ⟨c :: st, m'⟩ := fun c m' e =>
    Goes.backs (a3 ▸ a4) (by simp [run, e])
  constructor
  · intro c hc
    match r, hc, p with
    | .vals [c'], rfl, p => obtain ⟨m', x, y, z⟩ := p.one
                            exact ⟨m', (s1.trans x).trans (a3 ▸ fin _ m' (y.2 (by simp))), fun a w q => (z a w (ne a q) q).trans (mo a w (ne a q))⟩
    | .ret c', rfl, p => obtain ⟨m', x, y, z⟩ := p [] st rfl rfl
                         exact ⟨m', (s1.trans x).trans (fin _ m' y), fun a w q => (z a w (ne a q) q).trans (mo a w (ne a q))⟩
  · rintro n a rfl; obtain ⟨st', m', x, y⟩ := p; exact ⟨st', m', s1.trans x, y⟩

theorem Goes.to {a b c : Nat} {s t : S} (h : Goes P L a s b t) (e : b = c) : Goes P L a s c t := e ▸ h
theorem run_zb {t : Int} {l : String} (h : t ≠ 0) : run [zb l] ⟨t :: st, m⟩ = .done ⟨st, m⟩ := by simp [run, h]

theorem comp_op (f : Nat) (p : Op) (a b : E) (tag : Bool) (n k : Nat) (o : List V) :
    (∃ j, b = .num j ∧ comp reach f (.op p a b) tag n k o = comp reach f a true n k (live reach f b o) ++ is (opK tag j p)) ∨
    comp reach f (.op p a b) tag n k o = comp reach f a true n k (live reach f b o) ++ (comp reach f b true (n + labels a) (k + 1) o ++ is (opCode tag p)) := by
  cases b <;> simp [comp]

theorem args_length {e : E} {σ σ' : Env} (h : Ev F e σ r σ') : isArgs e = true → ∀ cs, r = .vals cs → cs.length = args e := by
  induction h with
  | nil => intro _ cs q; cases q; rfl
  | arg _ _ _ ih => intro s cs q; cases q; simp [args, ih s _ rfl]
  | argX _ hr _ => intro _ cs q; subst q; exact hr.elim
  | argY _ _ hr _ _ => intro _ cs q; subst q; exact hr.elim
  | _ => intro s; cases s

theorem wanted_cell (f : Nat) (o : List V) (v : V) : cell f v ∈ (want o).map (cell f) ↔ v ∈ o := by
  simp only [List.mem_map]
  exact ⟨fun ⟨w, a, b⟩ => by rw [(cell_inj b).2] at a; exact mem_want.mp a, fun h => ⟨v, mem_want.mpr h, rfl⟩⟩
theorem wanted_A (f : Nat) (o : List V) : A ∉ (want o).map (cell f) := by simp only [List.mem_map]; rintro ⟨w, _, b⟩; exact cell_A f w b

/-- A call of h from f.  When its arguments have been worked out, control goes to h with them on the stack, over what is kept there (`under`), and the place b to
come back to.  If it comes back with a value c, whatever it has done to what it reaches, then what was wanted after the call is right. -/
theorem call_ready (lk : Linked F reach P L) {h f : Nat} {as : E} {cs : List Int} {σ σ1 : Env} {tag : Bool} {n : Nat} (ha : Ev F as σ (.vals cs) σ1) (iha : Right reach P L as σ (.vals cs) σ1)
    (hc : calls reach f (.call h as) = true) (s : settled reach f (.call h as) o = true) (at0 : AtM P L pc (comp reach f (.call h as) tag n k o))
    (w : Agree f g (live reach f (.call h as) o) σ m) :
    ∃ (b : Nat) (m1 : M) (under : List Int), Goes P L pc ⟨st, m⟩ (L (funL h)) ⟨(b : Int) :: cs.reverse ++ (under ++ st), m1⟩ ∧ Frame reach f m m1 ∧
      ∀ c m2, (∀ a v, reach h a = false → m2 (cell a v) = m1 (cell a v)) →
        ∃ m3, Goes P L b ⟨c :: (under ++ st), m2⟩ (pc + size (comp reach f (.call h as) tag n k o)) ⟨c :: st, m3⟩ ∧ Agree f g o σ1 m3 ∧ Frame reach f m2 m3 := by
  simp only [calls, Bool.and_eq_true] at hc
  have len := args_length ha hc.2 cs rfl
  have others : ∀ {m2 m3 : M}, (∀ r, r ∉ (want o).map (cell f) → r ≠ A → m3 r = m2 r) → Frame reach f m2 m3 := fun q a v ne _ =>
    q _ (by simp only [List.mem_map]; rintro ⟨u, _, e⟩; exact ne (cell_inj e).1.symm) (cell_A a v)
  by_cases rec : reach h f = true
  · by_cases st1 : sets as = true
    · -- the arguments change variables: what is wanted is kept after them
      simp only [comp, settled, live, if_pos rec, if_pos st1, AtM.append, AtM.is, At.append, size_append, size_is] at at0 s w ⊢
      obtain ⟨a1, ⟨⟨a2, a3⟩, a4⟩, a5⟩ := at0
      obtain ⟨m1, x1, y1, z1⟩ := (iha f g true pc n k o st m hc.1.2 s a1 w).all
      by_cases e : (want o).map (cell f) = []
      · rw [e] at a2 a3 a4 a5 ⊢
        have no : ∀ v, v ∉ o := fun v q => by have := (wanted_cell f o v).mpr q; rw [e] at this; cases this
        simp only [List.map_nil, List.length_nil, again, restore, if_pos, Nat.add_zero, List.append_nil, Nat.zero_add] at a4 ⊢
        exact ⟨_, m1, [], x1.trans (Goes.jsr a4), z1, fun c m2 _ => ⟨m2, .refl _ _, ⟨fun i _ q => absurd q (no _), fun q => absurd q (no _)⟩, .refl _⟩⟩
      · have p := run_picks (((want o).map (cell f)).map m1).reverse cs st [] m1 cs.length [] (by simp) (by simp)
        have s2 := Goes.done (L := L) (s := ⟨cs.reverse ++ st, m1⟩) (t := ⟨cs.reverse ++ ((((want o).map (cell f)).map m1).reverse ++ cs.reverse ++ st), m1⟩) ((At.append _).mpr ⟨a2, a3⟩) (by
          rw [run_gets]; unfold again; rw [if_neg e, ← len]; simpa [run] using p)
        simp only [List.length_append] at s2 a4 a5
        have s3 := Goes.jsr (L := L) (s := ⟨cs.reverse ++ ((((want o).map (cell f)).map m1).reverse ++ cs.reverse ++ st), m1⟩) a4
        refine ⟨_, m1, (((want o).map (cell f)).map m1).reverse ++ cs.reverse, (x1.trans s2).trans s3, z1, fun c m2 q => ?_⟩
        obtain ⟨m3, r, k1, k2⟩ := restore_correct ((want o).map (cell f)) c cs.reverse st m1 m2 (wanted_A f o) (fun q => absurd q e)
        rw [List.length_reverse, len] at r
        refine ⟨m3, ?_, y1.cells fun v hv => k1 _ ((wanted_cell f o v).mpr hv), others k2⟩
        have := Goes.done (L := L) a5 r
        simpa [Nat.add_assoc, Nat.add_comm, Nat.add_left_comm] using this
    · -- they do not: it is kept before
      have still := ha.still (by simpa using st1)
      subst still
      simp only [comp, settled, live, if_pos rec, if_neg st1, AtM.append, AtM.is, At.append, size_append, size_is] at at0 s w ⊢
      obtain ⟨a1, a2, a3, a4⟩ := at0
      have s1 := Goes.done (L := L) (s := ⟨st, m⟩) (t := ⟨(((want o).map (cell f)).map m).reverse ++ st, m⟩) a1 (by have := run_gets ((want o).map (cell f)) [] st m; simpa [run] using this)
      obtain ⟨m1, x1, y1, z1⟩ := (iha f g true _ n _ [] _ m hc.1.2 s a2 (w.less (by intro v hv; simp [hv]))).all
      refine ⟨_, m1, _, (s1.trans x1).trans (Goes.jsr a3), z1, fun c m2 q => ?_⟩
      obtain ⟨m3, r, k1, k2⟩ := restore_correct ((want o).map (cell f)) c [] st m m2 (wanted_A f o) (fun _ => rfl)
      refine ⟨m3, ?_, (w.less (o' := o) (by intro v hv; simp [hv])).cells fun v hv => k1 _ ((wanted_cell f o v).mpr hv), others k2⟩
      have := Goes.done (L := L) a4 (by simpa using r)
      simpa [Nat.add_assoc, Nat.add_comm, Nat.add_left_comm] using this
  · -- h does not come back to f, so it cannot change its cells
    simp only [comp, settled, live, if_neg rec, AtM.append, AtM.is, size_append, size_is] at at0 s w ⊢
    obtain ⟨m1, x1, y1, z1⟩ := (iha f g true pc n k o st m hc.1.2 s at0.1 w).all
    exact ⟨_, m1, [], x1.trans (Goes.jsr at0.2), z1, fun c m2 q => ⟨m2, .refl _ _, y1.cells fun v _ => q f v (by simpa using rec), .refl _⟩⟩

/-- What a call of h may change is what f reaches. -/
theorem Linked.frame (lk : Linked F reach P L) {f h : Nat} (r : reach f h = true) {m m' : M} (q : ∀ a v, reach h a = false → m' (cell a v) = m (cell a v)) : Frame reach f m m' :=
  fun a v _ no => q a v (by cases e : reach h a with | false => rfl | true => rw [lk.trans f h a r e] at no; cases no)

theorem expression_right (hs : Support P L) (lk : Linked F reach P L) {e : E} {σ σ' : Env} (h : Ev F e σ r σ') : Right reach P L e σ r σ' := by
  induction h with
  | num ok => intro f g tag pc n k o st m c s a w
              exact Post.value (Goes.done (c := [int _]) (by simpa [comp, AtM, At] using a) rfl) w (.refl m)
  | @var σ i c hc =>
    intro f g tag pc n k o st m _ s a w
    have e : m (.loc f i) = c := w.1 i c (by simp [live]) hc
    exact Post.value (Goes.done (c := [get (cell f (some i))]) (by simpa [comp, AtM, At] using a) (by simp [run, cell, e])) (w.less (by intro v hv; simp [live, hv])) (.refl m)
  | @set σ σ' i e c _ ih =>
    intro f g tag pc n k o st m hc s a w
    simp only [comp, AtM.append, AtM.is, size_append, size_is] at a ⊢
    obtain ⟨m', x, y, z⟩ := (ih f g true pc n k _ st m hc s a.1 w).one
    refine Post.value (m1 := m'.put (cell f (some i)) c) ?_ ?_ ?_
    · rw [← Nat.add_assoc]; exact x.trans (Goes.done a.2 (by simp [run]))
    · constructor
      · intro j d hj hd; by_cases q : j = i
        · subst q; simp [Env.put] at hd; simp [M.put, cell, hd]
        · simp [Env.put, q] at hd; simp [M.put, cell, q]; exact y.1 j d (by simp [hj, q]) hd
      · intro hj; simp [M.put, cell]; exact y.2 (by simp [hj])
    · refine z.trans fun a w ne _ => ?_
      simp only [M.put]; rw [if_neg]; intro q; exact ne (cell_inj q).1
  | setX _ hr ih =>
    intro f g tag pc n k o st m hc s a w
    simp only [comp, AtM.append] at a
    exact (ih f g true pc n k _ st m hc s a.1 w).stop hr
  | @op σ σ1 σ2 p a b x y ha hb ox oy iha ihb =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true] at hc s
    have finish : ∀ {pc1 pc2 : Nat} {m1 : M} {s1 : S}, Goes P L pc ⟨st, m⟩ pc1 s1 → Agree f g o σ2 m1 → Frame reach f m m1 →
        Did P L tag pc1 pc2 s1 st m1 (16 * x) (p.rule x y) → Post P L reach f g tag pc pc2 o k st m σ2 ((p.rule x y).res (16 * x)) := by
      intro pc1 pc2 m1 s1 x1 y1 z1 d
      cases hr : p.rule x y with
      | value v => rw [hr] at d; obtain ⟨t, m', d1, d2, d3⟩ := d
                   exact ⟨[t], m', x1.trans d1, d2, y1.cells (fun w _ => same_cell d3 f w), z1.trans d3.frame⟩
      | error n => rw [hr] at d; obtain ⟨st', m', d1, d2⟩ := d; exact ⟨st', m', x1.trans d1, d2⟩
    rcases comp_op (reach := reach) f p a b tag n k o with ⟨j, rfl, e⟩ | e
    · rw [e] at at0 ⊢; simp only [AtM.append, AtM.is, size_append, size_is] at at0 ⊢
      generalize hv : Res.vals [16 * y] = rv at hb
      cases hb with | num ok => ?_
      have : j = y := by simp at hv; omega
      subst this
      obtain ⟨m1, x1, y1, z1⟩ := (iha f g true pc n k _ st m hc.1 s.1 at0.1 w).one
      rw [← Nat.add_assoc]; exact finish x1 y1 z1 (opK_correct hs p ox oy at0.2)
    · rw [e] at at0 ⊢; simp only [AtM.append, AtM.is, size_append, size_is] at at0 ⊢
      obtain ⟨m1, x1, y1, z1⟩ := (iha f g true pc n k _ st m hc.1 s.1 at0.1 w).one
      obtain ⟨m2, x2, y2, z2⟩ := (ihb f g true _ _ (k + 1) o (16 * x :: st) m1 hc.2 s.2 at0.2.1 y1).one
      rw [← Nat.add_assoc, ← Nat.add_assoc]; exact finish (x1.trans x2) y2 (z1.trans z2) (opCode_correct hs p ox oy at0.2.2)
  | @opX σ σ1 p a b r _ hr ih =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true] at hc s
    have at1 : AtM P L pc (comp reach f a true n k (live reach f b o)) := by
      rcases comp_op (reach := reach) f p a b tag n k o with ⟨j, -, e⟩ | e <;> rw [e, AtM.append] at at0 <;> exact at0.1
    exact (ih f g true pc n k _ st m hc.1 s.1 at1 w).stop hr
  | @opY σ σ1 σ2 p a b c r _ hb hr iha ihb =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true] at hc s
    rcases comp_op (reach := reach) f p a b tag n k o with ⟨j, rfl, e⟩ | e
    · cases hb; exact hr.elim
    · rw [e] at at0; simp only [AtM.append] at at0
      obtain ⟨m1, x1, y1, z1⟩ := (iha f g true pc n k _ st m hc.1 s.1 at0.1 w).one
      exact Post.after (j := [c]) x1 z1 hr (ihb f g true _ _ (k + 1) o (c :: st) m1 hc.2 s.2 at0.2.1 y1)
  | @yes σ σ1 σ2 c a b x r _ hx _ ihc iha =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true] at hc s
    simp only [comp, AtM.append, AtM, size_append, size, Nat.zero_add, Nat.add_zero, and_true] at at0 ⊢
    obtain ⟨at1, at2, at3, ⟨at4, at5⟩, at6, at7⟩ := at0
    obtain ⟨t, m1, x1, e1, y1, z1⟩ := (ihc f g false pc _ k _ st m hc.1.1 s.1.1 at1 w).test
    have s2 : Goes P L _ ⟨t :: st, m1⟩ _ ⟨st, m1⟩ := Goes.done (c := [zb (L1 n)]) ⟨at2, trivial⟩ (run_zb (by omega))
    have p := iha f g true _ _ k o st m1 hc.1.2 s.1.2 at3 (y1.less (by intro v hv; simp [hv]))
    cases r with
    | vals cs => obtain ⟨m2, x2, y2, z2⟩ := p.all
                 have s3 : Goes P L _ ⟨cs.reverse ++ st, m2⟩ _ ⟨cs.reverse ++ st, m2⟩ := Goes.goes (c := [go (L1 (n + 1))]) ⟨at4, trivial⟩ rfl
                 refine ⟨cs, m2, ((x1.trans s2).trans (x2.trans s3)).trans ?_, .inl rfl, y2, z1.trans z2⟩
                 rw [at7]; simp only [Nat.add_assoc, Nat.add_comm 1, Nat.add_left_comm 1]; exact .refl _ _
    | ret => exact Post.then' (x1.trans s2) z1 (p.stop trivial)
    | err => exact Post.then' (x1.trans s2) z1 (p.stop trivial)
  | @no σ σ1 σ2 c a b r _ _ ihc ihb =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true] at hc s
    simp only [comp, AtM.append, AtM, size_append, size, Nat.zero_add, Nat.add_zero, and_true] at at0 ⊢
    obtain ⟨at1, at2, at3, ⟨at4, at5⟩, at6, at7⟩ := at0
    obtain ⟨t, m1, x1, e1, y1, z1⟩ := (ihc f g false pc _ k _ st m hc.1.1 s.1.1 at1 w).test
    have s2 : Goes P L _ ⟨t :: st, m1⟩ (L (L1 n)) ⟨st, m1⟩ := Goes.goes (c := [zb (L1 n)]) ⟨at2, trivial⟩ (by simp [run, e1.mpr rfl])
    rw [at5] at s2
    have p := ihb f g true _ _ k o st m1 hc.2 s.2 at6 (y1.less (by intro v hv; simp [hv]))
    cases r with
    | vals cs => obtain ⟨m2, x2, y2, z2⟩ := p.all
                 refine ⟨cs, m2, ((x1.trans s2).trans x2).trans ?_, .inl rfl, y2, z1.trans z2⟩
                 simp only [Nat.add_assoc, Nat.add_comm 1, Nat.add_left_comm 1]; exact .refl _ _
    | ret => exact Post.then' (x1.trans s2) z1 (p.stop trivial)
    | err => exact Post.then' (x1.trans s2) z1 (p.stop trivial)
  | iteX _ hr ih =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true] at hc s
    simp only [comp, AtM.append] at at0
    exact (ih f g false pc _ k _ st m hc.1.1 s.1.1 at0.1 w).stop hr
  | @seq σ σ1 σ2 a b c r _ _ iha ihb =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true] at hc s
    simp only [comp, AtM.append, AtM, size_append, size, Nat.zero_add, and_true] at at0 ⊢
    obtain ⟨at1, at2, at3⟩ := at0
    obtain ⟨m1, x1, y1, z1⟩ := (iha f g true pc n k _ st m hc.1 s.1 at1 w).one
    have s2 : Goes P L _ ⟨c :: st, m1⟩ _ ⟨st, m1⟩ := Goes.done (c := [drop]) ⟨at2, trivial⟩ (by simp [run])
    have p := ihb f g true _ _ k o st m1 hc.2 s.2 at3 y1
    have p' := Post.then' (x1.trans s2) z1 p
    simp only [List.length_singleton, Nat.add_assoc] at p' ⊢
    cases r with
    | vals cs => obtain ⟨m2, x2, y2, z2⟩ := p'.all; exact ⟨cs, m2, x2, .inl rfl, y2, z2⟩
    | ret => exact p'.stop trivial
    | err => exact p'.stop trivial
  | seqX _ hr ih =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true] at hc s
    simp only [comp, AtM.append] at at0
    exact (ih f g true pc n k _ st m hc.1 s.1 at0.1 w).stop hr
  | @out σ σ1 c b _ ihc =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true, List.all_eq_true, List.contains_iff_mem] at hc s
    simp only [comp, AtM.append, AtM, size_append, size, Nat.zero_add, Nat.add_zero, and_true] at at0 ⊢
    obtain ⟨at0, at1, at2, at3, at4, at5, at6, at7⟩ := at0
    obtain ⟨t, m1, x1, e1, y1, z1⟩ := (ihc f g false pc _ k _ st m hc.1 s.1.2 at1 (w.less s.1.1)).test
    have s2 : Goes P L _ ⟨t :: st, m1⟩ (L (L1 (n + 1))) ⟨st, m1⟩ := Goes.goes (c := [zb (L1 (n + 1))]) ⟨at2, trivial⟩ (by simp [run, e1.mpr rfl])
    rw [at6] at s2
    have s3 : Goes P L _ ⟨st, m1⟩ _ ⟨1 :: st, m1⟩ := Goes.done (c := [I.none]) ⟨at7, trivial⟩ (by simp [run])
    exact Post.value (((x1.trans s2).trans s3).to (by simp only [List.length_singleton]; omega)) (y1.less (by intro v hv; simp [hv])) z1
  | @round σ σ1 σ2 σ3 c b x y r _ hx _ _ ihc ihb ihl =>
    intro f g tag pc n k o st m hc s at0 w
    have hc0 := hc; have s0 := s; have at00 := at0
    simp only [calls, settled, Bool.and_eq_true, List.all_eq_true, List.contains_iff_mem] at hc s
    simp only [comp, AtM.append, AtM, size_append, size, Nat.zero_add, Nat.add_zero, and_true] at at0
    obtain ⟨at0, at1, at2, at3, at4, at5, at6, at7⟩ := at0
    obtain ⟨t, m1, x1, e1, y1, z1⟩ := (ihc f g false pc _ k _ st m hc.1 s.1.2 at1 (w.less s.1.1)).test
    have s2 : Goes P L _ ⟨t :: st, m1⟩ _ ⟨st, m1⟩ := Goes.done (c := [zb (L1 (n + 1))]) ⟨at2, trivial⟩ (run_zb (by omega))
    obtain ⟨m2, x2, y2, z2⟩ := (ihb f g true _ _ k _ st m1 hc.2 s.2 at3 (y1.less (by intro v hv; simp [hv]))).one
    have s3 : Goes P L _ ⟨y :: st, m2⟩ (L (L1 n)) ⟨st, m2⟩ := Goes.goes (c := [drop, go (L1 n)]) ⟨at4, at5, trivial⟩ (by simp [run])
    rw [at0] at s3
    exact Post.then' (((x1.trans s2).trans x2).trans s3) (z1.trans z2) (ihl f g tag pc n k o st m2 hc0 s0 at00 y2)
  | loopX _ hr ih =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true, List.all_eq_true, List.contains_iff_mem] at hc s
    simp only [comp, AtM.append, AtM, size, Nat.zero_add, Nat.add_zero, and_true] at at0
    exact (ih f g false pc _ k _ st m hc.1 s.1.2 at0.2.1 (w.less s.1.1)).stop hr
  | @loopY σ σ1 σ2 c b x r _ hx _ hr ihc ihb =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true, List.all_eq_true, List.contains_iff_mem] at hc s
    simp only [comp, AtM.append, AtM, size, Nat.zero_add, Nat.add_zero, and_true] at at0
    obtain ⟨at0, at1, at2, at3, -⟩ := at0
    obtain ⟨t, m1, x1, e1, y1, z1⟩ := (ihc f g false pc _ k _ st m hc.1 s.1.2 at1 (w.less s.1.1)).test
    have s2 : Goes P L _ ⟨t :: st, m1⟩ _ ⟨st, m1⟩ := Goes.done (c := [zb (L1 (n + 1))]) ⟨at2, trivial⟩ (run_zb (by omega))
    exact (Post.then' (x1.trans s2) z1 (ihb f g true _ _ k _ st m1 hc.2 s.2 at3 (y1.less (by intro v hv; simp [hv])))).stop hr
  | @ret σ σ1 e c _ ih =>
    intro f g tag pc n k o st m hc s at0 w junk base e1 l
    simp only [comp, AtM.append, AtM.is, At.append] at at0
    obtain ⟨m1, x1, y1, z1⟩ := (ih f g true pc n k _ st m hc s at0.1 w).one
    obtain ⟨m2, u, same⟩ := under_correct k c junk base l m1
    subst e1
    refine ⟨m2, (x1.trans (Goes.done at0.2.1 u)).trans (Goes.goes at0.2.2 rfl), ?_, z1.trans fun a w _ _ => same _ (cell_A a w)⟩
    rw [same _ (by simp)]; exact y1.2 (by simp)
  | retX _ hr ih =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [comp, AtM.append] at at0
    exact (ih f g true pc n k _ st m hc s at0.1 w).stop hr
  | nil => intro f g tag pc n k o st m _ _ _ w; exact ⟨[], m, .refl _ _, .inl rfl, w, .refl m⟩
  | @arg σ σ1 σ2 a as c cs _ _ iha ihb =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true] at hc s
    simp only [comp, AtM.append, size_append] at at0 ⊢
    obtain ⟨m1, x1, y1, z1⟩ := (iha f g true pc n k _ st m hc.1 s.1 at0.1 w).one
    obtain ⟨m2, x2, y2, z2⟩ := (ihb f g true _ _ (k + 1) o (c :: st) m1 hc.2 s.2 at0.2 y1).all
    exact ⟨c :: cs, m2, by simpa [Nat.add_assoc] using x1.trans x2, .inl rfl, y2, z1.trans z2⟩
  | argX _ hr ih =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true] at hc s
    simp only [comp, AtM.append] at at0
    exact (ih f g true pc n k _ st m hc.1 s.1 at0.1 w).stop hr
  | @argY σ σ1 σ2 a as c r _ _ hr iha ihb =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, settled, Bool.and_eq_true] at hc s
    simp only [comp, AtM.append] at at0
    obtain ⟨m1, x1, y1, z1⟩ := (iha f g true pc n k _ st m hc.1 s.1 at0.1 w).one
    exact Post.after (j := [c]) x1 z1 hr (ihb f g true _ _ (k + 1) o (c :: st) m1 hc.2 s.2 at0.2 y1)
  | @call σ σ1 σ2 h as cs body r c ha hF _ hg iha ihb =>
    intro f g tag pc n k o st m hc s at0 w
    obtain ⟨b, m1, under, x1, z1, back⟩ := call_ready (st := st) lk ha iha hc s at0 w
    obtain ⟨m2, x2, q⟩ := (function_right lk hF ihb b (under ++ st) m1).1 c hg
    obtain ⟨m3, x3, y3, z3⟩ := back c m2 q
    simp only [calls, Bool.and_eq_true] at hc
    exact Post.value ((x1.trans x2).trans x3) y3 ((z1.trans (lk.frame hc.1.1 q)).trans z3)
  | @callE σ σ1 σ2 h as cs body n' a ha hF _ iha ihb =>
    intro f g tag pc n k o st m hc s at0 w
    obtain ⟨b, m1, under, x1, z1, _⟩ := call_ready (st := st) lk ha iha hc s at0 w
    obtain ⟨st', m2, x2, q⟩ := (function_right lk hF ihb b (under ++ st) m1).2 _ _ rfl
    exact ⟨st', m2, x1.trans x2, q⟩
  | @callX σ σ1 h as r _ hr ih =>
    intro f g tag pc n k o st m hc s at0 w
    simp only [calls, Bool.and_eq_true] at hc
    by_cases rec : reach h f = true
    · by_cases st1 : sets as = true
      · simp only [comp, settled, live, if_pos rec, if_pos st1, AtM.append] at at0 s w
        exact (ih f g true pc n k o st m hc.1.2 s at0.1 w).stop hr
      · simp only [comp, settled, live, if_pos rec, if_neg st1, AtM.append, AtM.is, size_is] at at0 s w
        have s1 := Goes.done (L := L) (s := ⟨st, m⟩) (t := ⟨(((want o).map (cell f)).map m).reverse ++ st, m⟩) at0.1 (by have := run_gets ((want o).map (cell f)) [] st m; simpa [run] using this)
        have p := ih f g true _ n _ [] ((((want o).map (cell f)).map m).reverse ++ st) m hc.1.2 s at0.2.1 (w.less (by intro v hv; simp [hv]))
        have e : k + (want o).length = k + (((want o).map (cell f)).map m).reverse.length := by simp
        exact Post.after s1 (.refl m) hr (Post.count e p)
    · simp only [comp, settled, live, if_neg rec, AtM.append] at at0 s w
      exact (ih f g true pc n k o st m hc.1.2 s at0.1 w).stop hr

/-! ## What it comes to -/

/-- For every program that the small compiler makes and every call: if by the evaluator's rules the function gives c, the compiled one, called with the same
arguments, goes back to where it was called from with c in their place, and has changed no cell of a function it does not reach. -/
theorem compiler_correct (hs : Support P L) (lk : Linked F reach P L) {h : Nat} {cs : List Int} {body : E} {σ' : Env} {r : Res} {c : Int}
    (hF : F h = some (cs.length, body)) (ev : Ev F body (fun i => cs[i]?) r σ') (hr : r.gives c) (b : Nat) (st : List Int) (m : M) :
    ∃ m', Goes P L (L (funL h)) ⟨(b : Int) :: cs.reverse ++ st, m⟩ b ⟨c :: st, m'⟩ ∧ ∀ a v, reach h a = false → m' (cell a v) = m (cell a v) :=
  (function_right lk hF (expression_right hs lk ev) b st m).1 c hr
/-- And if it raises an error, so does the compiled one: the same, about the same argument. -/
theorem compiler_errors (hs : Support P L) (lk : Linked F reach P L) {h : Nat} {cs : List Int} {body : E} {σ' : Env} {n a : Int}
    (hF : F h = some (cs.length, body)) (ev : Ev F body (fun i => cs[i]?) (.err n a) σ') (b : Nat) (st : List Int) (m : M) :
    ∃ st' m', Goes P L (L (funL h)) ⟨(b : Int) :: cs.reverse ++ st, m⟩ (L "raise") ⟨n :: st', m'⟩ ∧ m' .A = a :=
  (function_right lk hF (expression_right hs lk ev) b st m).2 n a rfl

/-! ## There is such a place

The theorems above ask for a program P in which everything is where the labels say.  `place` gives one for every program that passes `check`. -/

def marks : List J → List String | [] => [] | .i _ :: c => marks c | .mark l :: c => l :: marks c
def ops : List J → List I | [] => [] | .i x :: c => x :: ops c | .mark _ :: c => ops c
def spot : List J → String → Nat | [], _ => 0 | .i _ :: c, l => spot c l + 1 | .mark l' :: c, l => if l = l' then 0 else spot c l

theorem at_ops (c : List J) (L : String → Nat) (P : Nat → Option I) (pc : Nat) (hd : (marks c).Nodup) (hL : ∀ l ∈ marks c, L l = pc + spot c l)
    (hP : ∀ i, i < (ops c).length → P (pc + i) = (ops c)[i]?) : AtM P L pc c := by
  induction c generalizing pc with
  | nil => trivial
  | cons j c ih => cases j with
    | i x => refine ⟨by simpa [ops] using hP 0 (by simp [ops]), ih (pc + 1) hd (fun l h => by rw [hL l h]; simp [spot]; omega) fun i h => ?_⟩
             have := hP (i + 1) (by simp [ops]; exact h)
             rw [show pc + 1 + i = pc + (i + 1) by omega, this]; simp [ops]
    | mark l => simp only [marks, List.nodup_cons] at hd
                refine ⟨by simpa [spot] using hL l (by simp [marks]), ih pc hd.2 (fun l' h => ?_) hP⟩
                have ne : l' ≠ l := fun e => hd.1 (e ▸ h)
                simpa [spot, ne] using hL l' (by simp [marks, h])
theorem at_somewhere (c : List J) (h : (marks c).Nodup) : ∃ P L, AtM P L 0 c :=
  ⟨fun i => (ops c)[i]?, spot c, at_ops c _ _ 0 h (fun _ _ => by simp) (fun i _ => by simp)⟩

theorem at_part {cs : List (List J)} {c : List J} (hc : c ∈ cs) {pc : Nat} (h : AtM P L pc cs.flatten) : ∃ pc', AtM P L pc' c := by
  induction cs generalizing pc with
  | nil => cases hc
  | cons d cs ih =>
    rw [List.flatten_cons, AtM.append] at h
    rcases List.mem_cons.mp hc with rfl | hc
    · exact ⟨pc, h.1⟩
    · exact ih hc h.2

/-- A program as it is compiled: which functions each reaches by its calls, and for each function its first label, if it may come back to itself, how many parameters, and its body. -/
structure Source where
  reach : List (List Nat)
  fns : List (Nat × Bool × Nat × E)
def Source.reaches (u : Source) (a b : Nat) : Bool := a == b || (u.reach.getD a []).contains b
def Source.program (u : Source) : Program := fun h => u.fns[h]?.map fun x => (x.2.2.1, x.2.2.2)
def Source.fn (u : Source) (h : Nat) : List J := match u.fns[h]? with | some (n, i, a, b) => fnCode u.reaches i h a b n | Option.none => []
def Source.code (u : Source) : List (List J) :=
  (words ++ [("add", add), ("subtract", subtract), ("multiply", multiply), ("divide", divide), ("over", Glon.over)]).map (fun (l, c) => .mark l :: is c) ++ (List.range u.fns.length).map u.fn
def Source.check (u : Source) : Bool :=
  decide (marks u.code.flatten).Nodup && u.reach.all (fun l => l.all fun b => (u.reach.getD b []).all fun c => l.contains c) &&
    (List.range u.fns.length).all fun h => match u.fns[h]? with | some (_, _, _, b) => calls u.reaches h b && settled u.reaches h b [Option.none] | Option.none => true

theorem place (u : Source) (h : u.check = true) : ∃ P L, Support P L ∧ Linked u.program u.reaches P L := by
  simp only [Source.check, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true, List.mem_range] at h
  obtain ⟨⟨h1, h2⟩, h3⟩ := h
  obtain ⟨P, L, whole⟩ := at_somewhere _ h1
  have word : ∀ l c, (l, c) ∈ words ++ [("add", add), ("subtract", subtract), ("multiply", multiply), ("divide", divide), ("over", Glon.over)] → At P (L l) c := by
    intro l c hm
    obtain ⟨pc, a⟩ := at_part (c := .mark l :: is c) (by unfold Source.code; exact List.mem_append_left _ (List.mem_map.mpr ⟨(l, c), hm, rfl⟩)) whole
    exact a.1 ▸ AtM.is.mp a.2
  have find : ∀ (ws : List (String × List I)) l c, ws.lookup l = some c → (l, c) ∈ ws := by
    intro ws l c; induction ws with
    | nil => intro h; cases h
    | cons w ws ih => obtain ⟨l', c'⟩ := w; simp only [List.lookup]; split
                      · rename_i e; intro h; cases h; simp at e; simp [e]
                      · intro h; exact List.mem_cons_of_mem _ (ih h)
  have some_fn : ∀ h a b, u.program h = some (a, b) → ∃ n i, u.fns[h]? = some (n, i, a, b) ∧ h < u.fns.length := by
    intro h a b e; simp only [Source.program, Option.map_eq_some_iff] at e
    obtain ⟨⟨n, i, a', b'⟩, e, q⟩ := e; cases q; exact ⟨n, i, e, (List.getElem?_eq_some_iff.mp e).1⟩
  refine ⟨P, L, ⟨fun l c hl => word l c (List.mem_append_left _ (find _ _ _ hl)), word _ _ (by simp), word _ _ (by simp), word _ _ (by simp), word _ _ (by simp), word _ _ (by simp)⟩,
    ⟨fun a => by simp [Source.reaches], ?_, ?_, ?_, ?_⟩⟩
  · intro a b c ab bc
    simp only [Source.reaches, Bool.or_eq_true, beq_iff_eq, List.contains_iff_mem] at ab bc ⊢
    rcases ab with rfl | ab
    · exact bc
    · rcases bc with rfl | bc
      · exact .inr ab
      · refine .inr ?_
        have hm : u.reach.getD a [] ∈ u.reach := by
          rw [List.getD_eq_getElem?_getD] at ab ⊢
          cases e : u.reach[a]? with
          | none => rw [e] at ab; cases ab
          | some l => exact List.mem_of_getElem? e
        exact by simpa using h2 _ hm b ab c bc
  · intro h a b e; obtain ⟨n, i, e, lt⟩ := some_fn h a b e
    obtain ⟨pc, at1⟩ := at_part (c := u.fn h) (by unfold Source.code; exact List.mem_append_right _ (List.mem_map.mpr ⟨h, List.mem_range.mpr lt, rfl⟩)) whole
    simp only [Source.fn, e] at at1
    have : L (funL h) = pc := at1.1
    exact ⟨n, i, this ▸ at1⟩
  · intro h a b e; obtain ⟨n, i, e, lt⟩ := some_fn h a b e; have := h3 h lt; rw [e] at this; simp at this; exact this.1
  · intro h a b e; obtain ⟨n, i, e, lt⟩ := some_fn h a b e; have := h3 h lt; rw [e] at this; simp at this; exact this.2

/-! ## The rules, to be run

So that they can be compared with the evaluator itself: `eval` follows them for at most n steps down, and what it comes to is what the rules say. -/

/-- What a value goes on to; what stops is what it all comes to. -/
def one (x : Option (Res × Env)) (go : Int → Env → Option (Res × Env)) : Option (Res × Env) := match x with
  | some (.vals [c], σ1) => go c σ1
  | some (.vals _, _) | Option.none => Option.none
  | x => x
def eval (F : Program) : Nat → E → Env → Option (Res × Env)
  | 0, _, _ => Option.none
  | n + 1, e, σ =>
    match e with
    | .num k => if Ok k then some (.vals [16 * k], σ) else Option.none
    | .var i => (σ i).map fun c => (.vals [c], σ)
    | .set i e => one (eval F n e σ) fun c σ1 => some (.vals [c], σ1.put i c)
    | .op o a b => one (eval F n a σ) fun c σ1 => one (eval F n b σ1) fun d σ2 =>
        if c = 16 * (c / 16) ∧ d = 16 * (d / 16) ∧ Ok (c / 16) ∧ Ok (d / 16) then some ((o.rule (c / 16) (d / 16)).res c, σ2) else Option.none
    | .ite c a b => one (eval F n c σ) fun t σ1 => if t = 0 then eval F n b σ1 else if t = 16 * (t / 16) then eval F n a σ1 else Option.none
    | .seq a b => one (eval F n a σ) fun _ σ1 => eval F n b σ1
    | .loop c b => one (eval F n c σ) fun t σ1 => if t = 0 then some (.vals [1], σ1) else if t = 16 * (t / 16) then one (eval F n b σ1) fun _ σ2 => eval F n (.loop c b) σ2 else Option.none
    | .ret e => one (eval F n e σ) fun c σ1 => some (.ret c, σ1)
    | .nil => some (.vals [], σ)
    | .arg a as => one (eval F n a σ) fun c σ1 => match eval F n as σ1 with
        | some (.vals cs, σ2) => some (.vals (c :: cs), σ2)
        | x => x
    | .call g as => match eval F n as σ with
        | some (.vals cs, σ1) => match F g with
          | some (a, body) => if a = cs.length then match eval F n body (fun i => cs[i]?) with
              | some (.vals [c], _) | some (.ret c, _) => some (.vals [c], σ1)
              | some (.err n a, _) => some (.err n a, σ1)
              | _ => Option.none else Option.none
          | Option.none => Option.none
        | x => x

theorem one_right {x : Option (Res × Env)} {go : Int → Env → Option (Res × Env)} {r : Res} {σ' : Env} (h : one x go = some (r, σ')) :
    (∃ c σ1, x = some (.vals [c], σ1) ∧ go c σ1 = some (r, σ')) ∨ (r.stops ∧ x = some (r, σ')) := by
  unfold one at h; split at h
  · exact .inl ⟨_, _, rfl, h⟩
  · cases h
  · cases h
  · subst h; refine .inr ⟨?_, rfl⟩
    cases r with
    | vals cs => simp_all
    | _ => trivial

theorem eval_right {n : Nat} {e : E} {σ σ' : Env} {r : Res} (h : eval F n e σ = some (r, σ')) : Ev F e σ r σ' := by
  induction n generalizing e σ σ' r with
  | zero => cases h
  | succ n ih =>
    cases e with
    | num k => simp only [eval] at h; split at h <;> cases h; exact .num (by assumption)
    | var i => simp only [eval, Option.map_eq_some_iff] at h; obtain ⟨c, h, q⟩ := h; cases q; exact .var h
    | set i e =>
      rcases one_right h with ⟨c, σ1, a, h⟩ | ⟨a, b⟩
      · cases h; exact .set (ih a)
      · exact .setX (ih b) a
    | op o a b =>
      rcases one_right h with ⟨c, σ1, h1, h⟩ | ⟨a, b⟩
      · rcases one_right h with ⟨d, σ2, h2, h⟩ | ⟨a, b⟩
        · by_cases q : c = 16 * (c / 16) ∧ d = 16 * (d / 16) ∧ Ok (c / 16) ∧ Ok (d / 16)
          rotate_left
          · rw [if_neg q] at h; cases h
          rw [if_pos q] at h; cases h; obtain ⟨q1, q2, q3, q4⟩ := q
          have := Ev.op (o := o) (q1 ▸ ih h1) (q2 ▸ ih h2) q3 q4
          rwa [← q1] at this
        · exact .opY (ih h1) (ih b) a
      · exact .opX (ih b) a
    | ite c a b =>
      rcases one_right h with ⟨t, σ1, h1, h⟩ | ⟨a, b⟩
      · split at h
        · rename_i q; subst q; exact .no (ih h1) (ih h)
        · split at h
          · rename_i q q'; exact .yes (x := t / 16) (q' ▸ ih h1) (by omega) (ih h)
          · cases h
      · exact .iteX (ih b) a
    | seq a b =>
      rcases one_right h with ⟨t, σ1, h1, h⟩ | ⟨a, b⟩
      · exact .seq (ih h1) (ih h)
      · exact .seqX (ih b) a
    | loop c b =>
      rcases one_right h with ⟨t, σ1, h1, h⟩ | ⟨a, b⟩
      · split at h
        · rename_i q; subst q; cases h; exact .out (ih h1)
        · split at h
          · rename_i q q'
            rcases one_right h with ⟨u, σ2, h2, h⟩ | ⟨a, b⟩
            · exact .round (x := t / 16) (q' ▸ ih h1) (by omega) (ih h2) (ih h)
            · exact .loopY (x := t / 16) (q' ▸ ih h1) (by omega) (ih b) a
          · cases h
      · exact .loopX (ih b) a
    | ret e =>
      rcases one_right h with ⟨c, σ1, a, h⟩ | ⟨a, b⟩
      · cases h; exact .ret (ih a)
      · exact .retX (ih b) a
    | nil => simp only [eval] at h; cases h; exact .nil
    | arg a as =>
      rcases one_right h with ⟨c, σ1, h1, h⟩ | ⟨a, b⟩
      · split at h
        · rename_i h2; cases h; exact .arg (ih h1) (ih h2)
        · rename_i q; refine .argY (ih h1) (ih h) ?_
          cases r with
          | vals cs => exact (q cs σ' h).elim
          | _ => trivial
      · exact .argX (ih b) a
    | call g as =>
      simp only [eval] at h; split at h
      · rename_i cs σ1 h1; split at h
        · rename_i a body hF; split at h
          · rename_i q; subst q; split at h
            · rename_i h2; cases h; exact .call (ih h1) hF (ih h2) rfl
            · rename_i h2; cases h; exact .call (ih h1) hF (ih h2) rfl
            · rename_i h2; cases h; exact .callE (ih h1) hF (ih h2)
            · cases h
          · cases h
        · cases h
      · rename_i q; refine .callX (ih h) ?_
        cases r with
        | vals cs => exact (q cs σ' h).elim
        | _ => trivial

end Glon
#print axioms Glon.compiler_correct
#print axioms Glon.compiler_errors

#print axioms Glon.place
#print axioms Glon.eval_right
