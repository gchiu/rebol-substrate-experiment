/-
Self.lean - three things that the compiler relies on to compile itself, as models made by hand after the text.

1. `pack` and `unpack` (c/pack and c/unpack in write.glon): seven characters go into one cell and come out again as they were, and the cell never gets
   to the numbers at which S1's multiplication could overflow.
2. `clear` (g2m/bare in support.glon): it ends; afterwards every cell of the compiled call is 0, and every other cell is as it was.
3. `Enough` (the stack need of a unit in reference.py and rest.glon): if each function's need is at least its own cells, and its own cells and the need of
   each function it calls that does not look for itself, then no chain of such calls takes more than the need of its first function.
-/
namespace Glon.Self

/-! ## Packing -/

/-- What the inner loop of c/pack makes of the characters. -/
def pack : List Nat → Nat → Nat
  | [], acc => acc
  | c :: cs, acc => pack cs (acc * 256 + c)

/-- What c/unpack takes out of a cell, the last character first. -/
def unpack : Nat → Nat → List Nat
  | 0, _ => []
  | n + 1, v => unpack n (v / 256) ++ [v % 256]

theorem pack_append (cs : List Nat) (c acc : Nat) : pack (cs ++ [c]) acc = pack cs acc * 256 + c := by
  induction cs generalizing acc with
  | nil => rfl
  | cons d ds ih => simp only [List.cons_append, pack]; exact ih _

theorem unpack_pack_rev (cs : List Nat) (h : ∀ c ∈ cs, c < 256) : unpack cs.length (pack cs.reverse 0) = cs.reverse := by
  induction cs with
  | nil => rfl
  | cons c cs ih =>
    have hc : c < 256 := h c (by simp)
    have ht : ∀ d ∈ cs, d < 256 := fun d hd => h d (by simp [hd])
    rw [List.reverse_cons, pack_append, List.length_cons, unpack]
    have h1 : (pack cs.reverse 0 * 256 + c) / 256 = pack cs.reverse 0 := by omega
    have h2 : (pack cs.reverse 0 * 256 + c) % 256 = c := by omega
    rw [h1, h2, ih ht]

/-- Whatever characters go in come out. -/
theorem unpack_pack (cs : List Nat) (h : ∀ c ∈ cs, c < 256) : unpack cs.length (pack cs 0) = cs := by
  have := unpack_pack_rev cs.reverse (fun c hc => h c (by simpa using hc))
  simpa using this

theorem pack_bound (cs : List Nat) (acc : Nat) (h : ∀ c ∈ cs, c < 256) : pack cs acc < (acc + 1) * 256 ^ cs.length := by
  induction cs generalizing acc with
  | nil => simp [pack]
  | cons c cs ih =>
    have hc : c < 256 := h c (by simp)
    have := ih (acc * 256 + c) (fun d hd => h d (by simp [hd]))
    have h2 : (acc * 256 + c + 1) * 256 ^ cs.length ≤ ((acc + 1) * 256) * 256 ^ cs.length := Nat.mul_le_mul_right _ (by omega)
    simp only [pack, List.length_cons, Nat.pow_succ]
    calc pack cs (acc * 256 + c) < _ := this
      _ ≤ _ := h2
      _ = (acc + 1) * (256 ^ cs.length * 256) := by rw [Nat.mul_assoc, Nat.mul_comm 256]

/-- Seven characters stay below 2 ^ 56, so a cell of 64 bits with a sign holds them. -/
theorem seven_fit (cs : List Nat) (h : ∀ c ∈ cs, c < 256) (n : cs.length = 7) : pack cs 0 < 2 ^ 56 := by
  have := pack_bound cs 0 h
  rw [n] at this
  exact this

/-! ## Clearing the stack before an error is made -/

abbrev Memory := Nat → Int

/-- g2m/bare from ba-next on: is SP the floor?  If not, 0 is pushed, and again.  `fuel` is only for Lean. -/
def clear : Nat → Nat → Nat → Memory → Option (Nat × Memory)
  | 0, _, _, _ => none
  | fuel + 1, floor, sp, m => if sp = floor then some (sp, m) else clear fuel floor (sp - 1) (fun a => if a = sp - 1 then 0 else m a)

/-- With SP n cells above the floor it ends at the floor; those n cells are 0 and no other has changed. -/
theorem clear_right (n floor : Nat) (m : Memory) :
    ∃ m', clear (n + 1) floor (floor + n) m = some (floor, m') ∧ (∀ a, floor ≤ a → a < floor + n → m' a = 0) ∧ (∀ a, a < floor ∨ floor + n ≤ a → m' a = m a) := by
  induction n generalizing m with
  | zero => exact ⟨m, by simp [clear], fun a h1 h2 => by omega, fun a _ => rfl⟩
  | succ n ih =>
    obtain ⟨m', he, hz, hk⟩ := ih (fun a => if a = floor + n then 0 else m a)
    refine ⟨m', ?_, ?_, ?_⟩
    · have h1 : ¬ floor + (n + 1) = floor := by omega
      have h2 : floor + (n + 1) - 1 = floor + n := by omega
      rw [clear, if_neg h1, h2]; exact he
    · intro a h1 h2
      by_cases ha : a = floor + n
      · rw [hk a (by omega), if_pos ha]
      · exact hz a h1 (by omega)
    · intro a h
      rw [hk a (by omega), if_neg (by omega)]

/-! ## How much stack a unit asks for -/

/-- calls f g: f calls g, and g does not look by itself if there is room. -/
structure Enough (calls : Nat → Nat → Prop) (own need : Nat → Nat) : Prop where
  self : ∀ f, own f ≤ need f
  call : ∀ f g, calls f g → own f + need g ≤ need f

/-- Each calls the next. -/
def Chain (calls : Nat → Nat → Prop) : Nat → List Nat → Prop
  | _, [] => True
  | f, g :: gs => calls f g ∧ Chain calls g gs

/-- The cells that a chain of calls has on the stack at once. -/
def cells (own : Nat → Nat) : Nat → List Nat → Nat
  | f, [] => own f
  | f, g :: gs => own f + cells own g gs

theorem enough {calls : Nat → Nat → Prop} {own need : Nat → Nat} (h : Enough calls own need) (f : Nat) (gs : List Nat) (c : Chain calls f gs) :
    cells own f gs ≤ need f := by
  induction gs generalizing f with
  | nil => exact h.self f
  | cons g gs ih => have := ih g c.2; have := h.call f g c.1; simp only [cells]; omega

end Glon.Self

#print axioms Glon.Self.unpack_pack
#print axioms Glon.Self.seven_fit
#print axioms Glon.Self.clear_right
#print axioms Glon.Self.enough
