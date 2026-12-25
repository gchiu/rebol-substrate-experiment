/-
Inside.lean - a block touches no cell outside M.  The meaning Blocks.lean gives to a statement reads 0 there and writes
nothing, where C would do anything at all, so this is needed beside `block_correct`.  Header.lean asks for
`inside` of every block of a file.
-/
import BlocksProof
open S1
namespace Aot
variable {c : Cfg}

/-- The cells of M that a statement reads or writes. -/
def St.cells (sp : Int) (l : L c) : St → List Int
  | .load _ off => [sp + off]
  | .push off _ => [sp + off]
  | .fetch _ x => [x.get l.e]
  | .store x _ => [x.get l.e]
  | .low x _ => [x]
  | _ => []

/-- Every statement that runs keeps inside M. -/
def Safe (CE sp : Int) : List St → L c → Prop
  | [], _ => True
  | s :: r, l => (∀ a ∈ s.cells sp l, c.inMem a) ∧ ∀ l', s.run CE sp l = .inl l' → Safe CE sp r l'

/-- Offsets are those BEGIN has made room for, and a computed address was tested right before.  `k`: what was. -/
def inside (up down : Nat) : Option Val → List St → Bool
  | _, [] => true
  | k, s :: r =>
    (match s with
      | .load _ off => decide (-(up : Int) ≤ off ∧ off < down)
      | .push off _ => decide (-(up : Int) ≤ off ∧ off < down)
      | .fetch _ x => decide (k = some x)
      | .store x _ => decide (k = some x)
      | .low x _ => decide (2 ≤ x ∧ x < 256)
      | _ => true) &&
    inside up down (match s with | .plain x _ _ => some x | .free x _ _ _ _ => some x | _ => none) r

theorem inside_ok {CE sp : Int} {up down : Nat} (hC : 256 ≤ CE) (hN : CE ≤ c.N) (h1 : CE + up ≤ sp) (h2 : sp ≤ c.N - down)
    (r : List St) (k : Option Val) (l : L c) (h : inside up down k r = true) (hk : ∀ x, k = some x → c.inMem (x.get l.e)) : Safe CE sp r l := by
  induction r generalizing k l with
  | nil => trivial
  | cons s r ih =>
    unfold inside at h
    rw [Bool.and_eq_true] at h
    obtain ⟨h, h'⟩ := h
    refine ⟨?_, fun l' hl => ih _ l' h' ?_⟩
    · intro a ha
      cases s <;> simp only [St.cells, List.mem_singleton, List.not_mem_nil] at ha <;> subst ha <;> simp only [decide_eq_true_eq] at h
      · omega
      · omega
      · exact hk _ h
      · exact hk _ h
      · omega
    · intro x hx
      cases s <;> simp only [reduceCtorEq, Option.some.injEq] at hx
      · subst hx; simp only [St.run] at hl; split at hl
        · cases hl; omega
        · cases hl
      · subst hx; simp only [St.run] at hl; split at hl
        · cases hl; omega
        · cases hl

/-- After BEGIN has let it in. -/
theorem block_inside {b : Block} {CE sp : Int} (l : L c) (hC : 256 ≤ CE) (hN : CE ≤ c.N) (h : inside b.up b.down none b.body = true)
    (hb : CE + b.up ≤ sp ∧ sp ≤ c.N - b.down) : Safe CE sp b.body l :=
  inside_ok hC hN hb.1 hb.2 _ _ l h (by intro x hx; cases hx)

end Aot

#print axioms Aot.block_inside
