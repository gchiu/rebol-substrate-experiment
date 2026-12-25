/-
Templates.lean - the code that glon-to-masm writes for each operation does what the evaluator's rule says, for every argument.

An operation is a few instructions over the data stack and the cells SCRATCH_A, _B, _D and _E.  `run` says what they do; the
arithmetic is that of the pinned model of frozen S1 with results that wrap (`Aot.arith`, ../../s1-aot/lean).  prove.sh compares
the text of each list below, printed by CheckTemplates.lean, with what the compiler and support.glon have.

Not proved here: that S1 running the cells is `run` (that masm puts these instructions there, that SP, RP and the scratch cells
are not each other), calls, variables, loops, `return`, linking, and that the evaluator follows the rules (`Rule` below).
Those are tested, by fuzz.py.
-/
import Blocks
open S1 Aot
namespace Glon
set_option linter.unusedSimpArgs false
set_option linter.unusedVariables false

/-! ## Instructions -/

inductive R where | A | B | D | E deriving DecidableEq, Repr

inductive I where
  | lit (n : Int)          -- LIT n
  | int (n : Int)          -- INT n: the integer n as a value, 16 n
  | none                   -- NONE
  | get (r : R)            -- LIT SCRATCH_r @
  | set (r : R)            -- LIT SCRATCH_r !
  | op (id : Int)          -- ADD SUB MUL DIV MOD EQ NE LT GT LE GE: HOST id
  | dup | drop
  | zb (l : String)        -- ZBRANCH l
  | go (l : String)        -- BRANCH l; also CALL l where the code after the call is the end
  | exit                   -- EXIT
  deriving DecidableEq, Repr

structure S where
  st : List Int
  a : Int
  b : Int
  d : Int
  e : Int

def S.get (s : S) : R → Int | .A => s.a | .B => s.b | .D => s.d | .E => s.e
def S.set (s : S) (r : R) (v : Int) : S :=
  match r with | .A => { s with a := v } | .B => { s with b := v } | .D => { s with d := v } | .E => { s with e := v }

inductive Out where
  | done (s : S)                 -- past the end, or EXIT
  | goes (l : String) (s : S)
  | bad                          -- too few values, or a division that has no meaning

def run : List I → S → Out
  | [], s => .done s
  | .lit n :: c, s => run c { s with st := n :: s.st }
  | .int n :: c, s => run c { s with st := 16 * n :: s.st }
  | .none :: c, s => run c { s with st := 1 :: s.st }
  | .get r :: c, s => run c { s with st := s.get r :: s.st }
  | .set r :: c, s => match s.st with | v :: st => run c ({ s with st := st }.set r v) | [] => .bad
  | .op id :: c, s => match s.st with
    | b :: a :: st => if (id = 3 ∨ id = 4) ∧ (b = 0 ∨ (b = -1 ∧ a = c64.minC)) then .bad else run c { s with st := arith c64 id a b :: st }
    | _ => .bad
  | .dup :: c, s => match s.st with | v :: st => run c { s with st := v :: v :: st } | [] => .bad
  | .drop :: c, s => match s.st with | _ :: st => run c { s with st := st } | [] => .bad
  | .zb l :: c, s => match s.st with | v :: st => if v = 0 then .goes l { s with st := st } else run c { s with st := st } | [] => .bad
  | .go l :: _, s => .goes l s
  | .exit :: _, s => .done s

/-- Goes on at the labels that `prog` has. -/
def runs (prog : String → Option (List I)) : Nat → List I → S → Out
  | 0, _, _ => .bad
  | n + 1, c, s => match run c s with
    | .goes l s' => match prog l with | some c' => runs prog n c' s' | none => .goes l s'
    | o => o

/-! ## The evaluator's rules -/

/-- What a Glon integer can be: 60 bits. -/
abbrev Ok (x : Int) : Prop := -576460752303423488 ≤ x ∧ x ≤ 576460752303423487

inductive Rule where
  | value (v : Int)
  | error (l : String)

/-- The code left `v` on the stack and all else there alone, or went to that error. -/
def Does (o : Out) (st : List Int) : Rule → Prop
  | .value v => ∃ s, o = .done s ∧ s.st = v :: st
  | .error l => ∃ s, o = .goes l s

def sum (r : Int) : Rule := if Ok r then .value (16 * r) else .error "over"
def quotient (x y : Int) : Rule := if y = 0 then .error "zero" else sum (x.tdiv y)
def truth (p : Prop) [Decidable p] : Int := if p then 1 else 0
/-- Equal: the same cell, or two words of any kind (tags 2 to 5) with the same symbol. -/
abbrev Word (v : Int) : Prop := 2 ≤ v.tmod 16 ∧ v.tmod 16 ≤ 5
abbrev Equal (a b : Int) : Prop := a = b ∨ (Word a ∧ Word b ∧ a.tdiv 16 = b.tdiv 16)

/-! ## The code -/

open I R
def half (r : R) : List I := [get r, lit 16, op 3]
def fits : List I := [dup, lit 576460752303423487, op 10, zb "over", dup, lit (-576460752303423488), op 11, zb "over", lit 16, op 2]
def add : List I := half A ++ half B ++ [op 0] ++ fits
def sub : List I := half A ++ half B ++ [op 1] ++ fits
/-- + k and - (-k), for a number k written in the source, below 2^40 -/
def addK (k : Int) : List I :=
  (if k ≥ 0 then [get A, int (576460752303423487 - k), op 10, zb "over"] else [get A, int (-576460752303423488 - k), op 11, zb "over"]) ++ [get A, int k, op 0]
/-- the same for any other number written in the source; id 0 or 1 -/
def addBig (id k : Int) : List I := half A ++ [lit k, op id] ++ fits
def small (r : R) : List I := [get r, int 536870912, op 3, lit 0, op 6, zb "slow"]
def product : List I := [get A, get B, lit 16, op 3, op 2]
def mul : List I := small A ++ small B ++ product
def mulK (k : Int) : List I := [int k, set B] ++ small A ++ product
def mulBig (k : Int) : List I := [int k, set B] ++ mul
def quot : List I := [get A, lit 16, op 3, get B, lit 16, op 3, op 3, lit 16, op 2]
def div : List I := [get B, lit 16, op 3, lit 1, op 0, lit 2, op 3, zb "slow"] ++ quot
def divK (k : Int) : List I := [get A, lit 16, op 3, lit k, op 3, lit 16, op 2]
def compare (id : Int) : List I := [get A, get B, op id, lit 16, op 2]
def compareK (id k : Int) : List I := [get A, int k, op id, lit 16, op 2]
/-- = where one of the two is known to be an integer -/
def equalInt : List I := compare 6
def isInt (r : R) : List I := [get r, lit 16, op 4, lit 0, op 6, zb "type"]
def isTrue : List I := [set A, get A, lit 0, op 7, get A, I.none, op 7, op 2]
/- support.glon -/
def abs16 (r : R) : List I := [lit 1, get r, lit 0, op 8, lit 2, op 2, op 1, get r, lit 16, op 3, op 2]
def multiply : List I :=
  [get B, zb "mu-zero", get A, lit 0, op 8, get B, lit 0, op 8, op 7, set D] ++ abs16 B ++ [set E] ++ abs16 A ++
  [lit 576460752303423487, get D, op 0, get E, op 3, op 10, zb "mu-over"] ++ product ++ [exit]
def defined : List I := [get B, zb "zero", get A, int (-576460752303423488), op 6, get B, lit (-16), op 6, op 2, lit 0, op 6, zb "over"]
def divide : List I := defined ++ (quot ++ [exit])
def equal : List I := [get A, get B, op 6, zb "eq-words", lit 1, exit]
def eqWords : List I :=
  [get A, lit 16, op 4, dup, lit 2, op 11, zb "eq-no", lit 5, op 10, zb "eq-not",
   get B, lit 16, op 4, dup, lit 2, op 11, zb "eq-no", lit 5, op 10, zb "eq-not",
   get A, lit 16, op 3, get B, lit 16, op 3, op 6, exit]
def eqNo : List I := [drop, lit 0, exit]
def eqNot : List I := [lit 0, exit]
def slowMul : String → Option (List I) | "slow" => some multiply | "mu-zero" => some [lit 0, exit] | "mu-over" => some [go "over"] | _ => Option.none
def slowDiv : String → Option (List I) | "slow" => some divide | _ => Option.none
def equals : String → Option (List I) | "eq-words" => some eqWords | "eq-no" => some eqNo | "eq-not" => some eqNot | _ => Option.none

/-! ## Cells -/

theorem wrap_eq {v : Int} (_ : -9223372036854775808 ≤ v ∧ v < 9223372036854775808) : wrap c64 v = v := by
  unfold wrap; rw [show ((2 : Nat) ^ c64.w) = 18446744073709551616 by decide]
  simp only [Int.bmod]; split <;> omega

/-- C's division, for omega. -/
theorem tdiv_eq (a b : Int) (h : 0 < b) : a.tdiv b = if 0 ≤ a then a / b else -((-a) / b) := by
  split
  · exact Int.tdiv_eq_ediv_of_nonneg (by assumption)
  · have := Int.neg_tdiv (-a) b
    rw [Int.neg_neg] at this; rw [this, Int.tdiv_eq_ediv_of_nonneg (by omega)]
theorem tmod_eq (a b : Int) : a.tmod b = a - b * a.tdiv b := by have := Int.mul_tdiv_add_tmod a b; omega

theorem minC_eq : c64.minC = -9223372036854775808 := by decide
theorem half_eq (x : Int) : (16 * x).tdiv 16 = x := Int.mul_tdiv_cancel_left x (by decide)
theorem small_iff (x : Int) : (16 * x).tdiv 8589934592 = 0 ↔ -536870912 < x ∧ x < 536870912 := by
  rw [tdiv_eq _ _ (by decide)]; split <;> omega
theorem flag_eq (p : Bool) : flag p = if p then 1 else 0 := rfl

/-! ## The theorems

`s` is any state with the two arguments in SCRATCH_A and _B: the integers x and y as values, 16 x and 16 y. -/

variable (s : S) (x y : Int) (hx : Ok x) (hy : Ok y) (ha : s.a = 16 * x) (hb : s.b = 16 * y)

macro "steps" : tactic => `(tactic| simp [run, S.get, S.set, arith, flag_eq, minC_eq, half_eq, *])
macro "cases'" : tactic => `(tactic| (repeat' split) <;> first
  | exact ⟨_, rfl, rfl⟩ | exact ⟨_, rfl⟩ | (exfalso; omega) | (refine ⟨_, rfl, ?_⟩; simp; done) | (refine ⟨_, rfl, ?_⟩; simp; omega))

include hx hy ha hb in
theorem add_correct : Does (run add s) s.st (sum (x + y)) := by
  have h : wrap c64 (x + y) = x + y := wrap_eq (by omega)
  by_cases o : Ok (x + y)
  · have h' : wrap c64 ((x + y) * 16) = 16 * (x + y) := by rw [wrap_eq (by omega)]; omega
    have h1 : ¬ 576460752303423487 < x + y := by omega
    have h2 : ¬ x + y < -576460752303423488 := by omega
    simp only [sum, if_pos o]; simp [add, half, fits]; steps; exact ⟨_, rfl, rfl⟩
  · simp only [sum, if_neg o]; simp [add, half, fits]; steps
    cases'

include hx hy ha hb in
theorem sub_correct : Does (run sub s) s.st (sum (x - y)) := by
  have h : wrap c64 (x - y) = x - y := wrap_eq (by omega)
  by_cases o : Ok (x - y)
  · have h' : wrap c64 ((x - y) * 16) = 16 * (x - y) := by rw [wrap_eq (by omega)]; omega
    have h1 : ¬ 576460752303423487 < x - y := by omega
    have h2 : ¬ x - y < -576460752303423488 := by omega
    simp only [sum, if_pos o]; simp [sub, half, fits]; steps; exact ⟨_, rfl, rfl⟩
  · simp only [sum, if_neg o]; simp [sub, half, fits]; steps
    cases'

include hx ha in
theorem addK_correct (k : Int) (hk : -1099511627776 < k ∧ k < 1099511627776) : Does (run (addK k) s) s.st (sum (x + k)) := by
  have h : Ok (x + k) → wrap c64 (16 * x + 16 * k) = 16 * (x + k) := fun o => by rw [wrap_eq (by omega)]; omega
  by_cases o : Ok (x + k) <;> by_cases p : k ≥ 0
  · have : ¬ 576460752303423487 - k < x := by omega
    simp only [addK, sum, if_pos o, if_pos p]; simp [run, S.get, arith, flag_eq, ha, h o, this]; exact ⟨_, rfl, rfl⟩
  · have : ¬ x < -576460752303423488 - k := by omega
    simp only [addK, sum, if_pos o, if_neg p]; simp [run, S.get, arith, flag_eq, ha, h o, this]; exact ⟨_, rfl, rfl⟩
  · have : 576460752303423487 - k < x := by omega
    simp only [addK, sum, if_neg o, if_pos p]; simp [run, S.get, arith, flag_eq, ha, this]; exact ⟨_, rfl⟩
  · have : x < -576460752303423488 - k := by omega
    simp only [addK, sum, if_neg o, if_neg p]; simp [run, S.get, arith, flag_eq, ha, this]; exact ⟨_, rfl⟩

include hx ha in
theorem addBig_correct (id k : Int) (hk : Ok k) (hid : id = 0 ∨ id = 1) :
    Does (run (addBig id k) s) s.st (sum (if id = 0 then x + k else x - k)) := by
  rcases hid with rfl | rfl
  · have h : wrap c64 (x + k) = x + k := wrap_eq (by omega)
    by_cases o : Ok (x + k)
    · have h' : wrap c64 ((x + k) * 16) = 16 * (x + k) := by rw [wrap_eq (by omega)]; omega
      have h1 : ¬ 576460752303423487 < x + k := by omega
      have h2 : ¬ x + k < -576460752303423488 := by omega
      simp only [sum, if_pos o, if_true]; simp [addBig, half, fits]; steps; exact ⟨_, rfl, rfl⟩
    · simp only [sum, if_neg o, if_true]; simp [addBig, half, fits]; steps
      cases'
  · have h : wrap c64 (x - k) = x - k := wrap_eq (by omega)
    by_cases o : Ok (x - k)
    · have h' : wrap c64 ((x - k) * 16) = 16 * (x - k) := by rw [wrap_eq (by omega)]; omega
      have h1 : ¬ 576460752303423487 < x - k := by omega
      have h2 : ¬ x - k < -576460752303423488 := by omega
      simp only [sum, if_pos o, show ¬ (1 : Int) = 0 by decide, if_false]; simp [addBig, half, fits]; steps; exact ⟨_, rfl, rfl⟩
    · simp only [sum, if_neg o, show ¬ (1 : Int) = 0 by decide, if_false]; simp [addBig, half, fits]; steps
      cases'

/-! ### Division -/

theorem quotient_le (x y : Int) : (x.tdiv y).natAbs ≤ x.natAbs := by rw [Int.natAbs_tdiv]; exact Nat.div_le_self _ _
theorem quotient_ok (h : ¬ (x = -576460752303423488 ∧ y = -1)) (hx : Ok x) : Ok (x.tdiv y) := by
  have := quotient_le x y
  by_cases h1 : y = -1
  · subst h1; have : x.tdiv (-1) = -x := by rw [Int.tdiv_neg, Int.tdiv_one]
    omega
  · by_cases h2 : x = -576460752303423488
    · subst h2
      by_cases h3 : y = 0
      · subst h3; exact ⟨by decide, by decide⟩
      · have h4 : y.natAbs ≠ 0 := by omega
        have h5 := Int.natAbs_tdiv (-576460752303423488) y
        rw [show Int.natAbs (-576460752303423488) = 576460752303423488 by decide] at h5
        rw [show Nat.div 576460752303423488 y.natAbs = 576460752303423488 / y.natAbs from rfl] at h5
        by_cases h6 : y.natAbs = 1
        · have : y = 1 := by omega
          subst this; decide
        · have : 576460752303423488 / y.natAbs ≤ 576460752303423488 / 2 := Nat.div_le_div_left (by omega) (by decide)
          omega
    · omega

include hx ha hb in
theorem quot_correct (h0 : y ≠ 0) (h : ¬ (x = -576460752303423488 ∧ y = -1)) (c : List I) :
    run (quot ++ c) s = run c { s with st := 16 * x.tdiv y :: s.st } := by
  have o := quotient_ok x y h hx
  have w : wrap c64 (x.tdiv y * 16) = 16 * x.tdiv y := by rw [wrap_eq (by omega)]; omega
  have : ¬ (y = -1 ∧ x = -9223372036854775808) := by omega
  simp [quot, run, S.get, arith, ha, hb, minC_eq, h0, w, this]

theorem divide_zero (hb : s.b = 16 * 0) : Does (run divide s) s.st (.error "zero") := by
  simp [divide, defined, run, S.get, hb]; exact ⟨_, rfl⟩

theorem divide_over (ha : s.a = 16 * (-576460752303423488)) (hb : s.b = 16 * (-1)) :
    Does (run divide s) s.st (sum ((-576460752303423488 : Int).tdiv (-1))) := by
  have w1 : wrap c64 1 = 1 := wrap_eq (by omega)
  simp [divide, defined, run, S.get, arith, flag_eq, ha, hb, sum, w1]; exact ⟨_, rfl⟩

/-- The test of the two cases that have no quotient lets every other pair through. -/
theorem defined_passes (st : List Int) (a b d e : Int) (n : b ≠ 0) (h : ¬ (a = -9223372036854775808 ∧ b = -16)) (c : List I) :
    run (defined ++ c) ⟨st, a, b, d, e⟩ = run c ⟨st, a, b, d, e⟩ := by
  have w0 : wrap c64 0 = 0 := wrap_eq (by omega)
  have w1 : wrap c64 1 = 1 := wrap_eq (by omega)
  by_cases p : a = -9223372036854775808
  · have q : ¬ b = -16 := fun q => h ⟨p, q⟩
    simp [defined, run, S.get, arith, flag_eq, n, p, q, w0, w1]
  · simp [defined, run, S.get, arith, flag_eq, n, p, w0, w1]

include hx ha hb in
theorem divide_else (h0 : y ≠ 0) (h : ¬ (x = -576460752303423488 ∧ y = -1)) : run divide s = run (quot ++ [exit]) s := by
  obtain ⟨st, a, b, d, e⟩ := s; simp only at ha hb
  exact defined_passes st a b d e (by omega) (by omega) _

include hx hy ha hb in
theorem divide_correct : Does (run divide s) s.st (quotient x y) := by
  unfold quotient
  by_cases h0 : y = 0
  · subst h0; exact divide_zero s hb
  · rw [if_neg h0]
    by_cases h : x = -576460752303423488 ∧ y = -1
    · obtain ⟨rfl, rfl⟩ := h; exact divide_over s ha hb
    · have o := quotient_ok x y h hx
      rw [divide_else s x y hx ha hb h0 h, quot_correct s x y hx ha hb h0 h [exit]]
      simp only [sum, if_pos o, run]; exact ⟨_, rfl, rfl⟩

/-- The fast path, and support.glon's word where it does not hold: y is 0, -1 or -2. -/
theorem fast_div (h : (y + 1).tdiv 2 ≠ 0) : y ≠ 0 ∧ y ≠ -1 := by
  constructor <;> rintro rfl <;> exact absurd rfl h

theorem through {prog : String → Option (List I)} {c c' : List I} {s s1 : S} {l : String} {n : Nat} {st : List Int} {r : Rule}
    (h : run c s = .goes l s1) (p : prog l = some c') (d : Does (runs prog n c' s1) st r) : Does (runs prog (n + 1) c s) st r := by
  simp only [runs, h, p]; exact d
theorem ends {prog : String → Option (List I)} {c : List I} {s : S} {n : Nat} {st : List Int} {r : Rule}
    (d : Does (run c s) st r) (p : ∀ l, r = .error l → prog l = Option.none) : Does (runs prog (n + 1) c s) st r := by
  cases r with
  | value v => obtain ⟨s', h, h'⟩ := d; exact ⟨s', by simp only [runs, h], h'⟩
  | error l => obtain ⟨s', h⟩ := d; exact ⟨s', by simp only [runs, h, p l rfl]⟩

include hx hy ha hb in
theorem div_correct : Does (runs slowDiv 2 div s) s.st (quotient x y) := by
  obtain ⟨st, a, b, d, e⟩ := s; simp only at ha hb; subst ha hb
  have w : wrap c64 (y + 1) = y + 1 := wrap_eq (by omega)
  by_cases h : (y + 1).tdiv 2 = 0
  · have r : run div ⟨st, 16 * x, 16 * y, d, e⟩ = .goes "slow" ⟨st, 16 * x, 16 * y, d, e⟩ := by simp [div, run, S.get, arith, w, h]
    refine through r rfl (ends (divide_correct _ x y hx hy rfl rfl) ?_)
    intro l; unfold quotient sum; (repeat' split) <;> intro e <;> cases e <;> rfl
  · obtain ⟨h0, h1⟩ := fast_div y h
    have o := quotient_ok x y (by omega) hx
    have q := quot_correct ⟨st, 16 * x, 16 * y, d, e⟩ x y hx rfl rfl h0 (by omega) []
    have r : run div ⟨st, 16 * x, 16 * y, d, e⟩ = run (quot ++ []) ⟨st, 16 * x, 16 * y, d, e⟩ := by simp [div, run, S.get, arith, w, h]
    simp only [runs, r, q, run, quotient, if_neg h0, sum, if_pos o]; exact ⟨_, rfl, rfl⟩

include hx ha in
theorem divK_correct (k : Int) (h0 : k ≠ 0) (h1 : k ≠ -1) : Does (run (divK k) s) s.st (quotient x k) := by
  have o := quotient_ok x k (by omega) hx
  have w : wrap c64 (x.tdiv k * 16) = 16 * x.tdiv k := by rw [wrap_eq (by omega)]; omega
  simp only [quotient, if_neg h0, sum, if_pos o]
  simp [divK, run, S.get, arith, ha, h0, h1, w]; exact ⟨_, rfl, rfl⟩

/-! ### Multiplication -/

theorem product_small (h : -536870912 < x ∧ x < 536870912) (h' : -536870912 < y ∧ y < 536870912) : Ok (x * y) := by
  have a : x.natAbs * y.natAbs ≤ 536870912 * 536870912 := Nat.mul_le_mul (by omega) (by omega)
  rw [← Int.natAbs_mul] at a; omega

include ha hb in
theorem product_correct (o : Ok (x * y)) (c : List I) : run (product ++ c) s = run c { s with st := 16 * (x * y) :: s.st } := by
  have e : 16 * x * y = 16 * (x * y) := Int.mul_assoc _ _ _
  have w : wrap c64 (16 * x * y) = 16 * (x * y) := by rw [e]; exact wrap_eq (by omega)
  simp [product, run, S.get, arith, ha, hb, half_eq, w]

/-- What the slow path asks: |x| ≤ (2^59 - 1 + d) / |y|, d = 1 if the signs differ. -/
theorem fits_iff (h0 : y ≠ 0) (d : Nat) (hd : d = if (x < 0) ≠ (y < 0) then 1 else 0) :
    (x.natAbs : Int) ≤ (576460752303423487 + (d : Int)).tdiv y.natAbs ↔ Ok (x * y) := by
  have p : 0 < y.natAbs := by omega
  have e : (576460752303423487 + (d : Int)).tdiv y.natAbs = ((576460752303423487 + d) / y.natAbs : Nat) := by
    rw [Int.tdiv_eq_ediv_of_nonneg (by omega)]; rfl
  rw [e, Int.ofNat_le, Nat.le_div_iff_mul_le p, ← Int.natAbs_mul]
  by_cases hx : x < 0 <;> by_cases hy : y < 0 <;> simp [hx, hy] at hd <;> subst hd
  · have := Int.mul_pos_of_neg_of_neg hx hy; omega
  · have := Int.mul_nonpos_of_nonpos_of_nonneg (Int.le_of_lt hx) (Int.not_lt.mp hy); omega
  · have := Int.mul_nonpos_of_nonneg_of_nonpos (Int.not_lt.mp hx) (Int.le_of_lt hy); omega
  · have := Int.mul_nonneg (Int.not_lt.mp hx) (Int.not_lt.mp hy); omega

theorem abs_run (r : R) (v : Int) (hv : Ok v) (h : s.get r = 16 * v) (c : List I) :
    run (abs16 r ++ c) s = run c { s with st := v.natAbs :: s.st } := by
  have w2 : wrap c64 2 = 2 := wrap_eq (by omega)
  have w0 : wrap c64 0 = 0 := wrap_eq (by omega)
  have w1 : wrap c64 1 = 1 := wrap_eq (by omega)
  have wm : wrap c64 (-1) = -1 := wrap_eq (by omega)
  have wn : wrap c64 (-v) = -v := wrap_eq (by omega)
  have wv : wrap c64 v = v := wrap_eq (by omega)
  have g : ∀ st, S.get { s with st := st } r = 16 * v := by intro st; cases r <;> exact h
  by_cases n : v < 0
  · have : (v.natAbs : Int) = -v := by omega
    have n' : 16 * v < 0 := by omega
    simp [abs16, run, g, arith, flag_eq, half_eq, n, n', w2, wm, wn, this]
  · have : (v.natAbs : Int) = v := by omega
    have n' : ¬ 16 * v < 0 := by omega
    simp [abs16, run, g, arith, flag_eq, half_eq, n, n', w0, w1, wv, this]

include hx hy ha hb in
theorem multiply_correct : Does (runs slowMul 2 multiply s) s.st (sum (x * y)) := by
  obtain ⟨st, a, b, d, e⟩ := s; simp only at ha hb; subst ha hb
  by_cases h0 : y = 0
  · subst h0
    have r : run multiply ⟨st, 16 * x, 16 * 0, d, e⟩ = .goes "mu-zero" ⟨st, 16 * x, 16 * 0, d, e⟩ := by simp [multiply, run, S.get]
    have z : sum (x * 0) = .value 0 := by simp [sum]
    rw [z]; exact through r rfl ⟨⟨0 :: st, 16 * x, 16 * 0, d, e⟩, rfl, rfl⟩
  · have n : ¬ 16 * y = 0 := by omega
    let t : Nat := if (x < 0) ≠ (y < 0) then 1 else 0
    have f := fits_iff x y h0 t rfl
    have hd : (if (if decide (16 * x < 0) = true then (1 : Int) else 0) = (if decide (16 * y < 0) = true then 1 else 0) then (0 : Int) else 1) = t := by
      have a : 16 * x < 0 ↔ x < 0 := by omega
      have b : 16 * y < 0 ↔ y < 0 := by omega
      simp only [a, b, t]; by_cases p : x < 0 <;> by_cases q : y < 0 <;> simp [p, q]
    have hd1 : (t : Int) = 0 ∨ (t : Int) = 1 := by simp only [t]; split <;> simp
    have wd : wrap c64 (576460752303423487 + t) = 576460752303423487 + t := wrap_eq (by omega)
    have nz : ¬ (y.natAbs : Int) = 0 := by omega
    have nm : ¬ (y.natAbs : Int) = -1 := by omega
    let s1 : S := ⟨st, 16 * x, 16 * y, t, e⟩
    let s2 : S := ⟨st, 16 * x, 16 * y, t, y.natAbs⟩
    have r1 : run multiply ⟨st, 16 * x, 16 * y, d, e⟩ = run (abs16 B ++ ([I.set E] ++ abs16 A ++ [lit 576460752303423487, I.get D, op 0, I.get E, op 3, op 10, zb "mu-over"] ++ product ++ [exit])) s1 := by
      simp [multiply, run, S.get, S.set, arith, flag_eq, n, s1]; rw [← hd]
      by_cases p : 16 * x < 0 <;> by_cases q : 16 * y < 0 <;> simp [p, q]
    have r2 : run multiply ⟨st, 16 * x, 16 * y, d, e⟩ = run (abs16 A ++ ([lit 576460752303423487, I.get D, op 0, I.get E, op 3, op 10, zb "mu-over"] ++ product ++ [exit])) s2 := by
      rw [r1, abs_run s1 B y hy rfl]; simp [run, S.set, s1, s2]
    by_cases o : Ok (x * y)
    · have f' := f.mpr o
      have r3 : run multiply ⟨st, 16 * x, 16 * y, d, e⟩ = run (product ++ [exit]) s2 := by
        rw [r2, abs_run s2 A x hx rfl]; simp [h0, run, S.get, arith, flag_eq, wd, nz, nm, f', s2]
      rw [product_correct s2 x y rfl rfl o] at r3
      simp only [runs, r3, run, sum, if_pos o]; exact ⟨_, rfl, rfl⟩
    · have f' : ¬ (x.natAbs : Int) ≤ _ := fun h => o (f.mp h)
      have r3 : run multiply ⟨st, 16 * x, 16 * y, d, e⟩ = .goes "mu-over" s2 := by
        rw [r2, abs_run s2 A x hx rfl]; simp [h0, run, S.get, arith, flag_eq, wd, nz, nm, f', s2]
      refine through r3 rfl ?_
      simp only [runs, run, sum, if_neg o]; exact ⟨_, rfl⟩

theorem small_run (r : R) (v : Int) (h : s.get r = v) (c : List I) :
    run (small r ++ c) s = if v.tdiv 8589934592 = 0 then run c s else .goes "slow" s := by
  by_cases p : v.tdiv 8589934592 = 0 <;> simp [small, run, h, arith, flag_eq, p]

include hx hy ha hb in
theorem mul_correct : Does (runs slowMul 3 mul s) s.st (sum (x * y)) := by
  have m := multiply_correct s x y hx hy ha hb
  have e : run mul s = if (16 * x).tdiv 8589934592 = 0 then (if (16 * y).tdiv 8589934592 = 0 then run product s else .goes "slow" s) else .goes "slow" s := by
    unfold mul; rw [List.append_assoc, small_run s A _ ha, small_run s B _ hb]
  by_cases h : (16 * x).tdiv 8589934592 = 0
  · by_cases h' : (16 * y).tdiv 8589934592 = 0
    · have o := product_small x y ((small_iff x).mp h) ((small_iff y).mp h')
      have q := product_correct s x y ha hb o []
      rw [List.append_nil] at q
      rw [if_pos h, if_pos h', q] at e
      simp only [runs, e, run, sum, if_pos o]; exact ⟨_, rfl, rfl⟩
    · rw [if_pos h, if_neg h'] at e; exact through e rfl m
  · rw [if_neg h] at e; exact through e rfl m

include hx ha in
theorem mulK_correct (k : Int) (hk : -536870912 < k ∧ k < 536870912) : Does (runs slowMul 3 (mulK k) s) s.st (sum (x * k)) := by
  by_cases h : (16 * x).tdiv 8589934592 = 0
  · have o := product_small x k ((small_iff x).mp h) hk
    have r : run (mulK k) s = run (product ++ []) { s with b := 16 * k } := by simp [mulK, small, run, S.get, S.set, arith, flag_eq, ha, h]
    rw [product_correct { s with b := 16 * k } x k ha rfl o] at r
    simp only [runs, r, run, sum, if_pos o]; exact ⟨_, rfl, rfl⟩
  · have r : run (mulK k) s = .goes "slow" { s with b := 16 * k } := by simp [mulK, small, run, S.get, S.set, arith, flag_eq, ha, h]
    exact through r rfl (multiply_correct { s with b := 16 * k } x k hx (by omega) ha rfl)

include hx ha in
theorem mulBig_correct (k : Int) (hk : Ok k) : Does (runs slowMul 3 (mulBig k) s) s.st (sum (x * k)) := by
  have m := mul_correct { s with b := 16 * k } x k hx hk ha rfl
  have r : run (mulBig k) s = run mul { s with b := 16 * k } := by simp [mulBig, run, S.set]
  simp only [runs, r] at m ⊢; exact m

/-! ### Comparison, types, truth -/

/-- What < > <= >= are, by HOST id. -/
def Holds (id x y : Int) : Prop := (id = 8 ∧ x < y) ∨ (id = 9 ∧ x > y) ∨ (id = 10 ∧ x ≤ y) ∨ (id = 11 ∧ x ≥ y)
instance (id x y : Int) : Decidable (Holds id x y) := by unfold Holds; infer_instance

include ha hb in
theorem compare_correct (id : Int) (h : id = 8 ∨ id = 9 ∨ id = 10 ∨ id = 11) :
    Does (run (compare id) s) s.st (.value (16 * truth (Holds id x y))) := by
  have w0 : wrap c64 0 = 0 := wrap_eq (by omega)
  have w1 : wrap c64 16 = 16 := wrap_eq (by omega)
  rcases h with rfl | rfl | rfl | rfl <;> simp [compare, run, S.get, arith, flag_eq, ha, hb, Holds, truth] <;> split <;>
    simp_all [w0, w1] <;> first | exact ⟨_, rfl, rfl⟩ | (exfalso; omega)

include ha in
theorem compareK_correct (id k : Int) (h : id = 8 ∨ id = 9 ∨ id = 10 ∨ id = 11) :
    Does (run (compareK id k) s) s.st (.value (16 * truth (Holds id x k))) := by
  have w0 : wrap c64 0 = 0 := wrap_eq (by omega)
  have w1 : wrap c64 16 = 16 := wrap_eq (by omega)
  rcases h with rfl | rfl | rfl | rfl <;> simp [compareK, run, S.get, arith, flag_eq, ha, Holds, truth] <;> split <;>
    simp_all [w0, w1] <;> first | exact ⟨_, rfl, rfl⟩ | (exfalso; omega)

/-- One of the two cells is an integer: then only the same cell is equal. -/
theorem equalInt_correct (a b : Int) (h1 : s.a = a) (h2 : s.b = b) (h : a.tmod 16 = 0 ∨ b.tmod 16 = 0) :
    Does (run equalInt s) s.st (.value (16 * truth (Equal a b))) := by
  have w0 : wrap c64 0 = 0 := wrap_eq (by omega)
  have w1 : wrap c64 16 = 16 := wrap_eq (by omega)
  have q : Equal a b ↔ a = b := by unfold Equal Word; omega
  have t : truth (Equal a b) = if a = b then 1 else 0 := by unfold truth; simp only [q]
  rw [t]
  by_cases e : a = b <;> simp [equalInt, compare, run, S.get, arith, flag_eq, h1, h2, e, w0, w1] <;> exact ⟨_, rfl, rfl⟩

/-- Before an argument is used as an integer: v is any cell. -/
theorem isInt_correct (r : R) (v : Int) (h : s.get r = v) :
    ((∃ x, v = 16 * x) → run (isInt r) s = .done s) ∧ ((¬ ∃ x, v = 16 * x) → run (isInt r) s = .goes "type" s) := by
  have t : v.tmod 16 = 0 ↔ ∃ x, v = 16 * x := by rw [← Int.dvd_iff_tmod_eq_zero]; exact Iff.rfl
  constructor <;> intro e <;> rw [← t] at e <;> simp [isInt, run, arith, flag_eq, h, e]

/-- 0 and none are false; NONE is the cell 1. -/
theorem isTrue_correct (v : Int) (st : List Int) (h : s.st = v :: st) : Does (run isTrue s) st (.value (truth (v ≠ 0 ∧ v ≠ 1))) := by
  have w0 : wrap c64 0 = 0 := wrap_eq (by omega)
  have w1 : wrap c64 1 = 1 := wrap_eq (by omega)
  by_cases h0 : v = 0 <;> by_cases h1 : v = 1 <;>
    simp [isTrue, run, S.get, S.set, arith, flag_eq, h, truth, h0, h1, w0, w1] <;> exact ⟨_, rfl, rfl⟩

/-- Any two cells. -/
theorem equal_correct (a b : Int) (h1 : s.a = a) (h2 : s.b = b) : Does (runs equals 3 equal s) s.st (.value (truth (Equal a b))) := by
  by_cases e : a = b
  · simp [equal, runs, run, S.get, arith, flag_eq, h1, h2, truth, Equal, e]; exact ⟨_, rfl, rfl⟩
  · by_cases a1 : 2 ≤ a.tmod 16 <;> by_cases a2 : a.tmod 16 ≤ 5 <;> by_cases b1 : 2 ≤ b.tmod 16 <;> by_cases b2 : b.tmod 16 ≤ 5 <;>
      by_cases c : a.tdiv 16 = b.tdiv 16 <;>
      simp [equal, eqWords, eqNo, eqNot, equals, runs, run, S.get, arith, flag_eq, h1, h2, truth, Equal, Word, e, a1, a2, b1, b2, c] <;>
      first | exact ⟨_, rfl, rfl⟩ | (simp_all; done) | (exfalso; omega)

/-! ## The text, for prove.sh -/

def opNames : List String := ["ADD", "SUB", "MUL", "DIV", "MOD", "NEG", "EQ", "NE", "LT", "GT", "LE", "GE"]
def R.show : R → String | .A => "SCRATCH_A" | .B => "SCRATCH_B" | .D => "SCRATCH_D" | .E => "SCRATCH_E"
def I.show : I → String
  | .lit n => s!"LIT {n}" | .int n => s!"INT {n}" | .none => "NONE" | .get r => s!"LIT {r.show} @" | .set r => s!"LIT {r.show} !"
  | .op id => opNames.getD id.toNat "?" | .dup => "DUP" | .drop => "DROP" | .zb l => s!"ZBRANCH {l}" | .go l => s!"BRANCH {l}" | .exit => "EXIT"
def text (l : List I) : String := " ".intercalate (l.map I.show)

end Glon

#print axioms Glon.add_correct
#print axioms Glon.sub_correct
#print axioms Glon.addK_correct
#print axioms Glon.addBig_correct
#print axioms Glon.mul_correct
#print axioms Glon.mulK_correct
#print axioms Glon.mulBig_correct
#print axioms Glon.div_correct
#print axioms Glon.divK_correct
#print axioms Glon.divide_correct
#print axioms Glon.compare_correct
#print axioms Glon.compareK_correct
#print axioms Glon.equal_correct
#print axioms Glon.equalInt_correct
#print axioms Glon.isInt_correct
#print axioms Glon.isTrue_correct
