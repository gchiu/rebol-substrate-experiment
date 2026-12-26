/-
Templates.lean - the code that glon-to-masm writes does what the evaluator's rule says: for each operation, for every argument; and
for variables, calls, loops and returns, whatever the code inside them is, if that code does what it should.

The machine here has a data stack, and named cells: SCRATCH_A to _F, the cells of a function's own (its variables, the counters of its
loops, and where it goes back to), RV_SITE, REG_RP; and memory by its
addresses, for blocks and the return stack.  The arithmetic is that of the pinned model of frozen S1 with results that wrap (`Aot.arith`,
../../s1-aot/lean).  prove.sh compares the text of the code below, printed by ShowTemplates.lean, with what the compiler and support.glon have.

Not proved here: that S1 running the cells is this machine (that masm puts these instructions there, that the named cells are different
cells and no part of the stack or of a block, that link.glon fills in the right addresses), that the compiler puts the pieces together as the theorems
ask (which variables it keeps across a call, what it knows to be an integer), g2m/enter, and that the evaluator follows the rules.
Those are tested, by fuzz.py.
-/
import Blocks
open S1 Aot
namespace Glon
set_option linter.unusedSimpArgs false
set_option linter.unusedVariables false

/-! ## The machine -/

inductive R where | A | B | C | D | v (i : Nat) | ret | site | rp | mem (a : Int)
  | loc (f i : Nat) | home (f : Nat)    -- in Compose.lean, where there are many functions: v and ret of the function f
  deriving DecidableEq, Repr

inductive I where
  | lit (n : Int)          -- LIT n
  | int (n : Int)          -- INT n: the integer n as a value, 16 n
  | none                   -- NONE
  | get (r : R)            -- LIT cell @
  | set (r : R)            -- LIT cell !
  | op (id : Int)          -- ADD SUB MUL DIV MOD EQ NE LT GT LE GE: HOST id
  | dup | drop
  | lower (k : Nat)        -- LIT REG_SP @ LIT k ADD LIT REG_SP ! : k values less
  | pick (k : Nat)         -- LIT REG_SP @ LIT k ADD @ : the value k below the top
  | zb (l : String)        -- ZBRANCH l
  | go (l : String)        -- BRANCH l
  | jsr (l : String)       -- LIT where-to-go-on BRANCH l
  | back                   -- LIT REG_IP !
  | room                   -- LIT REG_SP @ LIT {floor} @ GE ZBRANCH {deep}: here, there is room
  | fetch | store          -- @ and ! with an address that was worked out
  | arity (n : Int)        -- ARITY n: how many results, as a value
  | exit                   -- EXIT: back to where the top of the return stack says, and that is taken off
  deriving DecidableEq, Repr

abbrev M := R → Int
def M.put (m : M) (r : R) (x : Int) : M := fun q => if q = r then x else m q
structure S where
  st : List Int
  m : M

inductive Out where
  | done (s : S)                         -- past the end
  | goes (l : String) (s : S)
  | calls (l : String) (c : List I) (s : S)   -- a jsr, with the code after it
  | backs (n : Int) (s : S)
  | bad                                  -- too few values, or a division that has no meaning

def run : List I → S → Out
  | [], s => .done s
  | .lit n :: c, s => run c ⟨n :: s.st, s.m⟩
  | .int n :: c, s => run c ⟨16 * n :: s.st, s.m⟩
  | .none :: c, s => run c ⟨1 :: s.st, s.m⟩
  | .get r :: c, s => run c ⟨s.m r :: s.st, s.m⟩
  | .set r :: c, s => match s.st with | x :: st => run c ⟨st, s.m.put r x⟩ | [] => .bad
  | .op id :: c, s => match s.st with
    | b :: a :: st => if (id = 3 ∨ id = 4) ∧ (b = 0 ∨ (b = -1 ∧ a = c64.minC)) then .bad else run c ⟨arith c64 id a b :: st, s.m⟩
    | _ => .bad
  | .dup :: c, s => match s.st with | x :: st => run c ⟨x :: x :: st, s.m⟩ | [] => .bad
  | .drop :: c, s => match s.st with | _ :: st => run c ⟨st, s.m⟩ | [] => .bad
  | .lower k :: c, s => if k ≤ s.st.length then run c ⟨s.st.drop k, s.m⟩ else .bad
  | .pick k :: c, s => match s.st[k]? with | some x => run c ⟨x :: s.st, s.m⟩ | Option.none => .bad
  | .zb l :: c, s => match s.st with | x :: st => if x = 0 then .goes l ⟨st, s.m⟩ else run c ⟨st, s.m⟩ | [] => .bad
  | .go l :: _, s => .goes l s
  | .jsr l :: c, s => .calls l c s
  | .room :: c, s => run c s
  | .fetch :: c, s => match s.st with | a :: st => run c ⟨s.m (.mem a) :: st, s.m⟩ | [] => .bad
  | .store :: c, s => match s.st with | a :: x :: st => run c ⟨st, s.m.put (.mem a) x⟩ | _ => .bad
  | .arity n :: c, s => run c ⟨16 * n :: s.st, s.m⟩
  | .exit :: _, s => .backs (s.m (.mem (s.m .rp))) ⟨s.st, s.m.put .rp (s.m .rp + 1)⟩
  | .back :: _, s => match s.st with | x :: st => .backs x ⟨st, s.m⟩ | [] => .bad

/-! ### Code in its place

`P` has one instruction at each place, and `L` says where each label is.  (In masm an instruction takes several cells; places stand for
the addresses where instructions begin.) -/

variable (P : Nat → Option I) (L : String → Nat)

def At : Nat → List I → Prop
  | _, [] => True
  | pc, i :: c => P pc = some i ∧ At (pc + 1) c

theorem At.append {pc : Nat} {c c' : List I} : At P pc (c ++ c') ↔ At P pc c ∧ At P (pc + c.length) c' := by
  induction c generalizing pc with
  | nil => simp [At]
  | cons i c ih => simp only [List.cons_append, At, ih, List.length_cons, and_assoc]; rw [show pc + 1 + c.length = pc + (c.length + 1) by omega]

inductive Goes : Nat → S → Nat → S → Prop
  | refl (pc : Nat) (s : S) : Goes pc s pc s
  | code {pc : Nat} {c : List I} {s : S} {pc' pc'' : Nat} {s' s'' : S} : At P pc c →
      (match run c s with
        | .done t => pc' = pc + c.length ∧ s' = t
        | .goes l t => pc' = L l ∧ s' = t
        | .calls l c' t => pc' = L l ∧ s' = ⟨((pc + c.length - c'.length : Nat) : Int) :: t.st, t.m⟩
        | .backs n t => 0 ≤ n ∧ pc' = n.toNat ∧ s' = t
        | .bad => False) →
      Goes pc' s' pc'' s'' → Goes pc s pc'' s''

variable {P L}
theorem Goes.trans {a b c : Nat} {s t u : S} (h : Goes P L a s b t) (h' : Goes P L b t c u) : Goes P L a s c u := by
  induction h with
  | refl => exact h'
  | code x y _ ih => exact .code x y (ih h')
theorem Goes.done {pc : Nat} {c : List I} {s t : S} (h : At P pc c) (r : run c s = .done t) : Goes P L pc s (pc + c.length) t :=
  .code h (by rw [r]; exact ⟨rfl, rfl⟩) (.refl _ _)
theorem Goes.goes {pc : Nat} {c : List I} {s t : S} {l : String} (h : At P pc c) (r : run c s = .goes l t) : Goes P L pc s (L l) t :=
  .code h (by rw [r]; exact ⟨rfl, rfl⟩) (.refl _ _)
theorem Goes.backs {pc : Nat} {c : List I} {s t : S} {n : Nat} (h : At P pc c) (r : run c s = .backs n t) : Goes P L pc s n t :=
  .code h (by rw [r]; exact ⟨Int.natCast_nonneg _, rfl, rfl⟩) (.refl _ _)
theorem Goes.jsr {pc : Nat} {l : String} {s : S} (h : At P pc [.jsr l]) : Goes P L pc s (L l) ⟨((pc + 1 : Nat) : Int) :: s.st, s.m⟩ :=
  .code h (by simp [run]) (.refl _ _)

/-! ## The evaluator's rules for integers -/

/-- What a Glon integer can be: 60 bits. -/
abbrev Ok (x : Int) : Prop := -576460752303423488 ≤ x ∧ x ≤ 576460752303423487

/-- What an operation comes to: a value, or an error by its number (64 overflow, 96 division by zero, op the first argument is no integer, 32 + op the second). -/
inductive Rule where
  | value (v : Int)
  | error (n : Int)

def sum (r : Int) : Rule := if Ok r then .value (16 * r) else .error 64
def quotient (x y : Int) : Rule := if y = 0 then .error 96 else sum (x.tdiv y)
def truth (p : Prop) [Decidable p] : Int := if p then 1 else 0
/-- Equal: the same cell, or two words of any kind (tags 2 to 5) with the same symbol. -/
abbrev Word (v : Int) : Prop := 2 ≤ v.tmod 16 ∧ v.tmod 16 ≤ 5
abbrev Equal (a b : Int) : Prop := a = b ∨ (Word a ∧ Word b ∧ a.tdiv 16 = b.tdiv 16)

/-- No cell has changed but SCRATCH_A to _D. -/
def Same (m m' : M) : Prop := ∀ r, r ≠ .A → r ≠ .B → r ≠ .C → r ≠ .D → m' r = m r

/-- A shared routine, given its arguments with where to go on above them: it goes there with the value in their place; or to g2m/raise with
the error's number above all, and the first argument, which the SIN! is to have, in SCRATCH_A. -/
def Gives (o : Out) (goOn : Int) (st : List Int) (m : M) (first : Int) : Rule → Prop
  | .value v => ∃ m', o = .backs goOn ⟨v :: st, m'⟩ ∧ Same m m'
  | .error n => ∃ st' m', o = .goes "raise" ⟨n :: st', m'⟩ ∧ m' .A = first

/-- The same for code between other code. -/
def Does (o : Out) (st : List Int) (m : M) (first : Int) : Rule → Prop
  | .value v => o = .done ⟨v :: st, m⟩
  | .error 64 => ∃ st', o = .goes "over" ⟨first :: st', m⟩
  | .error _ => False

/-- Goes on at the labels that `prog` has. -/
def runs (prog : String → Option (List I)) : Nat → List I → S → Out
  | 0, _, _ => .bad
  | n + 1, c, s => match run c s with
    | .goes l s' => match prog l with | some c' => runs prog n c' s' | Option.none => .goes l s'
    | o => o

/-! ## The code -/

open I R
/- between other code -/
def addK (k : Int) : List I :=
  if k ≥ 0 then [dup, int (576460752303423487 - k), op 10, zb "over", int k, op 0] else [dup, int (-576460752303423488 - k), op 11, zb "over", int k, op 0]
def divK (k : Int) : List I := [int k, op 3, lit 16, op 2]
def compare (id : Int) : List I := [op id, lit 16, op 2]
def compareK (id k : Int) : List I := [int k, op id, lit 16, op 2]
def isTrue : List I := [lit 2, op 3]
def over : List I := [set A, lit 64, go "raise"]
/- support.glon -/
def both : List I := [set B, set A, get A, lit 16, op 3, get B, op 0, dup, lit 576460752303423487, op 10, zb "ad-over",
  dup, lit (-576460752303423488), op 11, zb "ad-over", lit 16, op 2, get C, back]
def add : List I := [set C, lit 16, op 3] ++ both
def subtract : List I := [set C, lit (-16), op 3, go "ad-both"]
def multiply : List I := [set C, set B, set A, get B, zb "mu-zero", get A, get B, lit 16, op 3, op 2,
  dup, get B, op 3, get A, lit 16, op 3, op 6, zb "mu-over", get C, back]
def divide : List I := [set C, dup, zb "di-zero", op 3, dup, lit 576460752303423487, op 10, zb "di-over", lit 16, op 2, get C, back]
def integers : List I := [set C, set D, set B, set A, get A, lit 16, op 4, lit 0, op 6, zb "in-first", get B, lit 16, op 4, lit 0, op 6, zb "in-second",
  get A, get B, get C, back]
def integer : List I := [set C, set D, set A, get A, lit 16, op 4, lit 0, op 6, zb "in-not", get A, get C, back]
def equal : List I := [set C, set B, set A, get A, get B, op 6, zb "eq-words", lit 1, get C, back]
def eqWords : List I :=
  [get A, lit 16, op 4, dup, lit 2, op 11, zb "eq-no", lit 5, op 10, zb "eq-not",
   get B, lit 16, op 4, dup, lit 2, op 11, zb "eq-no", lit 5, op 10, zb "eq-not",
   get A, lit 16, op 3, get B, lit 16, op 3, op 6, get C, back]
def eqNot : List I := [lit 0, get C, back]
def blockAt : List I := [set C, set B, set A, get A, lit 16, op 4, lit 6, op 6, zb "ba-block", get B, lit 16, op 4, lit 0, op 6, zb "ba-index",
  get B, lit 0, op 11, zb "ba-range", get B, lit 16, op 3, get A, lit 6, op 1, fetch, op 8, zb "ba-range",
  get A, lit 4, op 1, get B, lit 16, op 3, op 0, fetch, get C, back]
def blockLen : List I := [set C, set A, get A, lit 16, op 4, lit 6, op 6, zb "bl-block", get A, lit 6, op 1, fetch, lit 16, op 2, get C, back]
def hold : List I := [set C, set A, get A, lit 16, op 4, dup, lit 6, op 8, zb "ho-more", drop, get A, get C, back]
def hoYes : List I := [get A, get C, back]
def hoMore : List I := [dup, lit 6, op 6, zb "ho-other", drop, get A, lit 5, op 1, fetch, lit 0, op 8, zb "ho-yes", go "ho-no"]
def hoOther : List I := [lit 12, op 1, dup, lit 2, op 1, op 2, zb "ho-yes", go "leave"]
def runWord : List I := [get rp, lit 1, op 1, set rp, get rp, store, back]
/-- What follows each label in support.glon's words. -/
def words : List (String × List I) := [("ad-both", both), ("ad-over", [lit 64, go "raise"]), ("mu-end", [get C, back]), ("mu-zero", [lit 0, go "mu-end"]),
  ("mu-over", [lit 64, go "raise"]), ("di-zero", [drop, set A, lit 96, go "raise"]), ("di-over", [int (-576460752303423488), set A, lit 64, go "raise"]),
  ("in-first", [get D, go "raise"]), ("in-second", [get D, lit 32, op 0, go "raise"]), ("in-not", [get D, go "raise"]),
  ("eq-words", eqWords), ("eq-no", drop :: eqNot), ("eq-not", eqNot),
  ("ba-block", [lit 11, go "raise"]), ("ba-index", [lit 43, go "raise"]), ("ba-range", [lit 171, go "raise"]), ("bl-block", [lit 12, go "raise"]),
  ("ho-yes", hoYes), ("ho-more", hoMore), ("ho-other", hoOther), ("ho-no", [go "leave"])]
def prog (l : String) : Option (List I) := words.lookup l

/-! ## Cells -/

theorem wrap_eq {v : Int} (_ : -9223372036854775808 ≤ v ∧ v < 9223372036854775808) : wrap c64 v = v := by
  unfold wrap; rw [show ((2 : Nat) ^ c64.w) = 18446744073709551616 by decide]
  simp only [Int.bmod]; split <;> omega
/-- What wrapping takes away. -/
theorem wrap_lost (v : Int) : ∃ k : Int, wrap c64 v = v + 18446744073709551616 * k ∧ -9223372036854775808 ≤ wrap c64 v ∧ wrap c64 v < 9223372036854775808 := by
  unfold wrap; rw [show ((2 : Nat) ^ c64.w) = 18446744073709551616 by decide]
  simp only [Int.bmod]; split
  · exact ⟨-(v / 18446744073709551616), by omega, by omega, by omega⟩
  · exact ⟨-(v / 18446744073709551616) - 1, by omega, by omega, by omega⟩

theorem tdiv_eq (a b : Int) (h : 0 < b) : a.tdiv b = if 0 ≤ a then a / b else -((-a) / b) := by
  split
  · exact Int.tdiv_eq_ediv_of_nonneg (by assumption)
  · have := Int.neg_tdiv (-a) b
    rw [Int.neg_neg] at this; rw [this, Int.tdiv_eq_ediv_of_nonneg (by omega)]
theorem minC_eq : c64.minC = -9223372036854775808 := by decide
theorem half_eq (x : Int) : (16 * x).tdiv 16 = x := Int.mul_tdiv_cancel_left x (by decide)
theorem neg_half_eq (x : Int) : (16 * x).tdiv (-16) = -x := by rw [Int.tdiv_neg, half_eq]
theorem flag_eq (p : Bool) : flag p = if p then 1 else 0 := rfl
theorem put_eq (m : M) (r q : R) (x : Int) : m.put r x q = if q = r then x else m q := rfl
theorem w0 : wrap c64 0 = 0 := by decide
theorem w1 : wrap c64 1 = 1 := by decide
theorem w16 : wrap c64 16 = 16 := by decide

theorem same_put {m m' : M} (h : Same m m') {r : R} (x : Int) (hr : r = .A ∨ r = .B ∨ r = .C ∨ r = .D) : Same m (m'.put r x) := by
  intro q a b c d; rw [put_eq, if_neg]
  · exact h q a b c d
  · rintro rfl; rcases hr with h | h | h | h <;> contradiction
theorem same_refl (m : M) : Same m m := fun _ _ _ _ _ => rfl
macro "same" : tactic => `(tactic| (repeat' (first | exact same_refl _ | refine same_put ?_ _ (by simp))))

/-! ## Integers

x and y are any integers, 16 x and 16 y their values; `g` is where to go on. -/

variable (m : M) (st : List Int) (x y g : Int) (hx : Ok x) (hy : Ok y)

/-- The sum of a first argument 16 x and an integer z that is no value yet. -/
theorem both_correct (m : M) (z : Int) (hx : Ok x) (hz : -576460752303423488 ≤ z ∧ z ≤ 576460752303423488) (n : Nat) :
    ∃ m', (Ok (x + z) → runs prog (n + 2) both ⟨z :: 16 * x :: st, m⟩ = .backs (m .C) ⟨16 * (x + z) :: st, m'⟩ ∧ Same m m') ∧
      (¬ Ok (x + z) → ∃ st', runs prog (n + 2) both ⟨z :: 16 * x :: st, m⟩ = .goes "raise" ⟨64 :: st', m'⟩ ∧ m' .A = 16 * x) := by
  have h : wrap c64 (x + z) = x + z := wrap_eq (by omega)
  refine ⟨(m.put .B z).put .A (16 * x), fun o => ?_, fun o => ?_⟩
  · have h' : wrap c64 ((x + z) * 16) = 16 * (x + z) := by rw [wrap_eq (by omega)]; omega
    have h1 : ¬ 576460752303423487 < x + z := by omega
    have h2 : ¬ x + z < -576460752303423488 := by omega
    refine ⟨?_, by same⟩
    simp [runs, both, run, put_eq, arith, flag_eq, half_eq, h, h', h1, h2, minC_eq]
  · by_cases h1 : 576460752303423487 < x + z
    · simp [runs, both, run, put_eq, arith, flag_eq, half_eq, h, h1, minC_eq, prog, words, List.lookup]
    · have h2 : x + z < -576460752303423488 := by omega
      simp [runs, both, run, put_eq, arith, flag_eq, half_eq, h, h1, h2, minC_eq, prog, words, List.lookup]

include hx hy in
theorem add_correct : Gives (runs prog 2 add ⟨g :: 16 * y :: 16 * x :: st, m⟩) g st m (16 * x) (sum (x + y)) := by
  have r : run add ⟨g :: 16 * y :: 16 * x :: st, m⟩ = run both ⟨y :: 16 * x :: st, m.put .C g⟩ := by simp [add, run, arith, half_eq]
  have r' : runs prog 2 add ⟨g :: 16 * y :: 16 * x :: st, m⟩ = runs prog 2 both ⟨y :: 16 * x :: st, m.put .C g⟩ := by simp only [runs, r]
  obtain ⟨m', h, h'⟩ := both_correct st x (m.put .C g) y hx (by omega) 0
  rw [r']; unfold sum; split
  · obtain ⟨h, k⟩ := h (by assumption); exact ⟨m', h, fun q a b c d => by rw [k q a b c d, put_eq, if_neg c]⟩
  · obtain ⟨st', h, k⟩ := h' (by assumption); exact ⟨st', m', h, k⟩

include hx hy in
theorem subtract_correct : Gives (runs prog 3 subtract ⟨g :: 16 * y :: 16 * x :: st, m⟩) g st m (16 * x) (sum (x - y)) := by
  have r : run subtract ⟨g :: 16 * y :: 16 * x :: st, m⟩ = .goes "ad-both" ⟨-y :: 16 * x :: st, m.put .C g⟩ := by simp [subtract, run, arith, neg_half_eq]
  have r' : runs prog 3 subtract ⟨g :: 16 * y :: 16 * x :: st, m⟩ = runs prog 2 both ⟨-y :: 16 * x :: st, m.put .C g⟩ := by
    rw [runs, r]; rfl
  obtain ⟨m', h, h'⟩ := both_correct st x (m.put .C g) (-y) hx (by omega) 0
  rw [r', Int.sub_eq_add_neg]; unfold sum; split
  · obtain ⟨h, k⟩ := h (by assumption); exact ⟨m', h, fun q a b c d => by rw [k q a b c d, put_eq, if_neg c]⟩
  · obtain ⟨st', h, k⟩ := h' (by assumption); exact ⟨st', m', h, k⟩

include hx in
/-- + k and - (-k) for a number k written in the source. -/
theorem addK_correct (k : Int) (hk : Ok k) : Does (run (addK k) ⟨16 * x :: st, m⟩) st m (16 * x) (sum (x + k)) := by
  have h : Ok (x + k) → wrap c64 (16 * x + 16 * k) = 16 * (x + k) := fun o => by rw [wrap_eq (by omega)]; omega
  by_cases o : Ok (x + k) <;> by_cases p : k ≥ 0
  · have : ¬ 576460752303423487 - k < x := by omega
    simp only [addK, sum, if_pos o, if_pos p]; simp [run, arith, flag_eq, h o, this, Does]
  · have : ¬ x < -576460752303423488 - k := by omega
    simp only [addK, sum, if_pos o, if_neg p]; simp [run, arith, flag_eq, h o, this, Does]
  · have : 576460752303423487 - k < x := by omega
    simp only [addK, sum, if_neg o, if_pos p]; simp [run, arith, flag_eq, this, Does]
  · have : x < -576460752303423488 - k := by omega
    simp only [addK, sum, if_neg o, if_neg p]; simp [run, arith, flag_eq, this, Does]

theorem over_correct (v : Int) : run over ⟨v :: st, m⟩ = .goes "raise" ⟨64 :: st, m.put .A v⟩ := rfl

/-! ### Multiplication -/

/-- The product p of the cells 16 x and y wraps at 64 bits.  It is right if and only if 16 y goes into it x times: the rest of a division is
smaller than 16 y, and what is lost is a multiple of 2^64. -/
theorem fits_iff (hy : Ok y) (h0 : y ≠ 0) : (wrap c64 (16 * x * y)).tdiv (16 * y) = x ↔ Ok (x * y) := by
  have e : 16 * x * y = 16 * (x * y) := Int.mul_assoc _ _ _
  have e' : 16 * y * x = 16 * (x * y) := by rw [Int.mul_assoc, Int.mul_comm y x]
  constructor
  · intro h
    obtain ⟨k, hk, lo, hi⟩ := wrap_lost (16 * x * y)
    have d := Int.mul_tdiv_add_tmod (wrap c64 (16 * x * y)) (16 * y)
    rw [h, e'] at d
    have b1 := Int.tmod_lt_of_pos
    have b : ((wrap c64 (16 * x * y)).tmod (16 * y)).natAbs < (16 * y).natAbs := by
      rw [Int.natAbs_tmod]; exact Nat.mod_lt _ (by omega)
    omega
  · intro o
    rw [e, wrap_eq (by omega), ← e']; exact Int.mul_tdiv_cancel_left x (by omega)

include hy in
theorem multiply_correct : Gives (runs prog 3 multiply ⟨g :: 16 * y :: 16 * x :: st, m⟩) g st m (16 * x) (sum (x * y)) := by
  by_cases h0 : y = 0
  · subst h0
    have z : sum (x * 0) = .value 0 := by simp [sum]
    rw [z]; refine ⟨((m.put .C g).put .B 0).put .A (16 * x), ?_, by same⟩
    simp [runs, multiply, run, put_eq, prog, words, List.lookup]
  · have n : ¬ 16 * y = 0 := by omega
    have n' : ¬ 16 * y = -1 := by omega
    have f := fits_iff x y hy h0
    have w : Ok (x * y) → wrap c64 (16 * x * y) = 16 * (x * y) := fun o => by rw [Int.mul_assoc, wrap_eq (by omega)]
    unfold sum; split
    · rename_i o
      refine ⟨((m.put .C g).put .B (16 * y)).put .A (16 * x), ?_, by same⟩
      have f' := f.mpr o; rw [w o] at f'
      simp [runs, multiply, run, put_eq, arith, flag_eq, half_eq, n, n', f', w o]
    · rename_i o
      have f' : ¬ _ := fun h => o (f.mp h)
      refine ⟨wrap c64 (16 * x * y) :: st, ((m.put .C g).put .B (16 * y)).put .A (16 * x), ?_, by simp [put_eq]⟩
      simp [runs, multiply, run, put_eq, arith, flag_eq, half_eq, n, n', f', prog, words, List.lookup]

/-! ### Division -/

theorem quotient_ok (h : ¬ (x = -576460752303423488 ∧ y = -1)) (hx : Ok x) : Ok (x.tdiv y) := by
  have : (x.tdiv y).natAbs ≤ x.natAbs := by rw [Int.natAbs_tdiv]; exact Nat.div_le_self _ _
  by_cases h1 : y = -1
  · subst h1; have : x.tdiv (-1) = -x := by rw [Int.tdiv_neg, Int.tdiv_one]
    omega
  · by_cases h2 : x = -576460752303423488
    · subst h2
      by_cases h3 : y = 0
      · subst h3; exact ⟨by decide, by decide⟩
      · have h5 := Int.natAbs_tdiv (-576460752303423488) y
        rw [show Int.natAbs (-576460752303423488) = 576460752303423488 by decide] at h5
        rw [show Nat.div 576460752303423488 y.natAbs = 576460752303423488 / y.natAbs from rfl] at h5
        by_cases h6 : y.natAbs = 1
        · have : y = 1 := by omega
          subst this; decide
        · have : 576460752303423488 / y.natAbs ≤ 576460752303423488 / 2 := Nat.div_le_div_left (by omega) (by decide)
          omega
    · omega
theorem tagged_tdiv : (16 * x).tdiv (16 * y) = x.tdiv y := Int.mul_tdiv_mul_of_pos _ _ (by decide)

include hx in
theorem divide_correct : Gives (runs prog 2 divide ⟨g :: 16 * y :: 16 * x :: st, m⟩) g st m (16 * x) (quotient x y) := by
  unfold quotient
  by_cases h0 : y = 0
  · subst h0; rw [if_pos rfl]
    exact ⟨st, (m.put .C g).put .A (16 * x), by simp [runs, divide, run, prog, words, List.lookup], by simp [put_eq]⟩
  · rw [if_neg h0]
    have n : ¬ 16 * y = 0 := by omega
    have n' : ¬ 16 * y = -1 := by omega
    by_cases h : x = -576460752303423488 ∧ y = -1
    · obtain ⟨rfl, rfl⟩ := h
      refine ⟨576460752303423488 :: st, (m.put .C g).put .A (16 * (-576460752303423488)), ?_, by simp [put_eq]⟩
      simp [runs, divide, run, prog, words, List.lookup, arith, flag_eq]
    · have o := quotient_ok x y h hx
      have w : wrap c64 (x.tdiv y * 16) = 16 * x.tdiv y := by rw [wrap_eq (by omega)]; omega
      have h1 : ¬ 576460752303423487 < x.tdiv y := by omega
      simp only [sum, if_pos o]
      refine ⟨m.put .C g, ?_, by same⟩
      simp [runs, divide, run, arith, flag_eq, tagged_tdiv, n, n', h0, h1, w, put_eq]

include hx in
/-- / k for a number k written in the source, but 0 and -1, which go to g2m/divide. -/
theorem divK_correct (k : Int) (h0 : k ≠ 0) (h1 : k ≠ -1) : Does (run (divK k) ⟨16 * x :: st, m⟩) st m (16 * x) (quotient x k) := by
  have o := quotient_ok x k (by omega) hx
  have w : wrap c64 (x.tdiv k * 16) = 16 * x.tdiv k := by rw [wrap_eq (by omega)]; omega
  have n : ¬ 16 * k = 0 := by omega
  have n' : ¬ 16 * k = -1 := by omega
  simp only [quotient, if_neg h0, sum, if_pos o]
  simp [divK, run, arith, tagged_tdiv, h0, n, n', w, Does]

/-! ### Comparison, types, truth -/

/-- What < > <= >= are, by HOST id. -/
def Holds (id x y : Int) : Prop := (id = 8 ∧ x < y) ∨ (id = 9 ∧ x > y) ∨ (id = 10 ∧ x ≤ y) ∨ (id = 11 ∧ x ≥ y)
instance (id x y : Int) : Decidable (Holds id x y) := by unfold Holds; infer_instance

/-- Values are compared as they are, with their tags. -/
theorem compare_correct (id : Int) (h : id = 8 ∨ id = 9 ∨ id = 10 ∨ id = 11) :
    run (compare id) ⟨16 * y :: 16 * x :: st, m⟩ = .done ⟨16 * truth (Holds id x y) :: st, m⟩ := by
  rcases h with rfl | rfl | rfl | rfl <;> simp [compare, run, arith, flag_eq, Holds, truth] <;> split <;>
    simp_all [w0, w1, w16] <;> (first | done | (exfalso; omega))
theorem compareK_correct (id k : Int) (h : id = 8 ∨ id = 9 ∨ id = 10 ∨ id = 11) :
    run (compareK id k) ⟨16 * x :: st, m⟩ = .done ⟨16 * truth (Holds id x k) :: st, m⟩ := compare_correct m st x k id h

/-- One of the two cells is an integer: then only the same cell is equal. -/
theorem equalInt_correct (a b : Int) (h : a.tmod 16 = 0 ∨ b.tmod 16 = 0) :
    run (compare 6) ⟨b :: a :: st, m⟩ = .done ⟨16 * truth (Equal a b) :: st, m⟩ := by
  have q : Equal a b ↔ a = b := by unfold Equal Word; omega
  have t : truth (Equal a b) = if a = b then 1 else 0 := by unfold truth; simp only [q]
  rw [t]; by_cases e : a = b <;> simp [compare, run, arith, flag_eq, e, w0, w16]

/-- 0 and none are false; NONE is the cell 1, and no value has the cell -1: that is no result, which is made none before. -/
theorem isTrue_correct (v : Int) (h : v ≠ -1) : ∃ t, run isTrue ⟨v :: st, m⟩ = .done ⟨t :: st, m⟩ ∧ (t = 0 ↔ v = 0 ∨ v = 1) := by
  refine ⟨v.tdiv 2, by simp [isTrue, run, arith], ?_⟩
  rw [tdiv_eq _ _ (by decide)]; split <;> omega

theorem tag_iff (v : Int) : v.tmod 16 = 0 ↔ ∃ x, v = 16 * x := by rw [← Int.dvd_iff_tmod_eq_zero]; exact Iff.rfl

/-- Two arguments of the operation n that may be no integers. -/
theorem integers_correct (a b n : Int) (hn : 0 ≤ n ∧ n < 32) :
    ((∃ x, a = 16 * x) → (∃ y, b = 16 * y) → ∃ m', runs prog 2 integers ⟨g :: n :: b :: a :: st, m⟩ = .backs g ⟨b :: a :: st, m'⟩ ∧ Same m m') ∧
    ((¬ ∃ x, a = 16 * x) → ∃ st' m', runs prog 2 integers ⟨g :: n :: b :: a :: st, m⟩ = .goes "raise" ⟨n :: st', m'⟩ ∧ m' .A = a) ∧
    ((∃ x, a = 16 * x) → (¬ ∃ y, b = 16 * y) → ∃ st' m', runs prog 2 integers ⟨g :: n :: b :: a :: st, m⟩ = .goes "raise" ⟨(32 + n) :: st', m'⟩ ∧ m' .B = b) := by
  have w : wrap c64 (n + 32) = 32 + n := by rw [wrap_eq (by omega)]; omega
  simp only [← tag_iff]
  refine ⟨fun h h' => ⟨(((m.put .C g).put .D n).put .B b).put .A a, ?_, by same⟩, fun h => ⟨st, (((m.put .C g).put .D n).put .B b).put .A a, ?_, by simp [put_eq]⟩,
    fun h h' => ⟨st, (((m.put .C g).put .D n).put .B b).put .A a, ?_, by simp [put_eq]⟩⟩ <;>
  simp [runs, integers, run, arith, flag_eq, put_eq, prog, words, List.lookup, *]
theorem integer_correct (a n : Int) :
    ((∃ x, a = 16 * x) → ∃ m', runs prog 2 integer ⟨g :: n :: a :: st, m⟩ = .backs g ⟨a :: st, m'⟩ ∧ Same m m') ∧
    ((¬ ∃ x, a = 16 * x) → ∃ st' m', runs prog 2 integer ⟨g :: n :: a :: st, m⟩ = .goes "raise" ⟨n :: st', m'⟩ ∧ m' .A = a) := by
  simp only [← tag_iff]
  refine ⟨fun h => ⟨((m.put .C g).put .D n).put .A a, ?_, by same⟩, fun h => ⟨st, ((m.put .C g).put .D n).put .A a, ?_, by simp [put_eq]⟩⟩ <;>
  simp [runs, integer, run, arith, flag_eq, put_eq, prog, words, List.lookup, *]

/-- Any two cells. -/
theorem equal_correct (a b : Int) : Gives (runs prog 3 equal ⟨g :: b :: a :: st, m⟩) g st m a (.value (truth (Equal a b))) := by
  refine ⟨((m.put .C g).put .B b).put .A a, ?_, by same⟩
  by_cases e : a = b
  · simp [equal, runs, run, arith, flag_eq, put_eq, truth, Equal, e]
  · by_cases a1 : 2 ≤ a.tmod 16 <;> by_cases a2 : a.tmod 16 ≤ 5 <;> by_cases b1 : 2 ≤ b.tmod 16 <;> by_cases b2 : b.tmod 16 ≤ 5 <;>
      by_cases c : a.tdiv 16 = b.tdiv 16 <;>
      simp [equal, eqWords, eqNot, prog, words, List.lookup, runs, run, put_eq, arith, flag_eq, truth, Equal, Word, e, a1, a2, b1, b2, c] <;>
      (first | done | (simp_all; done) | (exfalso; omega))
end Glon
