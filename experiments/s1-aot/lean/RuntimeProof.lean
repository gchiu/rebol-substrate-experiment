/-
RuntimeProof.lean - the runtime of Runtime.lean is right: whatever blocks there are, and whatever a
program does to its own code, s1_run does what frozen S1 does.  The statements are at the end:
`s1_run_correct` and `s1_run_complete`.
-/
import Runtime
import BlocksProof
open S1
namespace Aot
variable {c : Cfg}

/-! ## The tables

Block `n` is `bl[n - 1]`.  It is alive if `native` has `n` at its address. -/

def Live (bl : List Blk) (t : Tab) (n : Nat) (b : Blk) : Prop := 1 ≤ n ∧ bl[n - 1]? = some b ∧ t.native b.at_ = n

/-- The cells of `b` are in `m`, but for those in `D`. -/
def Holds (m : Int → Int) (D : Int → Prop) (b : Blk) : Prop :=
  ∀ (i : Nat) v, b.cells[i]? = some v → m (b.at_ + i) = v ∨ D (b.at_ + i)

/-- How many live blocks, from the `n`th, have cell `a`. -/
def cnt (nat : Int → Nat) (a : Int) : Nat → List Blk → Nat
  | _, [] => 0
  | n, b :: r => (if nat b.at_ = n ∧ b.has a then 1 else 0) + cnt nat a (n + 1) r

structure Table (bl : List Blk) (t : Tab) : Prop where
  points : ∀ a, t.native a ≠ 0 → ∃ b, bl[t.native a - 1]? = some b ∧ b.at_ = a
  count : ∀ a, cnt t.native a 1 bl ≤ t.covered a
  seen : ∀ n b, Live bl t n b → Holds t.seen (fun _ => False) b

/-- Every live block has the cells it was made from.  `D`: cells still to be looked at. -/
def Alive (bl : List Blk) (t : Tab) (m : Int → Int) (D : Int → Prop) : Prop := ∀ n b, Live bl t n b → Holds m D b

theorem cnt_mono {nat nat' : Int → Nat} {a : Int} (l : List Blk) (n : Nat) (h : ∀ x k, n ≤ k → nat' x = k → nat x = k) :
    cnt nat' a n l ≤ cnt nat a n l := by
  induction l generalizing n with
  | nil => exact Nat.le_refl _
  | cons b r ih =>
    have := ih (n + 1) (fun x k hk => h x k (by omega))
    unfold cnt
    by_cases h1 : nat' b.at_ = n ∧ b.has a
    · rw [if_pos h1, if_pos ⟨h _ _ (Nat.le_refl _) h1.1, h1.2⟩]; omega
    · rw [if_neg h1]; omega

theorem cnt_add {nat : Int → Nat} {a : Int} {b : Blk} {n : Nat} (l : List Blk) (k : Nat) (hk : k ≤ n) (hb : l[n - k]? = some b) :
    cnt (fun x => if x = b.at_ then n else nat x) a k l ≤ cnt nat a k l + if b.has a then 1 else 0 := by
  induction l generalizing k with
  | nil => simp at hb
  | cons d r ih =>
    unfold cnt
    by_cases e : k = n
    · subst e
      simp at hb; subst hb
      have := cnt_mono (nat := nat) (nat' := fun x => if x = d.at_ then k else nat x) (a := a) r (k + 1)
        (by intro x j hj hx; split at hx <;> omega)
      simp only [if_true, true_and]
      split <;> split <;> omega
    · have hb' : r[n - (k + 1)]? = some b := by
        have : n - k = (n - (k + 1)) + 1 := by omega
        rw [this] at hb; simpa using hb
      have := ih (k + 1) (by omega) hb'
      have hd : (if (if d.at_ = b.at_ then n else nat d.at_) = k ∧ d.has a then 1 else 0) ≤ (if nat d.at_ = k ∧ d.has a then 1 else 0) := by
        by_cases h1 : d.at_ = b.at_
        · rw [if_pos h1, if_neg (by omega)]; exact Nat.zero_le _
        · rw [if_neg h1]; exact Nat.le_refl _
      omega

theorem cnt_drop {nat : Int → Nat} {a : Int} {b : Blk} {n : Nat} (l : List Blk) (k : Nat) (hk : k ≤ n) (h1 : 1 ≤ k) (hb : l[n - k]? = some b)
    (hn : nat b.at_ = n) : cnt (fun x => if x = b.at_ then 0 else nat x) a k l + (if b.has a then 1 else 0) ≤ cnt nat a k l := by
  induction l generalizing k with
  | nil => simp at hb
  | cons d r ih =>
    unfold cnt
    by_cases e : k = n
    · subst e
      simp at hb; subst hb
      have := cnt_mono (nat := nat) (nat' := fun x => if x = d.at_ then 0 else nat x) (a := a) r (k + 1)
        (by intro x j hj hx; split at hx <;> omega)
      simp only [if_true, hn, true_and]
      rw [if_neg (by omega)]; omega
    · have hb' : r[n - (k + 1)]? = some b := by
        have : n - k = (n - (k + 1)) + 1 := by omega
        rw [this] at hb; simpa using hb
      have := ih (k + 1) (by omega) (by omega) hb'
      have hd : (if (if d.at_ = b.at_ then 0 else nat d.at_) = k ∧ d.has a then 1 else 0) ≤ (if nat d.at_ = k ∧ d.has a then 1 else 0) := by
        by_cases h2 : d.at_ = b.at_
        · rw [if_pos h2, if_neg (by omega)]; exact Nat.zero_le _
        · rw [if_neg h2]; exact Nat.le_refl _
      omega

theorem cnt_live {nat : Int → Nat} {a : Int} {b : Blk} {n : Nat} (l : List Blk) (k : Nat) (hk : k ≤ n) (hb : l[n - k]? = some b)
    (hn : nat b.at_ = n) (ha : b.has a) : 1 ≤ cnt nat a k l := by
  induction l generalizing k with
  | nil => simp at hb
  | cons d r ih =>
    unfold cnt
    by_cases e : k = n
    · subst e; simp at hb; subst hb; rw [if_pos ⟨hn, ha⟩]; omega
    · have hb' : r[n - (k + 1)]? = some b := by
        have : n - k = (n - (k + 1)) + 1 := by omega
        rw [this] at hb; simpa using hb
      have := ih (k + 1) (by omega) hb'
      omega

theorem same_iff (m : Int → Int) (a : Int) (l : List Int) : same m a l = true ↔ ∀ (i : Nat) v, l[i]? = some v → m (a + i) = v := by
  induction l generalizing a with
  | nil => simp [same]
  | cons x r ih =>
    simp only [same, Bool.and_eq_true, beq_iff_eq, ih]
    constructor
    · rintro ⟨h0, h⟩ i v hv
      cases i with
      | zero => simp at hv; subst hv; simpa using h0
      | succ i => have := h i v (by simpa using hv); rw [← this]; congr 1; push_cast; omega
    · intro h
      refine ⟨by simpa using h 0 x rfl, fun i v hv => ?_⟩
      have := h (i + 1) v (by simpa using hv); rw [← this]; congr 1; push_cast; omega

/-- look_again() -/
theorem lookFrom_ok {bl : List Blk} {m : Int → Int} (l : List Blk) (n : Nat) (t : Tab) (hn : 1 ≤ n) (hl : ∀ i : Nat, l[i]? = bl[n - 1 + i]?)
    (T : Table bl t) (A : Alive bl t m fun _ => False) (hs : t.seen = m) :
    Table bl (lookFrom m n l t) ∧ Alive bl (lookFrom m n l t) m (fun _ => False) := by
  induction l generalizing n t with
  | nil => exact ⟨T, A⟩
  | cons b r ih =>
    have hb : bl[n - 1]? = some b := by have := hl 0; simpa using this.symm
    have hr : ∀ i : Nat, r[i]? = bl[n + 1 - 1 + i]? := by
      intro i; have := hl (i + 1); simp only [List.getElem?_cons_succ] at this; rw [this]; congr 1; omega
    unfold lookFrom
    by_cases h : same m b.at_ b.cells = true
    · rw [if_pos h]
      have hm := (same_iff m b.at_ b.cells).mp h
      have key : ∀ k d, Live bl (t.add n b) k d → (d = b) ∨ Live bl t k d := by
        rintro k d ⟨h1, h2, h3⟩
        simp only [Tab.add] at h3
        by_cases e : d.at_ = b.at_
        · rw [if_pos e] at h3; subst h3; left; rw [hb] at h2; exact (Option.some.inj h2).symm
        · rw [if_neg e] at h3; exact .inr ⟨h1, h2, h3⟩
      refine ih (n + 1) _ (by omega) hr ⟨?_, ?_, ?_⟩ ?_ hs
      · intro a ha
        simp only [Tab.add] at ha ⊢
        by_cases e : a = b.at_
        · rw [if_pos e]; exact ⟨b, hb, e.symm⟩
        · rw [if_neg e] at ha ⊢; exact T.points a ha
      · intro a
        have h1 := cnt_add (nat := t.native) (a := a) (n := n) bl 1 hn hb
        have h2 := T.count a
        simp only [Tab.add]
        split
        · rw [if_pos ‹_›] at h1; omega
        · rw [if_neg ‹_›] at h1; omega
      · intro k d hd
        rcases key k d hd with rfl | hd
        · intro i v hv; left; show t.seen _ = v; rw [hs]; exact hm i v hv
        · exact T.seen k d hd
      · intro k d hd
        rcases key k d hd with rfl | hd
        · intro i v hv; exact .inl (hm i v hv)
        · exact A k d hd
    · rw [if_neg h]; exact ih (n + 1) t (by omega) hr T A hs

theorem look_ok (bl : List Blk) (m : Int → Int) : Table bl (look bl m) ∧ Alive bl (look bl m) m (fun _ => False) := by
  have none : ∀ k d, ¬ Live bl ⟨fun _ => 0, fun _ => 0, m⟩ k d := by rintro k d ⟨h1, -, h3⟩; simp only at h3; omega
  have zero : ∀ (l : List Blk) (a : Int) (n : Nat), 1 ≤ n → cnt (fun _ => 0) a n l = 0 := by
    intro l a
    induction l with
    | nil => intros; rfl
    | cons b r ih => intro n hn; unfold cnt; rw [if_neg (by omega), ih (n + 1) (by omega)]
  refine lookFrom_ok bl 1 _ (Nat.le_refl _) (by intro i; congr 1; omega) ⟨by intro a h; exact absurd rfl h, ?_, ?_⟩ ?_ rfl
  · intro a; rw [zero bl a 1 (Nat.le_refl _)]; exact Nat.le_refl _
  · intro k d h; exact absurd h (none k d)
  · intro k d h; exact absurd h (none k d)

/-- Blocks only die: what was alive after is alive before. -/
def Fewer (bl : List Blk) (t' t : Tab) : Prop := (∀ n b, Live bl t' n b → Live bl t n b) ∧ t'.seen = t.seen

theorem drop_ok_ {bl : List Blk} {t : Tab} {n : Nat} {b : Blk} (T : Table bl t) (h : Live bl t n b) : Table bl (t.drop b) ∧ Fewer bl (t.drop b) t := by
  obtain ⟨h1, h2, h3⟩ := h
  have F : Fewer bl (t.drop b) t := by
    refine ⟨?_, rfl⟩
    rintro k d ⟨k1, k2, k3⟩
    simp only [Tab.drop] at k3
    split at k3
    · omega
    · exact ⟨k1, k2, k3⟩
  refine ⟨⟨?_, ?_, fun k d hd => T.seen k d (F.1 k d hd)⟩, F⟩
  · intro a ha
    simp only [Tab.drop] at ha ⊢
    by_cases e : a = b.at_
    · rw [if_pos e] at ha; exact absurd rfl ha
    · rw [if_neg e] at ha ⊢; exact T.points a ha
  · intro a
    have h4 := cnt_drop (nat := t.native) (a := a) (n := n) bl 1 h1 (Nat.le_refl _) h2 h3
    have h5 := T.count a
    simp only [Tab.drop]
    split
    · rw [if_pos ‹_›] at h4; omega
    · rw [if_neg ‹_›] at h4; omega

/-- wrote(a) -/
theorem wroteFrom_ok {bl : List Blk} {m : Int → Int} {a : Int} (l : List Blk) (n : Nat) (t : Tab) (hn : 1 ≤ n) (hl : ∀ i : Nat, l[i]? = bl[n - 1 + i]?)
    (T : Table bl t) :
    Table bl (wroteFrom m a n l t) ∧ Fewer bl (wroteFrom m a n l t) t ∧
      ∀ k b, n ≤ k → Live bl (wroteFrom m a n l t) k b → b.has a → b.cells[(a - b.at_).toNat]? = some (m a) := by
  induction l generalizing n t with
  | nil =>
    refine ⟨T, ⟨fun _ _ h => h, rfl⟩, ?_⟩
    rintro k b hk ⟨-, h2, -⟩ -
    have := hl (k - n)
    rw [show n - 1 + (k - n) = k - 1 by omega, h2] at this; simp at this
  | cons b r ih =>
    have hb : bl[n - 1]? = some b := by have := hl 0; simpa using this.symm
    have hr : ∀ i : Nat, r[i]? = bl[n + 1 - 1 + i]? := by
      intro i; have := hl (i + 1); simp only [List.getElem?_cons_succ] at this; rw [this]; congr 1; omega
    have go (t1 : Tab) (T1 : Table bl t1) (F1 : Fewer bl t1 t) (hd : Live bl t1 n b → b.has a → b.cells[(a - b.at_).toNat]? = some (m a)) :
        Table bl (wroteFrom m a (n + 1) r t1) ∧ Fewer bl (wroteFrom m a (n + 1) r t1) t ∧
          ∀ k b, n ≤ k → Live bl (wroteFrom m a (n + 1) r t1) k b → b.has a → b.cells[(a - b.at_).toNat]? = some (m a) := by
      obtain ⟨T2, F2, h2⟩ := ih (n + 1) t1 (by omega) hr T1
      refine ⟨T2, ⟨fun k d h => F1.1 k d (F2.1 k d h), F2.2.trans F1.2⟩, ?_⟩
      intro k d hk hL ha
      by_cases e : k = n
      · subst e
        have := hL.2.1; rw [hb] at this; cases this
        exact hd (F2.1 k b hL) ha
      · exact h2 k d (by omega) hL ha
    unfold wroteFrom
    by_cases h1 : ¬ b.has a ∨ t.native b.at_ ≠ n
    · rw [if_pos h1]
      refine go t T ⟨fun _ _ h => h, rfl⟩ ?_
      rintro ⟨-, -, h3⟩ ha
      rcases h1 with h1 | h1
      · exact absurd ha h1
      · exact absurd h3 h1
    · rw [if_neg h1]
      by_cases h2 : b.cells[(a - b.at_).toNat]? = some (m a)
      · rw [if_pos h2]; exact go t T ⟨fun _ _ h => h, rfl⟩ (fun _ _ => h2)
      · rw [if_neg h2]
        have hL : Live bl t n b := ⟨hn, hb, by by_cases e : t.native b.at_ = n; exact e; exact absurd (.inr e) h1⟩
        obtain ⟨T1, F1⟩ := drop_ok_ T hL
        refine go _ T1 F1 ?_
        rintro ⟨-, -, h3⟩ -
        simp only [Tab.drop, if_true] at h3; omega

/-- The blocks lie in the code region, and none is empty. -/
def InCode (bl : List Blk) (CE : Int) : Prop := ∀ (n : Nat) b, bl[n]? = some b → 256 ≤ b.at_ ∧ b.stop ≤ CE ∧ b.cells ≠ []

theorem wrote_ok {bl : List Blk} {CE : Int} {m : Int → Int} {D : Int → Prop} (a : Int) {t : Tab} (W : InCode bl CE)
    (T : Table bl t) (A : Alive bl t m D) :
    Table bl (wrote bl CE m a t) ∧ Alive bl (wrote bl CE m a t) m (fun x => D x ∧ x ≠ a) := by
  have done (t' : Tab) (F : Fewer bl t' t) (h : ∀ k b, Live bl t' k b → b.has a → b.cells[(a - b.at_).toNat]? = some (m a)) :
      Alive bl t' m (fun x => D x ∧ x ≠ a) := by
    intro k b hL i v hv
    by_cases e : b.at_ + i = a
    · left
      have hi : i < b.cells.length := by
        rcases Nat.lt_or_ge i b.cells.length with h | h
        · exact h
        · rw [List.getElem?_eq_none h] at hv; cases hv
      have := h k b hL ⟨by omega, show a < b.at_ + b.cells.length by omega⟩
      rw [show (a - b.at_).toNat = i by omega, hv] at this
      rw [e]; exact (Option.some.inj this).symm
    · rcases A k b (F.1 k b hL) i v hv with h | h
      · exact .inl h
      · exact .inr ⟨h, e⟩
  unfold wrote
  split
  · rename_i h
    refine ⟨T, done t ⟨fun _ _ h => h, rfl⟩ ?_⟩
    intro k b hL ha
    exfalso
    obtain ⟨w1, w2, -⟩ := W _ b hL.2.1
    obtain ⟨a1, a2⟩ := ha
    rcases h with h | h
    · exact h ⟨by omega, by omega⟩
    · have h1 := cnt_live (nat := t.native) (a := a) bl 1 hL.1 hL.2.1 hL.2.2 ⟨a1, a2⟩
      have h2 := T.count a
      omega
  · obtain ⟨T1, F1, h1⟩ := wroteFrom_ok (m := m) (a := a) bl 1 t (Nat.le_refl _) (by intro i; congr 1; omega) T
    exact ⟨T1, done _ F1 (fun k b hL => h1 k b hL.1 hL)⟩

theorem Alive.all {bl : List Blk} {CE : Int} {t : Tab} {m : Int → Int} {D : Int → Prop} (W : InCode bl CE) (A : Alive bl t m D)
    (h : ∀ x, 256 ≤ x → x < CE → ¬ D x) : Alive bl t m (fun _ => False) := by
  intro k b hL i v hv
  rcases A k b hL i v hv with h1 | h1
  · exact .inl h1
  · obtain ⟨w1, w2, -⟩ := W _ b hL.2.1
    have hi : i < b.cells.length := by
      rcases Nat.lt_or_ge i b.cells.length with h | h
      · exact h
      · rw [List.getElem?_eq_none h] at hv; cases hv
    simp only [Blk.stop] at w2
    exact absurd h1 (h _ (by omega) (by omega))

/-- Memory that is the same in the code region, but for `D`. -/
theorem Alive.moved {bl : List Blk} {CE : Int} {t : Tab} {m m' : Int → Int} {D : Int → Prop} (W : InCode bl CE) (A : Alive bl t m fun _ => False)
    (h : ∀ x, 256 ≤ x → x < CE → m' x = m x ∨ D x) : Alive bl t m' D := by
  intro k b hL i v hv
  obtain ⟨w1, w2, -⟩ := W _ b hL.2.1
  have hi : i < b.cells.length := by
    rcases Nat.lt_or_ge i b.cells.length with h | h
    · exact h
    · rw [List.getElem?_eq_none h] at hv; cases hv
  simp only [Blk.stop] at w2
  rcases A k b hL i v hv with h1 | h1
  · rcases h _ (show 256 ≤ b.at_ + i by omega) (by omega) with h2 | h2
    · exact .inl (h2.trans h1)
    · exact .inr h2
  · exact absurd h1 id

/-- The comparison at the start of s1_run. -/
theorem begin_ok {bl : List Blk} {CE : Int} {m : Int → Int} {t : Tab} (W : InCode bl CE) (T : Table bl t) :
    Table bl (begin_ bl CE m t) ∧ Alive bl (begin_ bl CE m t) m (fun _ => False) := by
  unfold begin_
  split
  · rename_i h
    refine ⟨T, Alive.moved W (m := t.seen) (fun k b hL => T.seen k b hL) ?_⟩
    intro x h1 h2
    left
    have := (same_iff _ _ _).mp h (x - 256).toNat 0 (by rw [List.getElem?_replicate, if_pos (by omega)])
    rw [show (256 : Int) + ((x - 256).toNat : Nat) = x by omega] at this
    omega
  · exact look_ok bl m

/-! ## What a frozen turn may write

With the stack inside M and above the registers: the cell a store goes to, and the three around SP. -/

theorem wr_ne (s : Mem c) {a b : Int} (v : Int) (h : b ≠ a) : (s.wr a v).rd b = s.rd b := Mem.rd_wr_ne _ _ h

theorem pop_inv {s s' : Mem c} {v : Int} (h : S1.pop s = .ok (v, s')) :
    v = s.rd (s.rd 1) ∧ s' = s.wr 1 (s.rd 1 + 1) ∧ c.inMem (s.rd 1) := by
  unfold S1.pop at h; simp only at h
  split at h
  · cases h
  · split at h
    · cases h; exact ⟨rfl, rfl, ‹_›⟩
    · cases h

theorem push_inv {s s' : Mem c} {v : Int} (h : S1.push s v = .ok s') : s' = (s.wr 1 (s.rd 1 - 1)).wr (s.rd 1 - 1) v := by
  unfold S1.push at h; simp only at h
  split at h
  · cases h
  · split at h
    · cases h; rfl
    · cases h

theorem operand_inv {s s' : Mem c} {v : Int} (h : operand s = .ok (v, s')) : s' = s.wr 0 (s.rd 0 + 1) := by
  unfold operand at h; simp only at h
  split at h
  · cases h; rfl
  · cases h

theorem bind_ok {ε α β : Type _} {x : Except ε α} {f : α → Except ε β} {b : β} (h : (x >>= f) = .ok b) : ∃ a, x = .ok a ∧ f a = .ok b := by
  cases x with
  | error => cases h
  | ok a => exact ⟨a, rfl, h⟩
theorem map_ok {ε α β : Type _} {x : Except ε α} {f : α → β} {b : β} (h : (f <$> x) = .ok b) : ∃ a, x = .ok a ∧ f a = b := by
  cases x with
  | error => cases h
  | ok a => cases h; exact ⟨a, rfl, rfl⟩

theorem sp_wr (s : Mem c) (v : Int) : (s.wr 1 v).rd 1 = v := by
  have := c.hR
  rw [rd_wr _ _ _ _ (by omega), if_pos rfl]

theorem binop_inv {s s' : Mem c} {f : Int → Int → Except Fault Int} (h : binop s f = .ok s') {x : Int} (h1 : x ≠ 1) (h2 : x ≠ s.rd 1 + 1) :
    s'.rd x = s.rd x := by
  unfold binop at h
  obtain ⟨⟨b, s1⟩, e1, h⟩ := bind_ok h
  obtain ⟨⟨a, s2⟩, e2, h⟩ := bind_ok h
  obtain ⟨r, -, h⟩ := bind_ok h
  obtain ⟨-, rfl, -⟩ := pop_inv e1
  obtain ⟨-, rfl, -⟩ := pop_inv e2
  have := push_inv h; subst this
  simp only [sp_wr]
  rw [wr_ne _ _ (by omega), wr_ne _ _ h1, wr_ne _ _ h1, wr_ne _ _ h1]

/-- `x` is a cell that the instruction does not write. -/
theorem host_inv {id : Int} {s s' : Mem c} {o : Outcome c} (h : host id s = .ok o) (ho : after o = some s') {x : Int} (h4 : 4 ≤ x)
    (h1 : x ≠ s.rd 1) (h2 : x ≠ s.rd 1 + 1) : s'.rd x = s.rd x := by
  have two {f : Int → Int → Except Fault Int} (h : (fun s => Outcome.next s none) <$> binop s f = .ok o) : s'.rd x = s.rd x := by
    obtain ⟨t, h', rfl⟩ := map_ok h
    cases ho
    exact binop_inv h' (by omega) h2
  unfold host at h
  by_cases i0 : id = 0
  · rw [if_pos i0] at h
    exact two h
  rw [if_neg i0] at h
  by_cases i1 : id = 1
  · rw [if_pos i1] at h
    exact two h
  rw [if_neg i1] at h
  by_cases i2 : id = 2
  · rw [if_pos i2] at h
    exact two h
  rw [if_neg i2] at h
  by_cases i3 : id = 3
  · rw [if_pos i3] at h
    exact two h
  rw [if_neg i3] at h
  by_cases i4 : id = 4
  · rw [if_pos i4] at h
    exact two h
  rw [if_neg i4] at h
  by_cases i5 : id = 5
  · rw [if_pos i5] at h
    obtain ⟨⟨v, s1⟩, e1, h⟩ := bind_ok h
    obtain ⟨r, -, h⟩ := bind_ok h
    obtain ⟨s2, e2, h⟩ := bind_ok h
    obtain ⟨-, rfl, -⟩ := pop_inv e1
    have := push_inv e2; subst this
    cases h; cases ho
    simp only [sp_wr]
    rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega), wr_ne _ _ (by omega)]
  rw [if_neg i5] at h
  by_cases i6 : id = 6
  · rw [if_pos i6] at h
    exact two h
  rw [if_neg i6] at h
  by_cases i7 : id = 7
  · rw [if_pos i7] at h
    exact two h
  rw [if_neg i7] at h
  by_cases i8 : id = 8
  · rw [if_pos i8] at h
    exact two h
  rw [if_neg i8] at h
  by_cases i9 : id = 9
  · rw [if_pos i9] at h
    exact two h
  rw [if_neg i9] at h
  by_cases i10 : id = 10
  · rw [if_pos i10] at h
    exact two h
  rw [if_neg i10] at h
  by_cases i11 : id = 11
  · rw [if_pos i11] at h
    exact two h
  rw [if_neg i11] at h
  by_cases i12 : id = 12
  · rw [if_pos i12] at h
    obtain ⟨⟨v, s1⟩, e1, h⟩ := bind_ok h
    obtain ⟨r, -, h⟩ := bind_ok h
    obtain ⟨s2, e2, h⟩ := bind_ok h
    obtain ⟨-, rfl, -⟩ := pop_inv e1
    have := push_inv e2; subst this
    cases h; cases ho
    have e : ((s.wr 1 (s.rd 1 + 1)).wr 3 r).rd 1 = s.rd 1 + 1 := by rw [wr_ne _ _ (by decide), sp_wr]
    simp only [e]
    rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega), wr_ne _ _ (by omega), wr_ne _ _ (by omega)]
  rw [if_neg i12] at h
  by_cases i13 : id = 13
  · rw [if_pos i13] at h
    obtain ⟨⟨v, s1⟩, e1, h⟩ := bind_ok h
    obtain ⟨-, rfl, -⟩ := pop_inv e1
    cases h; cases ho
    exact wr_ne _ _ (by omega)
  rw [if_neg i13] at h
  by_cases i14 : id = 14
  · rw [if_pos i14] at h
    obtain ⟨⟨v, s1⟩, e1, h⟩ := bind_ok h
    obtain ⟨-, rfl, -⟩ := pop_inv e1
    cases h; cases ho
    exact wr_ne _ _ (by omega)
  rw [if_neg i14] at h
  by_cases i15 : id = 15
  · rw [if_pos i15] at h
    simp only at h
    split at h
    · cases h; cases ho; rfl
    · cases h
  rw [if_neg i15] at h
  cases h

/-- The cells careful() looks at. -/
def Touched (a sp x : Int) : Prop := x = a ∨ x = sp - 1 ∨ x = sp ∨ x = sp + 1

theorem exec1_inv {op : Int} {s s' : Mem c} {o : Outcome c} (h : exec1 op s = .ok o) (ho : after o = some s') {x : Int} (h4 : 4 ≤ x)
    (_ : 4 ≤ s.rd 1) (ht : ¬ Touched (s.rd (s.rd 1)) (s.rd 1) x) : s'.rd x = s.rd x := by
  simp only [Touched, not_or] at ht
  obtain ⟨t1, t2, t3, t4⟩ := ht
  unfold exec1 at h
  repeat' (split at h)
  · obtain ⟨⟨v, s1⟩, e1, h⟩ := bind_ok h
    have := operand_inv e1; subst this
    simp only at h
    split at h
    · cases h
    · obtain ⟨s2, e2, h⟩ := bind_ok h
      have := push_inv e2; subst this
      cases h; cases ho
      simp only [wr_ne (c := c) (a := 0) (b := 1) _ _ (by decide)]
      rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega), wr_ne _ _ (by omega)]
  · simp only at h
    split at h
    · cases h
    · obtain ⟨s2, e2, h⟩ := bind_ok h
      have := push_inv e2; subst this
      cases h; cases ho
      rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega)]
  · obtain ⟨v, -, h⟩ := bind_ok h
    cases h; cases ho
    exact wr_ne _ _ (by omega)
  · obtain ⟨⟨a, s1⟩, e1, h⟩ := bind_ok h
    obtain ⟨-, rfl, -⟩ := pop_inv e1
    simp only at h
    split at h
    · cases h
    · obtain ⟨s2, e2, h⟩ := bind_ok h
      have := push_inv e2; subst this
      cases h; cases ho
      simp only [sp_wr]
      rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega), wr_ne _ _ (by omega)]
  · obtain ⟨⟨a, s1⟩, e1, h⟩ := bind_ok h
    obtain ⟨⟨v, s2⟩, e2, h⟩ := bind_ok h
    obtain ⟨rfl, rfl, -⟩ := pop_inv e1
    obtain ⟨-, rfl, -⟩ := pop_inv e2
    simp only at h
    split at h
    · cases h
    · cases h; cases ho
      rw [wr_ne _ _ t1, wr_ne _ _ (by omega), wr_ne _ _ (by omega)]
  · obtain ⟨⟨f, s1⟩, e1, h⟩ := bind_ok h
    obtain ⟨⟨t, s2⟩, e2, h⟩ := bind_ok h
    obtain ⟨-, rfl, -⟩ := pop_inv e1
    have := operand_inv e2; subst this
    cases h; cases ho
    split
    · rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega), wr_ne _ _ (by omega)]
    · rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega)]
  · obtain ⟨⟨id, s1⟩, e1, h⟩ := bind_ok h
    have := operand_inv e1; subst this
    have e : (s.wr 0 (s.rd 0 + 1)).rd 1 = s.rd 1 := wr_ne _ _ (by decide)
    rw [host_inv h ho h4 (by rw [e]; exact t3) (by rw [e]; exact t4), wr_ne _ _ (by omega)]
  · cases h; cases ho; rfl
  · cases h

theorem step_inv {s s' : Mem c} (ho : after (step s) = some s') {x : Int} (h4 : 4 ≤ x)
    (hs : 4 ≤ s.rd 1) (ht : ¬ Touched (s.rd (s.rd 1)) (s.rd 1) x) : s'.rd x = s.rd x := by
  have e (v : Int) : (s.wr 0 v).rd 1 = s.rd 1 := wr_ne _ _ (by decide)
  have e' (v : Int) : (s.wr 0 v).rd (s.rd 1) = s.rd (s.rd 1) := wr_ne _ _ (by omega)
  unfold step at ho; simp only at ho
  split at ho
  · cases ho
  · split at ho
    · cases ho
    · split at ho
      · split at ho
        · rename_i h
          rw [exec1_inv h ho h4 (by rw [e]; exact hs) (by rw [e, e']; exact ht), wr_ne _ _ (by omega)]
        · cases ho
      · cases ho; exact wr_ne _ _ (by omega)

theorem wrapStep_inv {s s' : Mem c} (ho : after (wrapStep s) = some s') {x : Int} (h4 : 4 ≤ x)
    (_ : 4 ≤ s.rd 1) (ht : ¬ Touched (s.rd (s.rd 1)) (s.rd 1) x) : s'.rd x = s.rd x := by
  simp only [Touched, not_or] at ht
  obtain ⟨t1, t2, t3, t4⟩ := ht
  have hsp : ((s.wr 0 (s.rd 0 + 1)).wr 0 (s.rd 0 + 2)).rd 1 = s.rd 1 := by rw [wr_ne _ _ (by decide), wr_ne _ _ (by decide)]
  have hx : ((s.wr 0 (s.rd 0 + 1)).wr 0 (s.rd 0 + 2)).rd x = s.rd x := by rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega)]
  unfold wrapStep at ho; simp only at ho
  by_cases h2 : s.rd (s.rd 0) = 2
  · rw [if_pos h2] at ho; cases ho; rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega)]
  rw [if_neg h2] at ho
  generalize (s.wr 0 (s.rd 0 + 1)).wr 0 (s.rd 0 + 2) = s1 at *
  have two {f : Int → Int → Except Fault Int} {o : Outcome c} (h : (fun s => Outcome.next s none) <$> binop s1 f = .ok o)
      (ho : after o = some s') : s'.rd x = s.rd x := by
    obtain ⟨t, h', rfl⟩ := map_ok h
    cases ho
    rw [binop_inv h' (by omega) (by omega), hx]
  split at ho
  · rename_i o h
    repeat' (split at h)
    all_goals first
      | exact two h ho
      | cases h
      | skip
    · obtain ⟨⟨v, s2⟩, e1, h⟩ := bind_ok h
      obtain ⟨s3, e2, h⟩ := bind_ok h
      obtain ⟨-, rfl, -⟩ := pop_inv e1
      have := push_inv e2; subst this
      cases h; cases ho
      simp only [sp_wr]
      rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega), wr_ne _ _ (by omega), hx]
    · obtain ⟨⟨v, s2⟩, e1, h⟩ := bind_ok h
      obtain ⟨s3, e2, h⟩ := bind_ok h
      obtain ⟨-, rfl, -⟩ := pop_inv e1
      have := push_inv e2; subst this
      cases h; cases ho
      have e (r : Int) : ((s1.wr 1 (s1.rd 1 + 1)).wr 3 r).rd 1 = s1.rd 1 + 1 := by rw [wr_ne _ _ (by decide), sp_wr]
      simp only [e]
      rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega), wr_ne _ _ (by omega), wr_ne _ _ (by omega), hx]
  · cases ho

theorem fstep_inv {s s' : Mem c} (ho : after (fstep s) = some s') {x : Int} (h4 : 4 ≤ x)
    (hs : 4 ≤ s.rd 1) (ht : ¬ Touched (s.rd (s.rd 1)) (s.rd 1) x) : s'.rd x = s.rd x := by
  unfold fstep at ho
  split at ho
  · cases ho; exact wr_ne _ _ (by omega)
  · unfold wstep at ho
    split at ho
    · exact wrapStep_inv ho h4 hs ht
    · exact step_inv ho h4 hs ht

/-- What careful() does to the tables is enough. -/
theorem looks_ok {bl : List Blk} {CE : Int} {s s' : Mem c} {t : Tab} (W : InCode bl CE) (T : Table bl t)
    (A : Alive bl t s.rd fun _ => False) (ho : after (fstep s) = some s') :
    Table bl (looks bl c.N CE (s.rd 1) (s.rd (s.rd 1)) s'.rd t) ∧ Alive bl (looks bl c.N CE (s.rd 1) (s.rd (s.rd 1)) s'.rd t) s'.rd fun _ => False := by
  unfold looks
  split
  · exact look_ok bl _
  · rename_i hs
    have A1 : Alive bl t s'.rd (Touched (s.rd (s.rd 1)) (s.rd 1)) := A.moved W (by
      intro x h1 _
      by_cases ht : Touched (s.rd (s.rd 1)) (s.rd 1) x
      · exact .inr ht
      · exact .inl (fstep_inv ho (by omega) (by omega) ht))
    obtain ⟨T2, A2⟩ := wrote_ok (s.rd (s.rd 1)) W T A1
    simp only
    split
    · obtain ⟨T3, A3⟩ := wrote_ok (s.rd 1 - 1) W T2 A2
      obtain ⟨T4, A4⟩ := wrote_ok (s.rd 1) W T3 A3
      obtain ⟨T5, A5⟩ := wrote_ok (s.rd 1 + 1) W T4 A4
      exact ⟨T5, A5.all W (by intro x _ _ h; simp only [Touched] at h; omega)⟩
    · exact ⟨T2, A2.all W (by intro x _ _ h; simp only [Touched] at h; omega)⟩


/-! ## The interpreter

One of its instructions is a block of one instruction, translated without knowing anything: `one_ok`. -/

section
variable {CE sp : Int} {s0 s : Mem c} {g : G} {l l' : L c} {r : List St × G × Option End}

theorem Sim.next (S : Sim CE sp s0 s g l r) (hC : 256 ≤ CE) (hR : runs CE sp r.1 l = .inl l') (he : r.2.2 = none) :
    wstep s = .next ((l'.m.wr 0 r.2.1.ip).wr 1 (sp + r.2.1.off)) none ∧ Keeps CE s0 l'.m := by
  cases S with
  | early _ h => rw [hR] at h; cases h
  | on l1 s' h1 _ h3 rel hi =>
    rw [hR] at h1; cases h1
    exact ⟨by rw [h3, sync hi rel.sp_eq rel.mem], rel.keeps hC⟩
  | stop _ e _ h => rw [he] at h; cases h

theorem Sim.last (S : Sim CE sp s0 s g l r) {e : End} (hR : runs CE sp r.1 l = .inl l') (he : r.2.2 = some e) :
    Leaves (e.run sp l') s ∧ Keeps CE s0 l'.m := by
  cases S with
  | early _ h => rw [hR] at h; cases h
  | on _ _ _ h => rw [he] at h; cases h
  | stop l1 e' h1 h2 h3 h4 => rw [hR] at h1; rw [he] at h2; cases h1; cases h2; exact ⟨h3, h4⟩
end

/-- What `interp` promises. -/
def Interp (CE : Int) (s m : Mem c) : I c → Prop
  | .slow => True
  | .halt => wstep s = .halt ((m.wr 0 (s.rd 0 + 1)).wr 1 (s.rd 1))
  | .on mode ip sp m' => wstep s = .next ((m'.wr 0 ip).wr 1 sp) none ∧ Keeps CE m m' ∧ (mode = .next → 4 ≤ ip ∧ Stacked c CE sp)

theorem interp_ok {CE ip sp : Int} (m : Mem c) (hC : 256 ≤ CE) (h4 : 4 ≤ ip) (hs : Stacked c CE sp) :
    Interp CE ((m.wr 0 ip).wr 1 sp) m (interp CE ip sp m) := by
  have hN := c.hR
  obtain ⟨hs1, hs2⟩ := hs
  have r0 : ((m.wr 0 ip).wr 1 sp).rd 0 = ip := by rw [wr_ne _ _ (by decide), rd_wr _ _ _ _ (by omega), if_pos rfl]
  have r1 : ((m.wr 0 ip).wr 1 sp).rd 1 = sp := sp_wr _ _
  have rx (a : Int) (h0 : a ≠ 0) (h1 : a ≠ 1) : ((m.wr 0 ip).wr 1 sp).rd a = m.rd a := by rw [wr_ne _ _ h1, wr_ne _ _ h0]
  unfold interp
  by_cases hi : ip > c.N - 2
  · rw [if_pos hi]; trivial
  rw [if_neg hi]
  generalize hS : (m.wr 0 ip).wr 1 sp = s at *
  have k0 : ∀ m', Keeps CE s m' → Keeps CE m m' := fun m' h a h1 h2 => by rw [h a h1 h2, rx a (by omega) (by omega)]
  have R : Rel CE sp s ⟨ip, [], 0, 0⟩ s ⟨fun _ => 0, m⟩ := by
    refine ⟨by simp [G.off, r1], by simp [G.off]; omega, by simp; omega, rx, ?_, ?_, fun _ _ _ => rfl⟩
    · intro i v hv; simp at hv
    · intro i n hv; simp at hv
  have A (op : Int) (ho : m.rd ip = op) : At CE sp s ⟨ip, [], 0, 0⟩ s ⟨fun _ => 0, m⟩ op :=
    ⟨R, r0, by show s.rd ip = op; rw [rx _ (by omega) (by omega)]; exact ho, hC, h4, by show c.inMem ip; omega⟩
  have a1 : s.rd (ip + 1) = m.rd (ip + 1) := rx _ (by omega) (by omega)
  have go (op : Int) (ho : m.rd ip = op) (h7 : 0 ≤ op ∧ op ≤ 7) := one_ok (arg := m.rd (ip + 1)) (A op ho) h7 (fun _ => ⟨a1, by show c.inMem (ip + 1); omega⟩) (by omega)
  have pop (p : Int) (h : CE ≤ p) : popped c p = .next → Stacked c CE p := by unfold popped; split <;> simp <;> omega
  show Interp CE s m (if m.rd ip = 0 then _ else _)
  by_cases ho : m.rd ip = 0
  · rw [if_pos ho]
    by_cases h : sp ≤ CE
    · rw [if_pos h]; trivial
    rw [if_neg h]
    have S := go 0 ho (by decide) (by simp [one, G.push]; omega) (by simp [one, G.push, G.off, pushesOf]; omega)
    have := S.next hC (l' := ⟨fun _ => 0, m.wr (sp - 1) (m.rd (ip + 1))⟩) (by simp [one, G.push, G.off, runs, St.run, Val.get]; congr 1) (by simp [one, G.push])
    refine ⟨this.1.trans ?_, k0 _ this.2, fun _ => ⟨by omega, by omega⟩⟩
    simp [one, G.push, G.off]; congr 1
  rw [if_neg ho]; clear ho
  by_cases ho : m.rd ip = 1
  · rw [if_pos ho]
    by_cases h : sp ≤ CE
    · rw [if_pos h]; trivial
    rw [if_neg h]
    have S := go 1 ho (by decide) (by simp [one, G.push, G.pop]; omega) (by simp [one, G.push, G.pop, G.off, pushesOf]; omega)
    have := S.next hC (l' := ⟨Env.set (fun _ => 0) 1 (m.rd sp), m.wr (sp - 1) (m.rd sp)⟩) (by simp [one, G.push, G.pop, G.off, runs, St.run, Val.get, Env.set]; congr 1) (by simp [one, G.push, G.pop])
    refine ⟨this.1.trans ?_, k0 _ this.2, fun _ => ⟨by omega, by omega⟩⟩
    simp [one, G.push, G.pop, G.off]; congr 1
  rw [if_neg ho]; clear ho
  by_cases ho : m.rd ip = 2
  · rw [if_pos ho]
    have S := go 2 ho (by decide) (by simp [one]; omega) (by simp [one, pushesOf])
    have := S.next hC (l' := ⟨fun _ => 0, m⟩) (by simp [one, runs]) (by simp [one])
    refine ⟨this.1.trans ?_, k0 _ this.2, fun e => ⟨by omega, pop _ (by omega) e⟩⟩
    simp [one, G.off]
  rw [if_neg ho]; clear ho
  by_cases ho : m.rd ip = 3
  · rw [if_pos ho]
    by_cases h : ¬ Plain c (m.rd sp)
    · rw [if_pos h]; trivial
    rw [if_neg h]
    have S := go 3 ho (by decide) (by simp [one, G.push, G.pop]; omega) (by simp [one, G.push, G.pop, G.off, pushesOf]; omega)
    have := S.next hC (l' := ⟨Env.set (Env.set (fun _ => 0) 1 (m.rd sp)) 2 (m.rd (m.rd sp)), m.wr sp (m.rd (m.rd sp))⟩)
      (by simp [one, G.push, G.pop, G.off, runs, St.run, Val.get, Env.set]; rw [if_pos (Decidable.not_not.mp h)]; simp [Env.set]) (by simp [one, G.push, G.pop])
    refine ⟨this.1.trans ?_, k0 _ this.2, fun _ => ⟨by omega, by omega⟩⟩
    simp [one, G.push, G.pop, G.off]
  rw [if_neg ho]; clear ho
  by_cases ho : m.rd ip = 4
  · rw [if_pos ho]
    by_cases h : ¬ Free c CE (m.rd sp)
    · rw [if_pos h]
      by_cases h0 : m.rd sp ≠ 0
      · rw [if_pos h0]; trivial
      rw [if_neg h0]
      have h0 := Decidable.not_not.mp h0
      have m0 : c.inMem 0 := by omega
      have m1 : c.inMem 1 := by omega
      refine ⟨?_, fun _ _ _ => rfl, fun e => by cases e⟩
      apply wstep_next
      rw [step_eq r0 (by omega) (by omega) ((rx _ (by omega) (by omega)).trans ho) (by decide)]
      simp only [exec1, show ¬((4 : Int) = 0) by decide, show ¬((4 : Int) = 1) by decide, show ¬((4 : Int) = 2) by decide, show ¬((4 : Int) = 3) by decide, if_false, if_true]
      rw [pop_eq (p := sp) (by rw [wr_ne _ _ (by decide)]; exact r1) (by omega) (by omega)]
      simp only [bind, Except.bind]
      rw [pop_eq (p := sp + 1) (sp_wr _ _) (by omega) (by omega)]
      simp only [pure, Except.pure]
      have v0 : (s.wr 0 (ip + 1)).rd sp = 0 := by rw [wr_ne _ _ (by omega), rx _ (by omega) (by omega)]; exact h0
      have v1 : ((s.wr 0 (ip + 1)).wr 1 (sp + 1)).rd (sp + 1) = m.rd (sp + 1) := by
        rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega), rx _ (by omega) (by omega)]
      rw [v0, v1, if_neg (not_not_intro m0)]
      simp only
      congr 1; symm
      apply sync
      · rw [rd_wr _ _ _ _ m0, if_pos rfl]
      · rw [wr_ne _ _ (by decide), sp_wr]; omega
      · intro a h2 h3; rw [wr_ne _ _ h2, wr_ne _ _ h3, wr_ne _ _ h3, wr_ne _ _ h2, rx _ h2 h3]
    rw [if_neg h]
    have h := Decidable.not_not.mp h
    have S := go 4 ho (by decide) (by simp [one, G.pop]; omega) (by simp [one, G.pop, G.off, pushesOf])
    have := S.next hC (l' := ⟨Env.set (Env.set (fun _ => 0) 1 (m.rd sp)) 2 (m.rd (sp + 1)), m.wr (m.rd sp) (m.rd (sp + 1))⟩)
      (by simp [one, G.pop, G.off, runs, St.run, Val.get, Env.set, h]) (by simp [one, G.pop])
    refine ⟨this.1.trans ?_, k0 _ this.2, fun e => ⟨by omega, pop _ (by omega) e⟩⟩
    simp [one, G.pop, G.off]
  rw [if_neg ho]; clear ho
  by_cases ho : m.rd ip = 5
  · rw [if_pos ho]
    have S := go 5 ho (by decide) (by simp [one, G.pop]; omega) (by simp [one, G.pop, pushesOf])
    have := S.last (l' := ⟨Env.set (fun _ => 0) 1 (m.rd sp), m⟩) (e := .branch 1 (.t 1) (m.rd (ip + 1)) (ip + 2)) (by simp [one, G.pop, runs, St.run]) (by simp [one, G.pop, G.off])
    have L := this.1
    have e0 : Val.get (Env.set (fun _ => 0) 1 (m.rd sp)) (.t 1) = m.rd sp := by simp [Val.get, Env.set]
    have L : wstep s = .next ((m.wr 0 (if m.rd sp = 0 then m.rd (ip + 1) else ip + 2)).wr 1 (sp + 1)) none := by
      rcases L with ⟨-, ⟨h, -⟩ | h⟩ | ⟨h, -⟩
      · cases h
      · simpa only [Exit.state, End.run, e0] using h
      · cases h
    by_cases h : m.rd sp = 0
    · rw [if_pos h] at L ⊢; exact ⟨L, fun _ _ _ => rfl, fun e => by cases e⟩
    · rw [if_neg h] at L ⊢; exact ⟨L, fun _ _ _ => rfl, fun e => ⟨by omega, pop _ (by omega) e⟩⟩
  rw [if_neg ho]; clear ho
  by_cases ho : m.rd ip = 6
  · rw [if_pos ho]
    show Interp CE s m (if ¬ (0 ≤ m.rd (ip + 1) ∧ m.rd (ip + 1) ≤ 11) then _ else _)
    by_cases h : ¬ (0 ≤ m.rd (ip + 1) ∧ m.rd (ip + 1) ≤ 11)
    · rw [if_pos h]; trivial
    rw [if_neg h]
    have h := Decidable.not_not.mp h
    have S := go 6 ho (by decide)
    generalize m.rd (ip + 1) = id at *
    by_cases h5 : id = 5
    · rw [if_pos h5]; subst h5
      have := (S (by simp [one, G.push, G.pop]; omega) (by simp [one, G.push, G.pop, G.off, pushesOf]; omega)).next hC
        (l' := ⟨Env.set (Env.set (fun _ => 0) 1 (m.rd sp)) 2 (wrap c (0 - m.rd sp)), m.wr sp (wrap c (0 - m.rd sp))⟩)
        (by simp [one, G.push, G.pop, G.off, runs, St.run, Val.get, Env.set]) (by simp [one, G.push, G.pop])
      refine ⟨this.1.trans ?_, k0 _ this.2, fun _ => ⟨by omega, by omega⟩⟩
      simp [one, G.push, G.pop, G.off]
    rw [if_neg h5]
    by_cases bad : (id = 3 ∨ id = 4) ∧ (m.rd sp = 0 ∨ m.rd sp = -1)
    · rw [if_pos bad]; trivial
    rw [if_neg bad]
    have hg : runs CE sp (guard id (.t 1) ip 0) ⟨Env.set (Env.set (fun _ => 0) 1 (m.rd sp)) 2 (m.rd (sp + 1)), m⟩ =
        .inl ⟨Env.set (Env.set (fun _ => 0) 1 (m.rd sp)) 2 (m.rd (sp + 1)), m⟩ := by
      rw [guard_run, if_neg]; simpa [Val.get, Env.set] using bad
    have := (S (by simp [one, G.push, G.pop, h5, h]; omega) (by simp [one, G.push, G.pop, G.off, pushesOf, pushesOf_append, h5, h, guard]; split <;> simp [pushesOf] <;> omega)).next hC
      (l' := ⟨Env.set (Env.set (Env.set (fun _ => 0) 1 (m.rd sp)) 2 (m.rd (sp + 1))) 3 (arith c id (m.rd (sp + 1)) (m.rd sp)),
        m.wr (sp + 1) (arith c id (m.rd (sp + 1)) (m.rd sp))⟩)
      (by simp [one, G.push, G.pop, G.off, h5, h, runs, St.run, runs_append] at hg ⊢; rw [hg]; simp [Val.get, Env.set]) (by simp [one, G.push, G.pop, h5, h])
    refine ⟨this.1.trans ?_, k0 _ this.2, fun e => ⟨by omega, pop _ (by omega) e⟩⟩
    simp [one, G.push, G.pop, G.off, h5, h]
  rw [if_neg ho]; clear ho
  by_cases ho : m.rd ip = 7
  · rw [if_pos ho]
    have S := go 7 ho (by decide) (by simp [one]; omega) (by simp [one, pushesOf])
    have := (S.last (l' := ⟨fun _ => 0, m⟩) (e := .halt (ip + 1) 0) (by simp [one, runs]) (by simp [one, G.off])).1
    rcases this with ⟨h, -⟩ | ⟨-, h⟩
    · cases h
    · show wstep s = _; rw [h, r0, r1]; simp [Exit.state, End.run]
  rw [if_neg ho]; trivial


/-! ## One turn -/

/-- What is true at the start of every turn. -/
structure Inv (bl : List Blk) (CE : Int) (r : RS c) : Prop where
  table : Table bl r.t
  alive : Alive bl r.t r.m.rd fun _ => False
  next : r.mode = .next → 4 ≤ r.ip ∧ Stacked c CE r.sp

theorem fstep_of {s : Mem c} {o : Outcome c} (h : wstep s = o) (hf : ∀ i x, o ≠ .fault (.badHost i) x) : fstep s = o := by
  unfold fstep; rw [h]; split
  · exact absurd rfl (hf _ _)
  · rfl

theorem frozen_succ (n : Nat) (s : Mem c) : frozen (n + 1) s = match fstep s with
    | .next s e => ((frozen n s).1, e.toList ++ (frozen n s).2)
    | o => (o, []) := rfl

theorem frozen_next {s s' : Mem c} {e : Option Event} (h : fstep s = .next s' e) : frozen 1 s = (.next s' none, e.toList) := by
  simp [frozen, h]

theorem frozen_add {n k : Nat} {s s' : Mem c} {tr : List Event} (h : frozen n s = (.next s' none, tr)) :
    frozen (n + k) s = ((frozen k s').1, tr ++ (frozen k s').2) := by
  induction n generalizing s tr with
  | zero => cases h; simp
  | succ n ih =>
    rw [show n + 1 + k = (n + k) + 1 by omega, frozen_succ]
    rw [frozen_succ] at h
    cases e : fstep s with
    | next s1 ev =>
      rw [e] at h
      simp only [Prod.mk.injEq] at h
      have := ih (s := s1) (tr := (frozen n s1).2) (Prod.ext h.1 rfl)
      simp only [this, ← h.2, List.append_assoc]
    | halt s1 => rw [e] at h; simp at h
    | fault f x => rw [e] at h; simp at h

theorem wexec_frozen {n : Nat} {s s' : Mem c} :
    (wexec n s = .running s' [] → frozen n s = (.next s' none, [])) ∧ (wexec n s = .halted s' [] → frozen n s = (.halt s', [])) := by
  induction n generalizing s with
  | zero => exact ⟨fun h => (by cases h; rfl), fun h => (by cases h)⟩
  | succ n ih =>
    unfold wexec frozen
    cases e : wstep s with
    | next s1 ev =>
      rw [fstep_of e (by intros; simp)]
      simp only
      cases h : wexec n s1 <;> simp only [Result.cons]
      · constructor
        · intro h'; simp at h'; obtain ⟨rfl, h1, rfl⟩ := h'; rw [(ih (s := s1)).1 h, h1]; rfl
        · intro h'; cases h'
      · constructor
        · intro h'; cases h'
        · intro h'; simp at h'; obtain ⟨rfl, h1, rfl⟩ := h'; rw [(ih (s := s1)).2 h, h1]; rfl
      · exact ⟨fun h' => (by cases h'), fun h' => (by cases h')⟩
    | halt s1 =>
      rw [fstep_of e (by intros; simp)]
      exact ⟨fun h => (by cases h), fun h => (by cases h; rfl)⟩
    | fault f x => exact ⟨fun h => (by cases h), fun h => (by cases h)⟩

/-- `T`, from a place where S1 has `s`, is right: S1 comes there too, putting out the same, after at least `n0` instructions;
where it stops, S1 stops in the same way; and the tables stay right. -/
def Good (bl : List Blk) (CE : Int) (n0 : Nat) (s : Mem c) : Turn c → Prop
  | .go r e => Inv bl CE r ∧ ∃ n, n0 ≤ n ∧ frozen n s = (.next r.state none, e.toList)
  | .stop o t => Table bl t ∧ (∀ s e, o ≠ .next s e) ∧ ∃ n, frozen n s = (o, [])

theorem Good.after {bl : List Blk} {CE : Int} {n : Nat} {s s' : Mem c} {T : Turn c} (h : Good bl CE 1 s' T) (hs : frozen n s = (.next s' none, [])) :
    Good bl CE 1 s T := by
  cases T with
  | go r e =>
    obtain ⟨I, k, hk, h⟩ := h
    exact ⟨I, n + k, by omega, by rw [frozen_add hs, h]; rfl⟩
  | stop o t =>
    obtain ⟨T, hne, k, h⟩ := h
    exact ⟨T, hne, n + k, by rw [frozen_add hs, h]; rfl⟩

theorem state_self (s : Mem c) : (s.wr 0 (s.rd 0)).wr 1 (s.rd 1) = s := sync rfl rfl fun _ _ _ => rfl

theorem Alive.sync {bl : List Blk} {CE ip sp : Int} {t : Tab} {m : Mem c} (W : InCode bl CE) (A : Alive bl t m.rd fun _ => False) :
    Alive bl t ((m.wr 0 ip).wr 1 sp).rd fun _ => False :=
  (A.moved (D := fun _ => False) W fun x _ _ => .inl (by rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega)]))

theorem careful_ok {bl : List Blk} {CE ip sp : Int} {m : Mem c} {t : Tab} (W : InCode bl CE) (T : Table bl t) (A : Alive bl t m.rd fun _ => False) :
    Good bl CE 1 ((m.wr 0 ip).wr 1 sp) (careful bl CE ip sp m t) := by
  have A' := A.sync (ip := ip) (sp := sp) W
  have r1 : ((m.wr 0 ip).wr 1 sp).rd 1 = sp := sp_wr _ _
  unfold careful
  simp only
  generalize (m.wr 0 ip).wr 1 sp = s at *
  subst r1
  cases h : fstep s with
  | next s' e =>
    obtain ⟨T', A2⟩ := looks_ok (s' := s') W T A' (by rw [h]; rfl)
    refine ⟨⟨T', A2, fun e => by cases e⟩, 1, Nat.le_refl _, ?_⟩
    rw [frozen_next h, RS.state, state_self]
  | halt s' =>
    exact ⟨(looks_ok (s' := s') W T A' (by rw [h]; rfl)).1, by intros; simp, 1, by simp [frozen, h]⟩
  | fault f x =>
    refine ⟨?_, by intros; simp, 1, by simp [frozen, h]⟩
    cases x with
    | none => exact T
    | some s' => exact (looks_ok (s' := s') W T A' (by rw [h]; rfl)).1

theorem Good.ite {bl : List Blk} {CE : Int} {n : Nat} {s : Mem c} {P : Prop} [Decidable P] {a b : Turn c} (h1 : P → Good bl CE n s a)
    (h2 : Good bl CE n s b) : Good bl CE n s (if P then a else b) := by
  split
  · exact h1 ‹_›
  · exact h2

theorem turn_ok {bl : List Blk} {CE : Int} (link : Nat → Int → Option Nat) {r : RS c} (hC : 256 ≤ CE) (hN : CE ≤ c.N) (W : InCode bl CE)
    (I : Inv bl CE r) : Good bl CE 1 r.state (turn bl CE link r) := by
  have slow : Good bl CE 1 r.state (careful bl CE r.ip r.sp r.m r.t) := careful_ok W I.table I.alive
  have next (h4 : 4 ≤ r.ip) (hs : Stacked c CE r.sp) : Good bl CE 1 r.state (match interp CE r.ip r.sp r.m with
      | .slow => careful bl CE r.ip r.sp r.m r.t
      | .halt => .stop (.halt ((r.m.wr 0 (r.ip + 1)).wr 1 r.sp)) r.t
      | .on mode ip sp m => .go ⟨mode, ip, sp, m, r.t⟩ none) := by
    have K := interp_ok r.m hC h4 hs
    have hN := c.hR
    cases h : interp CE r.ip r.sp r.m with
    | slow => exact slow
    | halt =>
      rw [h] at K
      have K : wstep r.state = .halt ((r.m.wr 0 (r.state.rd 0 + 1)).wr 1 (r.state.rd 1)) := K
      rw [show r.state.rd 1 = r.sp from sp_wr _ _, show r.state.rd 0 = r.ip by unfold RS.state; rw [wr_ne _ _ (by decide), rd_wr _ _ _ _ (by omega), if_pos rfl]] at K
      exact ⟨I.table, by intros; simp, 1, by simp [frozen, fstep_of K]⟩
    | on mode ip sp m =>
      rw [h] at K
      obtain ⟨K1, K2, K3⟩ := K
      refine ⟨⟨I.table, I.alive.moved W fun x h1 h2 => .inl (K2 x h1 h2), K3⟩, 1, Nat.le_refl _, ?_⟩
      exact frozen_next (fstep_of K1 (by intros; simp))
  have entered : Good bl CE 1 r.state (if ¬ (Clear c r.ip ∧ Stacked c CE r.sp) then careful bl CE r.ip r.sp r.m r.t else match interp CE r.ip r.sp r.m with
      | .slow => careful bl CE r.ip r.sp r.m r.t
      | .halt => .stop (.halt ((r.m.wr 0 (r.ip + 1)).wr 1 r.sp)) r.t
      | .on mode ip sp m => .go ⟨mode, ip, sp, m, r.t⟩ none) := by
    split
    · exact slow
    · rename_i h; have h := Decidable.not_not.mp h; exact next h.1.1 h.2
  have run (h0 : r.t.native r.ip ≠ 0) : Good bl CE 1 r.state (match bl[r.t.native r.ip - 1]? with
      | none => .stop (.fault .unsequenced none) r.t
      | some b =>
        let x := (translate b.more b.at_ b.cells).run CE r.sp ⟨fun _ => 0, r.m⟩
        if x.halted then .stop (.halt x.state) r.t
        else if x.slow then careful bl CE x.ip x.sp x.m r.t
        else .go ⟨match link (r.t.native r.ip) x.ip with | some k => .go k | none => .jump, x.ip, x.sp, x.m, r.t⟩ none) := by
    obtain ⟨b, hb, hat⟩ := I.table.points _ h0
    rw [hb]
    obtain ⟨w1, w2, w3⟩ := W _ b hb
    have hN' := c.hR
    have s0 : r.state.rd 0 = b.at_ := by unfold RS.state; rw [wr_ne _ _ (by decide), rd_wr _ _ _ _ (by omega), if_pos rfl, hat]
    have s1 : r.state.rd 1 = r.sp := sp_wr _ _
    have A := I.alive.sync (ip := r.ip) (sp := r.sp) W
    have B := block_correct b.more b.at_ b.cells CE r.state r.m (fun _ => 0) hC hN w1 w2 s0
      (fun a h1 h2 => by unfold RS.state; rw [wr_ne _ _ h2, wr_ne _ _ h1])
      (fun i v hv => (A _ b ⟨by omega, hb, by rw [hat]⟩ i v hv).resolve_right id)
    rw [s1] at B
    simp only
    generalize (translate b.more b.at_ b.cells).run CE r.sp ⟨fun _ => 0, r.m⟩ = x at *
    obtain ⟨⟨n, B⟩, K⟩ := B
    have Ax : Alive bl r.t x.m.rd fun _ => False := I.alive.moved W fun a h1 h2 => .inl (by
      rw [K a h1 h2]; unfold RS.state; rw [wr_ne _ _ (by omega), wr_ne _ _ (by omega)])
    rcases B with ⟨e1, e2, e3⟩ | ⟨e1, e2⟩
    · rw [e1, if_neg (by decide)]
      have F := wexec_frozen.1 e3
      cases e4 : x.slow with
      | true => rw [if_pos rfl]; exact (careful_ok W I.table Ax).after F
      | false =>
        rw [if_neg (by decide)]
        refine ⟨⟨I.table, Ax, ?_⟩, n, e2 e4 w3, F⟩
        intro h; simp only at h; split at h <;> cases h
    · rw [e1, if_pos rfl]
      exact ⟨I.table, by intros; simp, n, wexec_frozen.2 e2⟩
  have jump := Good.ite (P := (0 ≤ r.ip ∧ r.ip < CE) ∧ r.t.native r.ip ≠ 0) (fun h => run h.2) entered
  unfold turn
  cases hm : r.mode with
  | next => exact next (I.next hm).1 (I.next hm).2
  | enter => exact Good.ite (fun _ => slow) jump
  | jump => exact jump
  | go n => exact Good.ite (fun h => by obtain ⟨h1, h2⟩ := h; subst h2; exact run h1) entered

/-! ## A whole run -/

theorem turns_ok {bl : List Blk} {CE : Int} (link : Nat → Int → Option Nat) (hC : 256 ≤ CE) (hN : CE ≤ c.N) (W : InCode bl CE) (k : Nat) {r : RS c}
    (I : Inv bl CE r) : match turns bl CE link k r with
      | (.go r' _, tr) => Inv bl CE r' ∧ ∃ n, k ≤ n ∧ frozen n r.state = (.next r'.state none, tr)
      | (.stop o t, tr) => Table bl t ∧ (∀ s e, o ≠ .next s e) ∧ ∃ n, frozen n r.state = (o, tr) := by
  induction k generalizing r with
  | zero => exact ⟨I, 0, Nat.le_refl _, rfl⟩
  | succ k ih =>
    have G := turn_ok link hC hN W I
    unfold turns
    cases h : turn bl CE link r with
    | stop o t => rw [h] at G; exact G
    | go r1 e =>
      rw [h] at G
      obtain ⟨I1, n1, hn1, F1⟩ := G
      have := ih I1
      simp only
      rcases hq : turns bl CE link k r1 with ⟨q, tr⟩
      rw [hq] at this
      cases q with
      | go r' _ =>
        obtain ⟨I2, n2, hn2, F2⟩ := this
        exact ⟨I2, n1 + n2, by omega, by rw [frozen_add F1, F2]⟩
      | stop o t =>
        obtain ⟨T, hne, n2, F2⟩ := this
        exact ⟨T, hne, n1 + n2, by rw [frozen_add F1, F2]⟩

theorem begin_inv {bl : List Blk} {CE : Int} (start : Int) (m : Mem c) {t : Tab} (W : InCode bl CE) (T : Table bl t) :
    Inv bl CE (begin bl CE start m t) ∧ (begin bl CE start m t).state = m.wr 0 start := by
  have hN := c.hR
  obtain ⟨T', A⟩ := begin_ok (m := (m.wr 0 start).rd) W T
  refine ⟨⟨T', A, fun h => by cases h⟩, ?_⟩
  show ((m.wr 0 start).wr 0 start).wr 1 ((m.wr 0 start).rd 1) = _
  exact sync (by rw [rd_wr _ _ _ _ (by omega), if_pos rfl]) rfl fun _ _ _ => rfl

/-- After it has stopped, more turns change nothing. -/
theorem frozen_done {n k : Nat} {s : Mem c} {o : Outcome c} {tr : List Event} (h : frozen n s = (o, tr)) (hne : ∀ s e, o ≠ .next s e) :
    frozen (n + k) s = (o, tr) := by
  induction n generalizing s o tr with
  | zero => cases h; exact absurd rfl (hne _ _)
  | succ n ih =>
    rw [show n + 1 + k = (n + k) + 1 by omega, frozen_succ]
    rw [frozen_succ] at h
    cases e : fstep s with
    | next s1 ev =>
      rw [e] at h
      cases h
      simp only [ih (s := s1) (o := (frozen n s1).1) (tr := (frozen n s1).2) rfl hne]
    | halt s1 => rw [e] at h; exact h
    | fault f x => rw [e] at h; exact h

/-- The first call in C looks at everything instead of comparing: the same as comparing with a table just made. -/
theorem first_begin (bl : List Blk) (CE : Int) (m : Int → Int) : begin_ bl CE m (look bl m) = look bl m := by
  unfold begin_; split <;> rfl

theorem fresh_table (bl : List Blk) (m : Int → Int) : Table bl (look bl m) := (look_ok bl m).1

/-- **s1_run is right.**  `bl`: any blocks, that lie in the code region and are not empty.  `t`: the tables as any earlier
run left them (`fresh_table`, `s1_run_correct` itself).  `m`: any memory, whatever C has done to it since.
If k turns have been made and s1_run is still running, S1 comes to the same machine, with the same output, after k or more instructions.
If s1_run has stopped, S1 stops after some number of instructions, in the same way, with the same machine and the same output. -/
theorem s1_run_correct {bl : List Blk} {CE : Int} (link : Nat → Int → Option Nat) (hC : 256 ≤ CE) (hN : CE ≤ c.N) (W : InCode bl CE)
    {t : Tab} (T : Table bl t) (start : Int) (m : Mem c) (k : Nat) :
    match turns bl CE link k (begin bl CE start m t) with
    | (.go r _, tr) => ∃ n, k ≤ n ∧ frozen n (m.wr 0 start) = (.next r.state none, tr)
    | (.stop o t', tr) => Table bl t' ∧ (∀ s e, o ≠ .next s e) ∧ ∃ n, frozen n (m.wr 0 start) = (o, tr) := by
  obtain ⟨I, hs⟩ := begin_inv start m W T
  have := turns_ok link hC hN W k I
  rw [hs] at this
  rcases hq : turns bl CE link k (begin bl CE start m t) with ⟨q, tr⟩
  rw [hq] at this
  cases q with
  | go => exact this.2
  | stop => exact this

/-- And the other way round: where S1 stops, s1_run stops, in the same way; so neither can run for ever while the other does not. -/
theorem s1_run_complete {bl : List Blk} {CE : Int} (link : Nat → Int → Option Nat) (hC : 256 ≤ CE) (hN : CE ≤ c.N) (W : InCode bl CE)
    {t : Tab} (T : Table bl t) (start : Int) (m : Mem c) {n : Nat} {o : Outcome c} {tr : List Event}
    (h : frozen n (m.wr 0 start) = (o, tr)) (hne : ∀ s e, o ≠ .next s e) :
    ∃ t', turns bl CE link n (begin bl CE start m t) = (.stop o t', tr) := by
  have := s1_run_correct link hC hN W T start m n
  rcases hq : turns bl CE link n (begin bl CE start m t) with ⟨q, tr'⟩
  rw [hq] at this
  cases q with
  | go r _ =>
    obtain ⟨n', hn, h'⟩ := this
    have := frozen_done (k := n' - n) h hne
    rw [show n + (n' - n) = n' by omega, h'] at this
    cases this; exact absurd rfl (hne _ _)
  | stop o' t' =>
    obtain ⟨-, hne', n', h'⟩ := this
    have h1 := frozen_done (k := n') h hne
    have h2 := frozen_done (k := n) h' hne'
    rw [Nat.add_comm n' n, h1] at h2
    cases h2; exact ⟨t', rfl⟩

end Aot

#print axioms Aot.s1_run_correct
#print axioms Aot.s1_run_complete
