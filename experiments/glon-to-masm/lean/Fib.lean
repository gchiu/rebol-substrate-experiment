/-
Fib.lean - a whole program: the code that glon-to-masm makes of programs/fib.glon, with support.glon's g2m/add, computes the Fibonacci
numbers, for every argument whose result is a Glon integer.  prove.sh compares the code with what the compiler writes.
-/
import Flow
open S1 Aot
namespace Glon
set_option linter.unusedSimpArgs false
open I R

def fib : Nat → Int
  | 0 => 0
  | 1 => 1
  | n + 2 => fib (n + 1) + fib n

def fib1 : List I := [set ret, room, dup, set (v 0), int 2, op 8, zb "L2", get (v 0), go "L3"]
def fib2 : List I := [get (v 0), get ret, get (v 0), dup, int (-576460752303423487), op 11, zb "over", int (-1), op 0]
def fib3 : List I := [set A, set ret, set (v 0), get A, get ret, get (v 0), dup, int (-576460752303423486), op 11, zb "over", int (-2), op 0]
def fib4 : List I := [set A, set ret, get A]
/-- The code of F1; L2 is where fib2 begins, L3 where fib5 does. -/
def fibCode : List I := fib1 ++ fib2 ++ [jsr "F1"] ++ fib3 ++ [jsr "F1"] ++ fib4 ++ [jsr "add"] ++ leave

theorem fib_grows (n : Nat) : 0 ≤ fib n ∧ fib n ≤ fib (n + 1) := by
  induction n with
  | zero => decide
  | succ n ih => exact ⟨Int.le_trans ih.1 ih.2, by show fib (n + 1) ≤ fib (n + 1) + fib n; omega⟩

/-- An argument below 2, negative ones too, is the result. -/
theorem fib_small (x : Int) (hx : x < 2) (g : Int) (st : List Int) (m : M) :
    run fib1 ⟨g :: 16 * x :: st, m⟩ = .goes "L3" ⟨16 * x :: st, (m.put ret g).put (v 0) (16 * x)⟩ := by
  have : 16 * x < 32 := by omega
  simp [fib1, run, arith, flag_eq, M.put, this]

/-- `g` is where to go back to, `st` what the caller has on the stack.  There is room for the calls: if not, the machine stops. -/
theorem fib_correct {P : Nat → Option I} {L : String → Nat} (hp : Placed P L) (h : At P (L "F1") fibCode)
    (h2 : L "L2" = L "F1" + 9) (h3 : L "L3" = L "F1" + 36) (ha : At P (L "add") add) (n : Nat) (hn : n < 576460752303423488) (o : Ok (fib n))
    (g : Nat) (st : List Int) (m : M) : ∃ m', Goes P L (L "F1") ⟨g :: 16 * (n : Int) :: st, m⟩ g ⟨16 * fib n :: st, m'⟩ := by
  have hh := h
  unfold fibCode at h; rw [At.append, At.append, At.append, At.append, At.append, At.append, At.append] at h
  obtain ⟨⟨⟨⟨⟨⟨⟨c1, c2⟩, j1⟩, c3⟩, j2⟩, c4⟩, j3⟩, c5⟩ := h
  simp only [List.length_append, List.length_singleton, show fib1.length = 9 from rfl, show fib2.length = 9 from rfl, show fib3.length = 12 from rfl,
    show fib4.length = 3 from rfl, Nat.reduceAdd] at c2 j1 c3 j2 c4 j3 c5
  match n with
  | 0 => exact ⟨_, .trans (.goes c1 (fib_small 0 (by decide) g st m)) (.backs (h3 ▸ c5) (by simp [leave, run, M.put, fib]; rfl))⟩
  | 1 => exact ⟨_, .trans (.goes c1 (fib_small 1 (by decide) g st m)) (.backs (h3 ▸ c5) (by simp [leave, run, M.put, fib]; rfl))⟩
  | n + 2 =>
    have f1 := fib_grows n; have f2 := fib_grows (n + 1)
    simp only [fib] at o f2
    let N : Int := ((n + 2 : Nat) : Int)
    let m1 := (m.put ret g).put (v 0) (16 * N)
    have e1 : ((n + 1 : Nat) : Int) = N - 1 := by omega
    have e2 : ((n : Nat) : Int) = N - 2 := by omega
    have k1 : wrap c64 (16 * N + -16) = 16 * (N - 1) := by rw [wrap_eq (by omega)]; omega
    have k2 : wrap c64 (16 * N + -32) = 16 * (N - 2) := by rw [wrap_eq (by omega)]; omega
    have r1 : run fib1 ⟨g :: 16 * N :: st, m⟩ = .goes "L2" ⟨st, m1⟩ := by
      have : ¬ 16 * N < 32 := by omega
      simp [fib1, run, arith, flag_eq, M.put, this, m1]
    have r2 : run fib2 ⟨st, m1⟩ = .done ⟨16 * (N - 1) :: g :: 16 * N :: st, m1⟩ := by
      have : -9223372036854775792 ≤ 16 * N := by omega
      simp [fib2, run, arith, flag_eq, M.put, this, m1, k1]
    obtain ⟨m2, s1⟩ := fib_correct hp hh h2 h3 ha (n + 1) (by omega) (by omega) (L "F1" + 19) (g :: 16 * N :: st) m1
    have r3 : ∃ m3 : M, run fib3 ⟨16 * fib (n + 1) :: g :: 16 * N :: st, m2⟩ = .done ⟨16 * (N - 2) :: g :: 16 * fib (n + 1) :: st, m3⟩ := by
      have : -9223372036854775776 ≤ 16 * N := by omega
      exact ⟨_, by simp [fib3, run, arith, flag_eq, M.put, this, k2]; rfl⟩
    obtain ⟨m3, r3⟩ := r3
    obtain ⟨m4, s2⟩ := fib_correct hp hh h2 h3 ha n (by omega) (by omega) (L "F1" + 32) (g :: 16 * fib (n + 1) :: st) m3
    let m5 := (m4.put A (16 * fib n)).put ret g
    have r4 : run fib4 ⟨16 * fib n :: g :: 16 * fib (n + 1) :: st, m4⟩ = .done ⟨16 * fib n :: 16 * fib (n + 1) :: st, m5⟩ := by
      simp [fib4, run, M.put, m5]
    have a := add_correct m5 st (fib (n + 1)) (fib n) ((L "F1" + 35 + 1 : Nat) : Int) (by omega) (by omega)
    rw [show sum (fib (n + 1) + fib n) = .value (16 * (fib (n + 1) + fib n)) by simp only [sum, if_pos o]] at a
    have s3 := routine_correct (L := L) hp j3 ha a
    obtain ⟨m6, s3, same⟩ := s3
    have g6 : m6 ret = g := by rw [same ret (by decide) (by decide) (by decide) (by decide)]; simp [m5, M.put]
    have a1 := Goes.goes (L := L) c1 r1; rw [h2] at a1
    have a2 := Goes.done (L := L) c2 r2
    have a3 := (Goes.jsr (L := L) (s := ⟨16 * (N - 1) :: g :: 16 * N :: st, m1⟩) j1)
    have a4 := Goes.done (L := L) c3 r3
    have a5 := (Goes.jsr (L := L) (s := ⟨16 * (N - 2) :: g :: 16 * fib (n + 1) :: st, m3⟩) j2)
    have a6 := Goes.done (L := L) c4 r4
    have a7 := Goes.backs (L := L) (s := ⟨16 * (fib (n + 1) + fib n) :: st, m6⟩) (t := ⟨16 * (fib (n + 1) + fib n) :: st, m6⟩) (n := g) c5 (by simp [leave, run, g6])
    rw [e1] at s1; rw [e2] at s2
    exact ⟨m6, a1.trans (a2.trans (a3.trans (s1.trans (a4.trans (a5.trans (s2.trans (a6.trans (s3.trans a7))))))))⟩
termination_by n

/-! ## The text, for prove.sh -/

def opNames : List String := ["ADD", "SUB", "MUL", "DIV", "MOD", "NEG", "EQ", "NE", "LT", "GT", "LE", "GE"]
def R.show : R → String
  | .A => "LIT SCRATCH_A" | .B => "LIT SCRATCH_B" | .C => "LIT SCRATCH_C" | .D => "LIT SCRATCH_D"
  | .loc f i => s!"LIT {"{"}v:f{f}:{i}{"}"}" | .home f => s!"LIT {"{"}v:f{f}:r{"}"}"
  | .v i => "LIT {v:f:" ++ toString i ++ "}" | .ret => "LIT {v:f:r}" | .site => "LIT 24619" | .rp => "LIT REG_RP" | .mem a => s!"LIT {a}"
def I.show : I → String
  | .lit n => s!"LIT {n}" | .int n => s!"INT {n}" | .none => "NONE" | .get r => s!"{r.show} @" | .set r => s!"{r.show} !"
  | .op id => opNames.getD id.toNat "?" | .dup => "DUP" | .drop => "DROP" | .zb l => s!"ZBRANCH {l}" | .go l => s!"BRANCH {l}"
  | .jsr l => s!"JSR {l}" | .back => "GO" | .lower k => s!"LIT REG_SP @ LIT {k} ADD LIT REG_SP !" | .pick k => s!"LIT REG_SP @ LIT {k} ADD @"
  | .fetch => "@" | .store => "!" | .arity n => s!"ARITY {n}" | .exit => "EXIT"
  | .room => s!"LIT REG_SP @ LIT {"{floor}"} @ GE ZBRANCH deep"
def text (l : List I) : String := " ".intercalate (l.map I.show)

end Glon

#print axioms Glon.add_correct
#print axioms Glon.subtract_correct
#print axioms Glon.addK_correct
#print axioms Glon.over_correct
#print axioms Glon.multiply_correct
#print axioms Glon.divide_correct
#print axioms Glon.divK_correct
#print axioms Glon.compare_correct
#print axioms Glon.compareK_correct
#print axioms Glon.equalInt_correct
#print axioms Glon.isTrue_correct
#print axioms Glon.integers_correct
#print axioms Glon.integer_correct
#print axioms Glon.equal_correct
#print axioms Glon.routine_correct
#print axioms Glon.loadUnsure_correct
#print axioms Glon.assign_correct
#print axioms Glon.enter_correct
#print axioms Glon.function_correct
#print axioms Glon.under_correct
#print axioms Glon.restore_correct
#print axioms Glon.call_correct
#print axioms Glon.callLate_correct
#print axioms Glon.either_correct
#print axioms Glon.rounds_correct
#print axioms Glon.repeat_correct
#print axioms Glon.range_correct
#print axioms Glon.while_correct
#print axioms Glon.drop_kept
#print axioms Glon.set_get
#print axioms Glon.get_get
#print axioms Glon.get_set
#print axioms Glon.times_zb
#print axioms Glon.go_next
#print axioms Glon.fib_correct
