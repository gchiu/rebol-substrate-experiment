/-
Cells.lean - blocks: reading, measuring and changing them, calling the masm words that change them, and what may go into a variable.

A block is a value v with the tag 6; v - 6 is the address of how many values it has, v - 5 of its site (below 0 if it belongs to a call),
and from v - 4 are its values.  Two names of one block are the same value, so what is changed under one is changed under the other.
-/
import Flow
open S1 Aot
namespace Glon
set_option linter.unusedSimpArgs false
set_option linter.unusedVariables false
open I R

variable {P : Nat → Option I} {L : String → Nat} (m : M) (st : List Int) (g : Int)

/-- An address, or a value that has one, as far as memory can go. -/
abbrev Near (a : Int) : Prop := 16 ≤ a ∧ a < 4611686018427387904
def count (m : M) (b : Int) : Int := m (mem (b - 6))
def item (m : M) (b i : Int) : Int := m (mem (b - 4 + i))

/-- block-at b i for any two values: the value there; or the error for the first that is wrong, which the SIN! will find in SCRATCH_A or _B. -/
theorem blockAt_correct (b i : Int) (hb : b.tmod 16 = 6 → Near b) (hi : (∃ n, i = 16 * n) → Ok (i.tdiv 16)) :
    (∀ n, i = 16 * n → b.tmod 16 = 6 → 0 ≤ n → n < count m b →
      ∃ m', runs prog 2 blockAt ⟨g :: i :: b :: st, m⟩ = .backs g ⟨item m b n :: st, m'⟩ ∧ Same m m') ∧
    (b.tmod 16 ≠ 6 → ∃ m', runs prog 2 blockAt ⟨g :: i :: b :: st, m⟩ = .goes "raise" ⟨11 :: st, m'⟩ ∧ m' A = b) ∧
    (b.tmod 16 = 6 → i.tmod 16 ≠ 0 → ∃ m', runs prog 2 blockAt ⟨g :: i :: b :: st, m⟩ = .goes "raise" ⟨43 :: st, m'⟩ ∧ m' B = i) ∧
    (∀ n, i = 16 * n → b.tmod 16 = 6 → ¬ (0 ≤ n ∧ n < count m b) →
      ∃ m', runs prog 2 blockAt ⟨g :: i :: b :: st, m⟩ = .goes "raise" ⟨171 :: st, m'⟩ ∧ m' B = i) := by
  refine ⟨fun n e t l u => ?_, fun t => ?_, fun t t' => ?_, fun n e t r => ?_⟩
  · subst e; have nb := hb t; have ok := hi ⟨n, rfl⟩; rw [half_eq] at ok
    refine ⟨((m.put .C g).put .B (16 * n)).put .A b, ?_, by same⟩
    have w6 : wrap c64 (b - 6) = b - 6 := wrap_eq (by omega)
    have w4 : wrap c64 (b - 4) = b - 4 := wrap_eq (by omega)
    have w : wrap c64 (b - 4 + n) = b - 4 + n := wrap_eq (by omega)
    have t0 : (16 * n).tmod 16 = 0 := (tag_iff _).mpr ⟨n, rfl⟩
    have p : ¬ 16 * n < 0 := by omega
    unfold count at u
    simp [runs, blockAt, run, put_eq, arith, flag_eq, half_eq, t, t0, p, w6, w4, w, u, item]
  · exact ⟨((m.put .C g).put .B i).put .A b, by simp [runs, blockAt, run, put_eq, arith, flag_eq, t, prog, words, List.lookup], by simp [put_eq]⟩
  · exact ⟨((m.put .C g).put .B i).put .A b, by simp [runs, blockAt, run, put_eq, arith, flag_eq, t, t', prog, words, List.lookup], by simp [put_eq]⟩
  · subst e; have nb := hb t
    refine ⟨((m.put .C g).put .B (16 * n)).put .A b, ?_, by simp [put_eq]⟩
    have w6 : wrap c64 (b - 6) = b - 6 := wrap_eq (by omega)
    have t0 : (16 * n).tmod 16 = 0 := (tag_iff _).mpr ⟨n, rfl⟩
    unfold count at r
    by_cases p : n < 0
    · have p' : 16 * n < 0 := by omega
      simp [runs, blockAt, run, put_eq, arith, flag_eq, t, t0, p', prog, words, List.lookup]
    · have p' : ¬ 16 * n < 0 := by omega
      have u : ¬ n < m (mem (b - 6)) := fun h => r ⟨by omega, h⟩
      simp [runs, blockAt, run, put_eq, arith, flag_eq, half_eq, t, t0, p', w6, u, prog, words, List.lookup]

theorem blockLen_correct (b : Int) :
    (b.tmod 16 = 6 → Near b → Ok (count m b) → ∃ m', runs prog 2 blockLen ⟨g :: b :: st, m⟩ = .backs g ⟨16 * count m b :: st, m'⟩ ∧ Same m m') ∧
    (b.tmod 16 ≠ 6 → ∃ m', runs prog 2 blockLen ⟨g :: b :: st, m⟩ = .goes "raise" ⟨12 :: st, m'⟩ ∧ m' A = b) := by
  refine ⟨fun t nb o => ⟨(m.put .C g).put .A b, ?_, by same⟩, fun t => ⟨(m.put .C g).put .A b, ?_, by simp [put_eq]⟩⟩
  · have w6 : wrap c64 (b - 6) = b - 6 := wrap_eq (by omega)
    unfold count at o ⊢
    have w : wrap c64 (m (mem (b - 6)) * 16) = 16 * m (mem (b - 6)) := by rw [wrap_eq (by omega)]; omega
    simp [runs, blockLen, run, put_eq, arith, flag_eq, t, w6, w]
  · simp [runs, blockLen, run, put_eq, arith, flag_eq, t, prog, words, List.lookup]

/-! ## What may go into a variable -/

/-- A value that a variable gives back as it is: a number, none, a word, a string, a SIN!, or a block that belongs to no call.  Not one of
these are functions, which would be called. -/
def Plain (m : M) (v : Int) : Prop := v.tmod 16 < 6 ∨ v.tmod 16 = 12 ∨ v.tmod 16 = 14 ∨ (v.tmod 16 = 6 ∧ 0 ≤ m (mem (v - 5)))

theorem hold_correct (v : Int) (hv : v.tmod 16 = 6 → Near v) :
    (Plain m v → ∃ m', runs prog 4 hold ⟨g :: v :: st, m⟩ = .backs g ⟨v :: st, m'⟩ ∧ Same m m') ∧
    (¬ Plain m v → ∃ st' m', runs prog 4 hold ⟨g :: v :: st, m⟩ = .goes "leave" ⟨st', m'⟩ ∧ st' = st ∧ m' A = v ∧ m' R.C = g) := by
  have lo : -16 < v.tmod 16 := by have := Int.lt_tmod_of_pos v (show (0 : Int) < 16 by decide); omega
  have hi : v.tmod 16 < 16 := Int.tmod_lt_of_pos v (by decide)
  have w5 : v.tmod 16 = 6 → wrap c64 (v - 5) = v - 5 := fun t => by have := hv t; exact wrap_eq (by omega)
  refine ⟨fun h => ⟨(m.put .C g).put .A v, ?_, by same⟩, fun h => ⟨st, (m.put .C g).put .A v, ?_, rfl, by simp [put_eq], by simp [put_eq]⟩⟩
  · rcases h with h | h | h | ⟨h, k⟩
    · simp [runs, hold, run, put_eq, arith, flag_eq, h]
    · simp [runs, hold, hoYes, hoMore, hoOther, run, put_eq, arith, flag_eq, h, w0, w16, prog, words, List.lookup, show wrap c64 (-2) = -2 by decide]
    · simp [runs, hold, hoYes, hoMore, hoOther, run, put_eq, arith, flag_eq, h, w0, w16, prog, words, List.lookup, show wrap c64 2 = 2 by decide]
    · have k' : ¬ m (mem (v - 5)) < 0 := by omega
      simp [runs, hold, hoYes, hoMore, hoOther, run, put_eq, arith, flag_eq, h, k', w5 h, prog, words, List.lookup]
  · unfold Plain at h
    have h1 : ¬ v.tmod 16 < 6 := fun x => h (.inl x)
    by_cases t : v.tmod 16 = 6
    · have k : m (mem (v - 5)) < 0 := by
        by_cases k : 0 ≤ m (mem (v - 5))
        · exact absurd (.inr (.inr (.inr ⟨t, k⟩))) h
        · omega
      simp [runs, hold, hoYes, hoMore, hoOther, run, put_eq, arith, flag_eq, t, k, w5 t, prog, words, List.lookup]
    · have t1 : v.tmod 16 ≠ 12 := fun x => h (.inr (.inl x))
      have t2 : v.tmod 16 ≠ 14 := fun x => h (.inr (.inr (.inl x)))
      have : v.tmod 16 = 7 ∨ v.tmod 16 = 8 ∨ v.tmod 16 = 9 ∨ v.tmod 16 = 10 ∨ v.tmod 16 = 11 ∨ v.tmod 16 = 13 ∨ v.tmod 16 = 15 := by omega
      have w : ∀ x : Int, -100 < x → x < 100 → wrap c64 x = x := fun x a b => wrap_eq (by omega)
      rcases this with e | e | e | e | e | e | e <;>
        simp [runs, hold, hoYes, hoMore, hoOther, run, put_eq, arith, flag_eq, e, w, prog, words, List.lookup]

/-! ## A masm word of the source -/

/-- Its place is a, it is given its arguments, and ends at an EXIT with the number of its results above them. -/
def wordCall (a : Nat) : List I := [lit a, jsr "run", drop]

theorem wordCall_correct (hp : At P (L "run") runWord) {pc a e : Nat} {args res : List Int} {m2 : M} {k : Int} (h : At P pc (wordCall a)) (he : At P e [exit])
    (hr : 0 < m rp ∧ m rp < 4611686018427387904)
    (hw : Goes P L a ⟨args ++ st, (m.put rp (m rp - 1)).put (mem (m rp - 1)) ((pc + 2 : Nat) : Int)⟩ e ⟨16 * k :: res ++ st, m2⟩)
    (h1 : m2 rp = m rp - 1) (h2 : m2 (mem (m rp - 1)) = ((pc + 2 : Nat) : Int)) :
    Goes P L pc ⟨args ++ st, m⟩ (pc + 3) ⟨res ++ st, m2.put rp (m rp)⟩ := by
  have w : wrap c64 (m rp - 1) = m rp - 1 := wrap_eq (by omega)
  obtain ⟨p1, p2, p3, _⟩ := h
  have s1 := Goes.done (L := L) (s := ⟨args ++ st, m⟩) (t := ⟨(a : Int) :: args ++ st, m⟩) (c := [lit a]) ⟨p1, trivial⟩ rfl
  have s2 := Goes.jsr (L := L) (s := ⟨(a : Int) :: args ++ st, m⟩) (pc := pc + 1) ⟨p2, trivial⟩
  have s3 := Goes.backs (L := L) (s := ⟨((pc + 1 + 1 : Nat) : Int) :: ((a : Int) :: args ++ st), m⟩)
    (t := ⟨args ++ st, (m.put rp (m rp - 1)).put (mem (m rp - 1)) ((pc + 2 : Nat) : Int)⟩) (n := a) hp (by
      have : ((pc + 1 + 1 : Nat) : Int) = ((pc + 2 : Nat) : Int) := rfl
      rw [this]; simp only [runWord, run, arith, w, put_eq, if_true]; simp)
  have s4 := Goes.backs (L := L) (s := ⟨16 * k :: res ++ st, m2⟩) (t := ⟨16 * k :: res ++ st, m2.put rp (m rp)⟩) (n := pc + 2) he
    (by simp only [run, h1, h2]; congr 3; omega)
  have s5 := Goes.done (L := L) (s := ⟨16 * k :: res ++ st, m2.put rp (m rp)⟩) (t := ⟨res ++ st, m2.put rp (m rp)⟩) (pc := pc + 2) (c := [drop]) ⟨p3, trivial⟩ rfl
  exact (((s1.trans s2).trans s3).trans (hw.trans s4)).trans s5

/-! ## Changing a block: the word put! that the tests and many programs have -/

def putWord : List I := [set C, set B, dup, lit 16, op 4, op 1, set A, get C, get A, lit 2, op 0, get B, lit 16, op 3, op 0, store, arity 0]

/-- It changes the value at n, and no other cell but SCRATCH_A to _C. -/
theorem put_correct (b n x : Int) (t : b.tmod 16 = 6) (nb : Near b) (o : Ok n) :
    ∃ m', run putWord ⟨x :: 16 * n :: b :: st, m⟩ = .done ⟨16 * 0 :: st, m'⟩ ∧ item m' b n = x ∧
      ∀ r, r ≠ mem (b - 4 + n) → r ≠ A → r ≠ B → r ≠ C → m' r = m r := by
  have w1 : wrap c64 (b - 6) = b - 6 := wrap_eq (by omega)
  have w2 : wrap c64 (b - 6 + 2) = b - 4 := by rw [wrap_eq (by omega)]; omega
  have w3 : wrap c64 (b - 4 + n) = b - 4 + n := wrap_eq (by omega)
  refine ⟨(((m.put C x).put B (16 * n)).put A (b - 6)).put (mem (b - 4 + n)) x, ?_, ?_, ?_⟩
  · simp [putWord, run, put_eq, arith, half_eq, t, w1, w2, w3]
  · simp [item, put_eq]
  · intro r h1 h2 h3 h4; simp [put_eq, h1, h2, h3, h4]

/-- The program goes on after put! b n x with that done. -/
theorem putCall_correct (hp : At P (L "run") runWord) {pc a : Nat} (h : At P pc (wordCall a)) (ha : At P a (putWord ++ [exit]))
    (hr : 0 < m rp ∧ m rp < 4611686018427387904) (b n x : Int) (t : b.tmod 16 = 6) (nb : Near b) (o : Ok n) (apart : b - 4 + n ≠ m rp - 1) :
    ∃ m', Goes P L pc ⟨x :: 16 * n :: b :: st, m⟩ (pc + 3) ⟨st, m'⟩ ∧ item m' b n = x ∧
      ∀ r, r ≠ mem (b - 4 + n) → r ≠ mem (m rp - 1) → r ≠ A → r ≠ B → r ≠ C → m' r = m r := by
  rw [At.append] at ha
  obtain ⟨m2, r, k1, k2⟩ := put_correct ((m.put rp (m rp - 1)).put (mem (m rp - 1)) ((pc + 2 : Nat) : Int)) st b n x t nb o
  have ne : mem (m rp - 1) ≠ mem (b - 4 + n) := fun h => apart (by injection h with h; exact h.symm)
  have c := wordCall_correct (L := L) m st (args := [x, 16 * n, b]) (res := []) hp h ha.2 hr (Goes.done ha.1 r)
    (by rw [k2 rp (by simp) (by simp) (by simp) (by simp)]; simp [put_eq])
    (by rw [k2 _ ne (by simp) (by simp) (by simp)]; simp [put_eq])
  refine ⟨m2.put rp (m rp), c, by simpa [item, put_eq] using k1, fun r h1 h2 h3 h4 h5 => ?_⟩
  by_cases q : r = rp
  · subst q; simp [put_eq]
  · simp [put_eq, q]; rw [k2 r h1 h3 h4 h5]; simp [put_eq, q, h2]

/-- After it, block-at of the same block, whatever name it had there, gives what was put; at another place, or of a block whose values are
elsewhere, what it gave before. -/
theorem put_then_at {m' : M} (b n x : Int) (h1 : item m' b n = x)
    (h2 : ∀ r, r ≠ mem (b - 4 + n) → r ≠ mem (m rp - 1) → r ≠ A → r ≠ B → r ≠ C → m' r = m r)
    (c j : Int) (t : c.tmod 16 = 6) (nc : Near c) (o : Ok j) (l : 0 ≤ j) (u : j < count m c)
    (e1 : c - 6 ≠ b - 4 + n) (e2 : c - 6 ≠ m rp - 1) (e3 : c - 4 + j ≠ m rp - 1) :
    ∃ m'', runs prog 2 blockAt ⟨g :: 16 * j :: c :: st, m'⟩ = .backs g ⟨(if c - 4 + j = b - 4 + n then x else item m c j) :: st, m''⟩ ∧ Same m' m'' := by
  have cnt : count m' c = count m c := h2 _ (fun h => e1 (by injection h)) (fun h => e2 (by injection h)) (by simp) (by simp) (by simp)
  obtain ⟨m'', r, s⟩ := (blockAt_correct m' st g c (16 * j) (fun _ => nc) (fun _ => by rw [half_eq]; exact o)).1 j rfl t l (by rw [cnt]; exact u)
  refine ⟨m'', ?_, s⟩; rw [r]; congr 3
  split
  · rename_i e; rw [← h1]; unfold item; rw [e]
  · rename_i e; exact h2 _ (fun h => e (by injection h)) (fun h => e3 (by injection h)) (by simp) (by simp) (by simp)

end Glon

#print axioms Glon.blockAt_correct
#print axioms Glon.blockLen_correct
#print axioms Glon.hold_correct
#print axioms Glon.wordCall_correct
#print axioms Glon.put_correct
#print axioms Glon.putCall_correct
#print axioms Glon.put_then_at
