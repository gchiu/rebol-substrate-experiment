/-
BlocksProof.lean - every block of Blocks.lean's translation does what the pinned model of
frozen S1 does, instruction by instruction.  The statement is `block_correct`, at the end.
-/
import Blocks
open S1
namespace Aot
variable {c : Cfg}

/-! ## The model, one instruction at a time -/

theorem mem_ext {a b : Mem c} (h : ∀ i, a.rd i = b.rd i) : a = b := by
  have ha := a.size_eq
  have hb := b.size_eq
  obtain ⟨x, hx⟩ := a
  obtain ⟨y, hy⟩ := b
  congr 1
  apply Array.ext (by omega)
  intro i h1 h2
  have := h i
  simp only [Mem.rd] at this
  rw [dif_pos (by omega), dif_pos (by omega)] at this
  simpa using this

theorem rd_wr (s : Mem c) (a b v : Int) (ha : c.inMem a) :
    (s.wr a v).rd b = if b = a then v else s.rd b := by
  split
  · exact Mem.rd_wr_eq _ _ ‹_› ha
  · exact Mem.rd_wr_ne _ _ ‹_›

theorem pop_eq {s : Mem c} {p : Int} (h : s.rd 1 = p) (h1 : p ≠ 1) (hm : c.inMem p) :
    S1.pop s = .ok (s.rd p, s.wr 1 (p + 1)) := by
  unfold S1.pop; simp only [h]; rw [if_neg h1, if_pos hm]

theorem push_eq {s : Mem c} {p : Int} (v : Int) (h : s.rd 1 - 1 = p) (h1 : p ≠ 1) (hm : c.inMem p) :
    S1.push s v = .ok ((s.wr 1 p).wr p v) := by
  unfold S1.push; simp only [h]; rw [if_neg h1, if_pos hm]

theorem operand_eq {s : Mem c} {a : Int} (h : s.rd 0 = a) (hm : c.inMem a) :
    operand s = .ok (s.rd a, s.wr 0 (a + 1)) := by
  unfold operand; simp only [h]; rw [if_pos hm]

theorem step_eq {s : Mem c} {ip op : Int} (h : s.rd 0 = ip) (h0 : ip ≠ 0) (hm : c.inMem ip) (ho : s.rd ip = op)
    (h7 : 0 ≤ op ∧ op ≤ 7) :
    step s = match exec1 op (s.wr 0 (ip + 1)) with | .ok o => o | .error f => .fault f none := by
  unfold step; simp only [h, ho]; rw [if_neg h0, if_neg (by simp [hm]), if_pos h7]
  cases exec1 op (s.wr 0 (ip + 1)) <;> rfl

theorem wrap_fits {v : Int} (h : c.fits v) : wrap c v = v := by
  obtain ⟨h1, h2⟩ := h
  have hp : (2 : Int) ^ c.w = 2 * 2 ^ (c.w - 1) := by
    obtain ⟨k, hk⟩ : ∃ k, c.w = k + 1 := ⟨c.w - 1, by have := c.hw; omega⟩
    rw [hk]; simp [Int.pow_succ]; omega
  have hpos : (0 : Int) < 2 ^ (c.w - 1) := Int.pow_pos (by decide)
  unfold Cfg.minC at h1
  unfold Cfg.maxC at h2
  have e : (((2 ^ c.w : Nat)) : Int) = 2 ^ c.w := by push_cast; rfl
  unfold wrap
  apply Int.bmod_eq_of_le <;> omega

/-! ## The relation between the model's state and a block half done -/

/-- `s` is the model's state; `sp` the block's C variable; `s0` the state at its start. -/
structure Rel (CE sp : Int) (s0 : Mem c) (g : G) (s : Mem c) (l : L c) : Prop where
  sp_eq : s.rd 1 = sp + g.off
  low : CE ≤ sp + g.off
  high : sp + g.down ≤ c.N
  mem : ∀ a, a ≠ 0 → a ≠ 1 → s.rd a = l.m.rd a
  held : ∀ (i : Nat) (v : Val), g.held[i]? = some v → v.get l.e = s.rd (sp + g.off + i)
  names : ∀ (i : Nat) (n : Nat), g.held[i]? = some (.t n) → n ≤ g.names
  code : ∀ a, 256 ≤ a → a < CE → s.rd a = s0.rd a

/-- Known when it was translated, or a variable already set. -/
def Old (g : G) (v : Val) : Prop := ∀ n, v = .t n → n ≤ g.names

theorem get_set {e : Env} {n : Nat} {x : Int} {v : Val} (h : ∀ k, v = .t k → k ≤ n) : v.get (e.set (n + 1) x) = v.get e := by
  cases v with
  | k v => rfl
  | t k => have := h k rfl; simp [Val.get, Env.set]; omega

theorem runs_append (CE sp : Int) (a b : List St) (l : L c) :
    runs CE sp (a ++ b) l = match runs CE sp a l with | .inl l => runs CE sp b l | .inr x => .inr x := by
  induction a generalizing l with
  | nil => rfl
  | cons s r ih =>
    simp only [List.cons_append, runs]
    cases s.run CE sp l with
    | inl l => exact ih l
    | inr x => rfl

section
variable {CE sp : Int} {s0 : Mem c}

theorem Rel.ip {g : G} {s : Mem c} {l : L c} (h : Rel CE sp s0 g s l) (v i : Int) (hC : 256 ≤ CE) :
    Rel CE sp s0 { g with ip := i } (s.wr 0 v) l := by
  have hN := c.hR
  have h0 : c.inMem 0 := by omega
  have L := h.low
  refine ⟨?_, h.low, h.high, ?_, ?_, h.names, ?_⟩
  · rw [rd_wr _ _ _ _ h0, if_neg (by decide)]; exact h.sp_eq
  · intro a h1 h2; rw [rd_wr _ _ _ _ h0, if_neg h1]; exact h.mem a h1 h2
  · intro i v hv
    rw [rd_wr _ _ _ _ h0, if_neg (by simp only [G.off] at *; omega)]; exact h.held i v hv
  · intro a h1 h2; rw [rd_wr _ _ _ _ h0, if_neg (by omega)]; exact h.code a h1 h2

/-- Taking a value from the stack, in the block and in the model. -/
theorem pop_ok {g g' : G} {s : Mem c} {l : L c} {v : Val} {ls : List St} (h : Rel CE sp s0 g s l) (hC : 256 ≤ CE)
    (hp : g.pop = (v, ls, g')) (hd : sp + g'.down ≤ c.N) :
    ∃ l', runs CE sp ls l = .inl l' ∧ l'.m = l.m ∧ v.get l'.e = s.rd (sp + g.off) ∧
      S1.pop s = .ok (s.rd (sp + g.off), s.wr 1 (sp + g'.off)) ∧ Rel CE sp s0 g' (s.wr 1 (sp + g'.off)) l' ∧ Old g' v ∧
      g'.off = g.off + 1 ∧ g'.ip = g.ip ∧ g.names ≤ g'.names := by
  have hN := c.hR
  have h1 : c.inMem 1 := by omega
  have hl := h.low
  have hh := h.high
  unfold G.pop at hp
  split at hp
  · rename_i x r hx
    obtain ⟨rfl, rfl, rfl⟩ := hp
    have ho : G.off { g with held := r } = g.off + 1 := by simp only [G.off, hx, List.length_cons]; omega
    have hoff : sp + g.off < c.N := by simp only [G.off, hx, List.length_cons] at *; omega
    refine ⟨l, rfl, rfl, ?_, ?_, ⟨?_, by omega, h.high, ?_, ?_, ?_, ?_⟩, ?_, ho, rfl, Nat.le_refl _⟩
    · have := h.held 0 _ (by rw [hx]; rfl); simpa using this
    · rw [ho, pop_eq h.sp_eq (by omega) (by omega)]; congr 3; omega
    · rw [rd_wr _ _ _ _ h1, if_pos rfl]
    · intro a h2 h3; rw [rd_wr _ _ _ _ h1, if_neg h3]; exact h.mem a h2 h3
    · intro i v hv
      have := h.held (i + 1) v (by simpa [hx] using hv)
      rw [this, rd_wr _ _ _ _ h1, if_neg (by omega), ho]; congr 1; push_cast; omega
    · intro i n hv; exact h.names (i + 1) n (by simpa [hx] using hv)
    · intro a h2 h3; rw [rd_wr _ _ _ _ h1, if_neg (by omega)]; exact h.code a h2 h3
    · intro n hn; subst hn; exact h.names 0 n (by simp [hx])
  · rename_i hx
    obtain ⟨rfl, rfl, rfl⟩ := hp
    have ho : G.off { g with down := g.down + 1, names := g.names + 1 } = g.off + 1 := by simp only [G.off, hx]; push_cast; simp
    have hg : g.off = g.down := by simp [G.off, hx]
    simp only at hd
    refine ⟨_, rfl, rfl, ?_, ?_, ⟨?_, by omega, by simpa using hd, ?_, ?_, ?_, ?_⟩, ?_, ho, rfl, Nat.le_succ _⟩
    · simp only [Val.get, Env.set, if_pos]; rw [hg]; exact (h.mem _ (by omega) (by omega)).symm
    · rw [ho, pop_eq h.sp_eq (by omega) (by omega)]; congr 3; omega
    · rw [rd_wr _ _ _ _ h1, if_pos rfl]
    · intro a h2 h3; rw [rd_wr _ _ _ _ h1, if_neg h3]; exact h.mem a h2 h3
    · intro i v hv; simp [hx] at hv
    · intro i n hv; simp [hx] at hv
    · intro a h2 h3; rw [rd_wr _ _ _ _ h1, if_neg (by omega)]; exact h.code a h2 h3
    · intro n hn; cases hn; exact Nat.le_refl _

/-- Putting a value on it. -/
theorem push_ok {g g' : G} {s : Mem c} {l : L c} {v : Val} {ls : List St} (h : Rel CE sp s0 g s l) (hC : 256 ≤ CE)
    (hp : g.push v = (ls, g')) (hu : ∀ o ∈ pushesOf ls, CE ≤ sp + o) (hv : Old g v) :
    ∃ l', runs CE sp ls l = .inl l' ∧ l'.e = l.e ∧
      S1.push s (v.get l.e) = .ok ((s.wr 1 (sp + g'.off)).wr (sp + g'.off) (v.get l.e)) ∧
      Rel CE sp s0 g' ((s.wr 1 (sp + g'.off)).wr (sp + g'.off) (v.get l.e)) l' ∧ g'.ip = g.ip ∧ g'.down = g.down := by
  have hN := c.hR
  have h1 : c.inMem 1 := by omega
  have hl := h.low
  have hh := h.high
  unfold G.push at hp
  obtain ⟨rfl, rfl⟩ := hp
  have ho : G.off { g with held := v :: g.held } = g.off - 1 := by simp only [G.off, List.length_cons]; push_cast; omega
  have hu := hu (G.off { g with held := v :: g.held }) (by simp [pushesOf])
  rw [ho] at hu
  have hm : c.inMem (sp + (g.off - 1)) := by simp only [G.off] at *; omega
  refine ⟨_, rfl, rfl, ?_, ⟨?_, ?_, h.high, ?_, ?_, ?_, ?_⟩, rfl, rfl⟩
  · rw [ho, push_eq _ (by rw [h.sp_eq]; omega) (by omega) hm]
  · rw [ho, rd_wr _ _ _ _ hm, if_neg (by omega), rd_wr _ _ _ _ h1, if_pos rfl]
  · rw [ho]; exact hu
  · intro a h2 h3; rw [ho, rd_wr _ _ _ _ hm, rd_wr _ _ _ _ hm, rd_wr _ _ _ _ h1, if_neg h3, h.mem a h2 h3]
  · intro i w hw
    rw [ho, rd_wr _ _ _ _ hm]
    cases i with
    | zero => simp at hw; subst hw; simp
    | succ i =>
      rw [if_neg (by push_cast; omega), rd_wr _ _ _ _ h1, if_neg (by push_cast; omega)]
      have := h.held i w (by simpa using hw)
      simp only [this]; congr 1; push_cast; omega
  · intro i n hw
    cases i with
    | zero => simp at hw; exact hv n hw
    | succ i => exact h.names i n (by simpa using hw)
  · intro a h2 h3; rw [ho, rd_wr _ _ _ _ hm, if_neg (by omega), rd_wr _ _ _ _ h1, if_neg (by omega)]; exact h.code a h2 h3

/-- A new variable changes nothing that is held. -/
theorem Rel.named {g : G} {s : Mem c} {l : L c} (h : Rel CE sp s0 g s l) (x : Int) :
    Rel CE sp s0 { g with names := g.names + 1 } s { l with e := l.e.set (g.names + 1) x } := by
  refine ⟨h.sp_eq, h.low, h.high, h.mem, ?_, ?_, h.code⟩
  · intro i v hv; rw [get_set]; exact h.held i v hv
    intro k hk; subst hk; exact h.names i k hv
  · intro i n hn; exact Nat.le_succ_of_le (h.names i n hn)

theorem sync {s m : Mem c} {ip p : Int} (h0 : s.rd 0 = ip) (h1 : s.rd 1 = p) (h : ∀ a, a ≠ 0 → a ≠ 1 → s.rd a = m.rd a) :
    (m.wr 0 ip).wr 1 p = s := by
  have hN := c.hR
  apply mem_ext; intro i
  rw [rd_wr _ _ _ _ (by omega), rd_wr _ _ _ _ (by omega)]
  split
  · subst_vars; rfl
  · split
    · subst_vars; rfl
    · exact (h i ‹_› ‹_›).symm
end

/-! ## One instruction -/

/-- What leaving a block with `x` has to do with the model's state `s`: it is that state, or the
one after the instruction there. -/
def Leaves (x : Exit c) (s : Mem c) : Prop :=
  (x.halted = false ∧ (x.slow = true ∧ x.state = s ∨ wstep s = .next x.state none)) ∨ (x.halted = true ∧ wstep s = .halt x.state)

/-- The code region is as it was. -/
def Keeps (CE : Int) (s0 m : Mem c) : Prop := ∀ a, 256 ≤ a → a < CE → m.rd a = s0.rd a

/-- One instruction, translated and in the model. -/
inductive Sim (CE sp : Int) (s0 s : Mem c) (g : G) (l : L c) (r : List St × G × Option End) : Prop where
  | early (l' : L c) : runs CE sp r.1 l = .inr (l', g.ip, g.off) → (l'.m.wr 0 g.ip).wr 1 (sp + g.off) = s → Sim CE sp s0 s g l r
  | on (l' : L c) (s' : Mem c) : runs CE sp r.1 l = .inl l' → r.2.2 = none → wstep s = .next s' none →
      Rel CE sp s0 r.2.1 s' l' → s'.rd 0 = r.2.1.ip → Sim CE sp s0 s g l r
  | stop (l' : L c) (e : End) : runs CE sp r.1 l = .inl l' → r.2.2 = some e → Leaves (e.run sp l') s → Keeps CE s0 l'.m → Sim CE sp s0 s g l r

section
variable {CE sp : Int} {s0 s : Mem c} {g : G} {l : L c}

/-- What every instruction can rely on. -/
structure At (CE sp : Int) (s0 : Mem c) (g : G) (s : Mem c) (l : L c) (op : Int) : Prop where
  rel : Rel CE sp s0 g s l
  ip : s.rd 0 = g.ip
  op : s.rd g.ip = op
  ce : 256 ≤ CE
  lo : 4 ≤ g.ip
  hi : c.inMem g.ip

theorem At.s1 {op : Int} (h : At CE sp s0 g s l op) (h7 : 0 ≤ op ∧ op ≤ 7) :
    (step s = match exec1 op (s.wr 0 (g.ip + 1)) with | .ok o => o | .error f => .fault f none) ∧
    (s.wr 0 (g.ip + 1)).rd 0 = g.ip + 1 ∧ Rel CE sp s0 { g with ip := g.ip + 1 } (s.wr 0 (g.ip + 1)) l := by
  have hN := c.hR
  have := h.lo
  refine ⟨step_eq h.ip (by omega) h.hi h.op h7, ?_, h.rel.ip _ _ h.ce⟩
  rw [rd_wr _ _ _ _ (by omega), if_pos rfl]

theorem At.s2 {op arg : Int} (h : At CE sp s0 g s l op) (ha : s.rd (g.ip + 1) = arg) (h2 : c.inMem (g.ip + 1)) :
    operand (s.wr 0 (g.ip + 1)) = .ok (arg, (s.wr 0 (g.ip + 1)).wr 0 (g.ip + 2)) ∧
    ((s.wr 0 (g.ip + 1)).wr 0 (g.ip + 2)).rd 0 = g.ip + 2 ∧
    Rel CE sp s0 { g with ip := g.ip + 2 } ((s.wr 0 (g.ip + 1)).wr 0 (g.ip + 2)) l := by
  have hN := c.hR
  have := h.lo
  have h0 : c.inMem 0 := by omega
  refine ⟨?_, ?_, (h.rel.ip (g.ip + 1) (g.ip + 1) h.ce).ip _ _ h.ce⟩
  · rw [operand_eq (a := g.ip + 1) (by rw [rd_wr _ _ _ _ h0, if_pos rfl]) h2, rd_wr _ _ _ _ h0, if_neg (by omega), ha]
    congr 3; omega
  · rw [rd_wr _ _ _ _ h0, if_pos rfl]

/-- IP after the stack was used: cells 1 and above are not cell 0. -/
theorem ip_push {s : Mem c} {p v ip : Int} (h : s.rd 0 = ip) (hp : p ≠ 0) (hm : c.inMem p) : ((s.wr 1 p).wr p v).rd 0 = ip := by
  have hN := c.hR
  rw [rd_wr _ _ _ _ hm, if_neg (by omega), rd_wr _ _ _ _ (by omega), if_neg (by decide), h]
theorem ip_pop {s : Mem c} {p ip : Int} (h : s.rd 0 = ip) : (s.wr 1 p).rd 0 = ip := by
  have hN := c.hR
  rw [rd_wr _ _ _ _ (by omega), if_neg (by decide), h]

theorem Rel.keeps (h : Rel CE sp s0 g s l) (_hC : 256 ≤ CE) : Keeps CE s0 l.m :=
  fun a h1 h2 => by rw [← h.mem a (by omega) (by omega)]; exact h.code a h1 h2

theorem lit_ok {arg : Int} (h : At CE sp s0 g s l 0) (ha : s.rd (g.ip + 1) = arg) (h2 : c.inMem (g.ip + 1))
    (hu : ∀ o ∈ pushesOf (one g 0 arg).1, CE ≤ sp + o) : Sim CE sp s0 s g l (one g 0 arg) := by
  obtain ⟨e1, -, -⟩ := h.s1 (by decide)
  obtain ⟨e2, i2, r2⟩ := h.s2 ha h2
  have hC := h.ce
  have hl := r2.low
  obtain ⟨l', rl, -, hp, r3, i3, -⟩ := push_ok (v := .k arg) r2 hC rfl hu (by intro n hn; cases hn)
  have := r3.low; have := r3.high; have hs := r2.sp_eq
  refine .on l' _ rl rfl ?_ r3 (ip_push i2 (by omega) ?_)
  · apply wstep_next; rw [e1]; simp only [exec1, if_pos, e2, bind, Except.bind, pure, Except.pure]
    rw [if_neg (by omega)]
    simp only [Val.get] at hp
    rw [hp]; rfl
  · simp only [G.off, List.length_cons] at *; omega

theorem pushesOf_append (a b : List St) : pushesOf (a ++ b) = pushesOf a ++ pushesOf b := by
  induction a with
  | nil => rfl
  | cons x r ih => cases x <;> simp [pushesOf, ih]

theorem pop_shape (g : G) : pushesOf g.pop.2.1 = [] := by unfold G.pop; split <;> rfl

/-- A value taken and put back: the model has only looked at it. -/
theorem peek {g : G} {l : L c} {v : Val} (h : Rel CE sp s0 g (s.wr 1 (sp + g.off)) l) (hC : 256 ≤ CE)
    (h1 : s.rd 1 = sp + g.off - 1) (hv : v.get l.e = s.rd (sp + g.off - 1)) (hl : CE ≤ sp + g.off - 1) (ho : Old g v) :
    Rel CE sp s0 { g with held := v :: g.held } s l := by
  have hN := c.hR
  have hm : c.inMem 1 := by omega
  have e : G.off { g with held := v :: g.held } = g.off - 1 := by simp only [G.off, List.length_cons]; push_cast; omega
  refine ⟨by rw [e, h1]; omega, by rw [e]; omega, h.high, ?_, ?_, ?_, ?_⟩
  · intro a h2 h3; rw [← h.mem a h2 h3, rd_wr _ _ _ _ hm, if_neg h3]
  · intro i w hw
    rw [e]
    cases i with
    | zero => simp at hw; subst hw; rw [hv]; congr 1; push_cast; omega
    | succ i =>
      have := h.held i w (by simpa using hw)
      rw [this, rd_wr _ _ _ _ hm, if_neg (by omega)]; congr 1; push_cast; omega
  · intro i n hw
    cases i with
    | zero => simp at hw; exact ho n hw
    | succ i => exact h.names i n (by simpa using hw)
  · intro a h2 h3; rw [← h.code a h2 h3, rd_wr _ _ _ _ hm, if_neg (by omega)]

theorem dup_ok {arg : Int} (h : At CE sp s0 g s l 1) (hd : sp + (one g 1 arg).2.1.down ≤ c.N)
    (hu : ∀ o ∈ pushesOf (one g 1 arg).1, CE ≤ sp + o) : Sim CE sp s0 s g l (one g 1 arg) := by
  obtain ⟨e1, i1, r1⟩ := h.s1 (by decide)
  have hC := h.ce
  rcases hp : G.pop { g with ip := g.ip + 1 } with ⟨x, ls, g1⟩
  have sh := pop_shape { g with ip := g.ip + 1 }
  have E : one g 1 arg = (ls ++ (G.push { g1 with held := x :: g1.held } x).1, (G.push { g1 with held := x :: g1.held } x).2, none) := by
    simp [one, hp]
  rw [E] at hd hu ⊢
  obtain ⟨l1, R1, m1, v1, -, r2, o1, f1, ii, -⟩ := pop_ok r1 hC hp hd
  have hs := r1.sp_eq; have hl := r1.low; have hh := r2.high
  have r3 := peek (v := x) r2 hC (by rw [hs, f1]; omega) (by rw [v1, f1]; congr 1; omega) (by rw [f1]; omega) o1
  have hoff : G.off { g1 with held := x :: g1.held } = G.off { g with ip := g.ip + 1 } := by
    simp only [G.off, List.length_cons] at *; push_cast at *; omega
  obtain ⟨l2, R2, -, hq, r4, i4, -⟩ := push_ok (v := x) r3 hC rfl (fun o ho => hu o (by simp only [pushesOf_append, List.mem_append]; exact .inr ho)) o1
  have L4 := r4.low
  have hoff' : G.off { g1 with held := x :: x :: g1.held } = G.off { g with ip := g.ip + 1 } - 1 := by
    simp only [G.off, List.length_cons] at *; push_cast at *; omega
  have hlt : sp + G.off { g with ip := g.ip + 1 } < c.N := by simp only [G.off] at *; omega
  refine .on l2 _ (by rw [runs_append, R1]; exact R2) rfl ?_ r4 (by rw [ip_push i1]; exact ii.symm; omega; (simp only at L4 ⊢; rw [hoff'] at L4 ⊢; omega))
  apply wstep_next; rw [e1]; simp only [exec1]
  simp only [bind, Except.bind, pure, Except.pure, hs, show ¬ ((1 : Int) = 0) by decide, if_true, if_false]
  rw [if_neg (by simp; omega), ← v1, hq]

theorem drop_ok {arg : Int} (h : At CE sp s0 g s l 2) (hd : sp + (one g 2 arg).2.1.down ≤ c.N) : Sim CE sp s0 s g l (one g 2 arg) := by
  obtain ⟨e1, i1, r1⟩ := h.s1 (by decide)
  have hC := h.ce
  have hN := c.hN
  have key : ∃ g2, one g 2 arg = ([], g2, none) ∧ g2.ip = g.ip + 1 ∧ g2.off = g.off + 1 ∧
      Rel CE sp s0 g2 ((s.wr 0 (g.ip + 1)).wr 1 (sp + g2.off)) l := by
    rcases hp : G.pop { g with ip := g.ip + 1 } with ⟨x, ls, g1⟩
    cases hh : g.held with
    | cons v r =>
      have E : one g 2 arg = ([], { g with ip := g.ip + 1, held := r }, none) := by simp [one, hh]
      have hp' : G.pop { g with ip := g.ip + 1 } = (v, [], { g with ip := g.ip + 1, held := r }) := by simp [G.pop, hh]
      rw [E] at hd
      obtain ⟨l1, R1, m1, -, -, r2, -, f1, -, -⟩ := pop_ok r1 hC hp' hd
      cases R1
      exact ⟨_, E, rfl, f1, r2⟩
    | nil =>
      have E : one g 2 arg = ([], { g with ip := g.ip + 1, down := g.down + 1 }, none) := by simp [one, hh]
      rw [E] at hd
      have hp' : G.pop { g with ip := g.ip + 1 } = (.t (g.names + 1), [.load (g.names + 1) g.down],
        { g with ip := g.ip + 1, down := g.down + 1, names := g.names + 1 }) := by simp [G.pop, hh]
      obtain ⟨l1, R1, m1, -, -, r2, -, f1, -, -⟩ := pop_ok r1 hC hp' hd
      refine ⟨_, E, rfl, f1, ⟨r2.sp_eq, r2.low, r2.high, ?_, ?_, ?_, r2.code⟩⟩
      · intro a h2 h3; rw [← m1]; exact r2.mem a h2 h3
      · intro i v hv; simp [hh] at hv
      · intro i v hv; simp [hh] at hv
  obtain ⟨g2, E, ei, eo, r2⟩ := key
  rw [E] at hd ⊢
  have hs := r1.sp_eq; have hl := r1.low; have hh := r2.high
  have o0 : G.off { g with ip := g.ip + 1 } = g.off := rfl
  have hle : sp + g2.off ≤ c.N := by simp only [G.off] at *; omega
  refine .on l _ rfl rfl ?_ r2 (by rw [ip_pop i1, ei])
  have fit : checkFit (c := c) (sp + g.off + 1) = .ok (sp + g.off + 1) := by
    unfold checkFit; rw [if_pos]; rw [Cfg.fitsB_iff]; unfold Cfg.fits Cfg.minC Cfg.maxC; omega
  apply wstep_next; rw [e1]; simp only [exec1, bind, Except.bind, pure, Except.pure, hs, o0, fit, show ¬ ((2 : Int) = 0) by decide, show ¬ ((2 : Int) = 1) by decide, if_true, if_false]
  rw [eo]; congr 2; omega

/-- The block has only read so far: leaving it here leaves the model's state. -/
theorem same_state {l1 : L c} {op : Int} (h : At CE sp s0 g s l op) (hm : l1.m = l.m) :
    (l1.m.wr 0 g.ip).wr 1 (sp + g.off) = s :=
  sync h.ip h.rel.sp_eq (fun a h2 h3 => by rw [hm]; exact h.rel.mem a h2 h3)

theorem get_new (e : Env) (n : Nat) (x : Int) : Val.get (e.set n x) (.t n) = x := by simp [Val.get, Env.set]

theorem run_pair (CE sp : Int) (a b : List St) {l l1 : L c} (h : runs CE sp a l = .inl l1) :
    runs CE sp (a ++ b) l = runs CE sp b l1 := by rw [runs_append, h]

theorem mem_tail {a b : List St} {P : Int → Prop} (h : ∀ o ∈ pushesOf (a ++ b), P o) : ∀ o ∈ pushesOf b, P o :=
  fun o ho => h o (by rw [pushesOf_append, List.mem_append]; exact .inr ho)

/-- A push of `v`, whose value is `w`, as the last thing an instruction does. -/
theorem push_last {op : Int} (h : At CE sp s0 g s l op) {r : List St × G × Option End} {pre : List St} {g1 : G} {s1 : Mem c} {l1 : L c}
    {v : Val} (hr : r = (pre ++ (g1.push v).1, (g1.push v).2, none)) (hpre : runs CE sp pre l = .inl l1)
    (r1 : Rel CE sp s0 g1 s1 l1) (hi : s1.rd 0 = g1.ip) (hu : ∀ o ∈ pushesOf r.1, CE ≤ sp + o) (hv : Old g1 v)
    (hh : g1.off ≤ g1.down)
    (hs : ∀ s', S1.push s1 (v.get l1.e) = .ok s' → wstep s = .next s' none) : Sim CE sp s0 s g l r := by
  subst hr
  have hC := h.ce
  obtain ⟨l2, R2, -, hq, r4, i4, d4⟩ := push_ok (v := v) r1 hC rfl (mem_tail hu) hv
  have L4 : CE ≤ sp + (g1.push v).2.off := r4.low
  have hoff : (g1.push v).2.off = g1.off - 1 := by simp only [G.off, G.push, List.length_cons]; push_cast; omega
  have H4 := r1.high
  have hN := c.hR
  have hle : g1.off ≤ g1.down := hh
  rw [hoff] at L4
  refine .on l2 _ (by rw [run_pair _ _ _ _ hpre]; exact R2) rfl (hs _ hq) r4 ?_
  have hz : sp + (g1.push v).2.off ≠ 0 := by rw [hoff]; omega
  have hm : c.inMem (sp + (g1.push v).2.off) := by rw [hoff]; omega
  exact (ip_push hi hz hm).trans i4.symm

theorem off_le (g : G) : g.off ≤ g.down := by simp only [G.off]; omega

theorem fetch_ok {arg : Int} (h : At CE sp s0 g s l 3) (hd : sp + (one g 3 arg).2.1.down ≤ c.N)
    (hu : ∀ o ∈ pushesOf (one g 3 arg).1, CE ≤ sp + o) : Sim CE sp s0 s g l (one g 3 arg) := by
  obtain ⟨e1, i1, r1⟩ := h.s1 (by decide)
  have hC := h.ce
  have hN := c.hR
  rcases hp : G.pop { g with ip := g.ip + 1 } with ⟨x, ls, g1⟩
  have hd1 : sp + g1.down ≤ c.N := by
    refine Int.le_trans (Int.le_of_eq ?_) hd
    simp [one, hp, G.push]
    split
    · rfl
    · split <;> rfl
  obtain ⟨l1, R1, m1, v1, q1, r2, o1, f1, ii, -⟩ := pop_ok r1 hC hp hd1
  have hs := r1.sp_eq
  have ip2 : ((s.wr 0 (g.ip + 1)).wr 1 (sp + g1.off)).rd 0 = g1.ip := by rw [ip_pop i1]; exact ii.symm
  have st (w : Int) (hw : ((s.wr 0 (g.ip + 1)).wr 1 (sp + g1.off)).rd (x.get l1.e) = w) (hm : c.inMem (x.get l1.e)) (s' : Mem c)
      (hs' : S1.push ((s.wr 0 (g.ip + 1)).wr 1 (sp + g1.off)) w = .ok s') : wstep s = .next s' none := by
    apply wstep_next; rw [e1]
    simp only [exec1, show ¬((3 : Int) = 0) by decide, show ¬((3 : Int) = 1) by decide, show ¬((3 : Int) = 2) by decide, if_false, if_true,
      q1, bind, Except.bind, ← v1, hw, hs', pure, Except.pure]
    rw [if_neg (not_not_intro hm)]
  by_cases x0 : x = .k 0
  · refine push_last h (pre := ls) (g1 := g1) (v := .k (g.ip + 1)) (by simp [one, hp, x0]) R1 r2 ip2 hu (by intro n hn; cases hn) (off_le _) ?_
    intro s' hs'
    subst x0
    exact st _ (by simp only [Val.get]; rw [ip2, ii]) (by simp only [Val.get]; omega) s' hs'
  · by_cases x1 : x = .k 1
    · refine push_last h (pre := ls ++ [.getSp (g1.names + 1) g1.off]) (g1 := { g1 with names := g1.names + 1 }) (v := .t (g1.names + 1))
        (l1 := { l1 with e := l1.e.set (g1.names + 1) (sp + g1.off) }) (by simp [one, hp, x1]) (by rw [run_pair _ _ _ _ R1]; rfl)
        (r2.named _) ip2 hu (by intro n hn; cases hn; exact Nat.le_refl _) (off_le _) ?_
      intro s' hs'
      subst x1
      rw [get_new] at hs'
      exact st _ (by simp only [Val.get]; rw [r2.sp_eq]) (by simp only [Val.get]; omega) s' hs'
    · have E : one g 3 arg = ((ls ++ [.plain x g.ip g.off, .fetch (g1.names + 1) x]) ++ (G.push { g1 with names := g1.names + 1 } (.t (g1.names + 1))).1,
          (G.push { g1 with names := g1.names + 1 } (.t (g1.names + 1))).2, none) := by simp [one, hp, x0, x1]
      by_cases hP : Plain c (x.get l1.e)
      · refine push_last h E (l1 := { l1 with e := l1.e.set (g1.names + 1) (l1.m.rd (x.get l1.e)) })
          (by rw [run_pair _ _ _ _ R1]; simp only [runs, St.run]; rw [if_pos hP])
          (r2.named _) ip2 hu (by intro n hn; cases hn; exact Nat.le_refl _) (off_le _) ?_
        intro s' hs'
        rw [get_new, ← r2.mem _ (by omega) (by omega)] at hs'
        exact st _ rfl (by omega) s' hs'
      · refine .early l1 ?_ (same_state h m1)
        rw [E, List.append_assoc, run_pair _ _ _ _ R1]; simp only [List.cons_append, runs, St.run]; rw [if_neg hP]

/-- Two values taken. -/
theorem pop2 {g g1 g2 : G} {s : Mem c} {x v : Val} {ls ls' : List St} (h : Rel CE sp s0 g s l) (hC : 256 ≤ CE)
    (hp : g.pop = (x, ls, g1)) (hp' : g1.pop = (v, ls', g2)) (hd : sp + g2.down ≤ c.N) :
    ∃ l2 s1, runs CE sp ls l = .inl s1 ∧ runs CE sp ls' s1 = .inl l2 ∧ l2.m = l.m ∧ x.get l2.e = s.rd (sp + g.off) ∧
      S1.pop s = .ok (x.get l2.e, s.wr 1 (sp + g1.off)) ∧
      S1.pop (s.wr 1 (sp + g1.off)) = .ok (v.get l2.e, (s.wr 1 (sp + g1.off)).wr 1 (sp + g2.off)) ∧
      Rel CE sp s0 g2 ((s.wr 1 (sp + g1.off)).wr 1 (sp + g2.off)) l2 ∧ Old g2 x ∧ Old g2 v ∧ g2.ip = g.ip := by
  have hd1 : sp + g1.down ≤ c.N := by
    refine Int.le_trans ?_ hd
    unfold G.pop at hp'; split at hp' <;> (obtain ⟨-, -, rfl⟩ := hp'; simp only; omega)
  obtain ⟨l1, R1, m1, v1, q1, r1, o1, f1, i1, n1⟩ := pop_ok h hC hp hd1
  obtain ⟨l2, R2, m2, v2, q2, r2, o2, f2, i2, n2⟩ := pop_ok r1 hC hp' hd
  have hx : x.get l2.e = x.get l1.e := by
    unfold G.pop at hp'
    split at hp'
    · obtain ⟨-, rfl, -⟩ := hp'; cases R2; rfl
    · obtain ⟨-, rfl, -⟩ := hp'; cases R2; exact get_set o1
  refine ⟨l2, l1, R1, R2, m2.trans m1, hx.trans v1, ?_, ?_, r2, fun n hn => Nat.le_trans (o1 n hn) n2, o2, i2.trans i1⟩
  · rw [q1, hx, v1]
  · rw [q2, v2]

/-- A store outside the registers, the code and the values held. -/
theorem Rel.stored {g : G} {s : Mem c} {l : L c} (h : Rel CE sp s0 g s l) (hC : 256 ≤ CE) {a : Int} (v : Int) (hf : Free c CE a)
    (hh : ¬ (0 ≤ a - (sp + g.off) ∧ a - (sp + g.off) < g.held.length)) (hN' : CE ≤ c.N) :
    Rel CE sp s0 g (s.wr a v) { l with m := l.m.wr a v } := by
  have hm : c.inMem a := by omega
  refine ⟨by rw [rd_wr _ _ _ _ hm, if_neg (by omega)]; exact h.sp_eq, h.low, h.high, ?_, ?_, h.names, ?_⟩
  · intro b h2 h3; simp only [rd_wr _ _ _ _ hm, h.mem b h2 h3]
  · intro i w hw
    have hi : i < g.held.length := by
      rcases Nat.lt_or_ge i g.held.length with h | h
      · exact h
      · rw [List.getElem?_eq_none h] at hw; cases hw
    rw [rd_wr _ _ _ _ hm, if_neg (by omega)]; exact h.held i w hw
  · intro b h2 h3; rw [rd_wr _ _ _ _ hm, if_neg (by omega)]; exact h.code b h2 h3

theorem store_ok {arg : Int} (h : At CE sp s0 g s l 4) (hd : sp + (one g 4 arg).2.1.down ≤ c.N) (hN' : CE ≤ c.N) : Sim CE sp s0 s g l (one g 4 arg) := by
  obtain ⟨e1, i1, r1⟩ := h.s1 (by decide)
  have hC := h.ce
  have hN := c.hR
  rcases hp : G.pop { g with ip := g.ip + 1 } with ⟨x, ls, g1⟩
  rcases hp' : g1.pop with ⟨v, ls', g2⟩
  have hg : (one g 4 arg).2.1 = g2 := by
    simp [one, hp, hp']
    split
    · split <;> rfl
    · split
      · rfl
      · split
        · split <;> rfl
        · rfl
  rw [hg] at hd
  obtain ⟨l2, l1, R1, R2, m2, v1, q1, q2, r2, o1, o2, ii⟩ := pop2 r1 hC hp hp' hd
  have R : runs CE sp (ls ++ ls') l = .inl l2 := by rw [run_pair _ _ _ _ R1, R2]
  have ip2 : (((s.wr 0 (g.ip + 1)).wr 1 (sp + g1.off)).wr 1 (sp + g2.off)).rd 0 = g2.ip := by rw [ip_pop (ip_pop i1)]; exact ii.symm
  have st (hm : c.inMem (x.get l2.e)) : wstep s = .next ((((s.wr 0 (g.ip + 1)).wr 1 (sp + g1.off)).wr 1 (sp + g2.off)).wr (x.get l2.e) (v.get l2.e)) none := by
    apply wstep_next; rw [e1]
    simp only [exec1, show ¬((4 : Int) = 0) by decide, show ¬((4 : Int) = 1) by decide, show ¬((4 : Int) = 2) by decide, show ¬((4 : Int) = 3) by decide,
      if_false, if_true, q1, q2, bind, Except.bind, pure, Except.pure]
    rw [if_neg (not_not_intro hm)]
  generalize ((s.wr 0 (g.ip + 1)).wr 1 (sp + g1.off)).wr 1 (sp + g2.off) = s2 at *
  have hms : ∀ a, a ≠ 0 → a ≠ 1 → s2.rd a = l2.m.rd a := r2.mem
  by_cases x0 : x = .k 0
  · subst x0
    have fin : (l2.m.wr 0 (v.get l2.e)).wr 1 (sp + g2.off) = s2.wr 0 (v.get l2.e) := by
      apply sync
      · rw [rd_wr _ _ _ _ (by omega), if_pos rfl]
      · rw [rd_wr _ _ _ _ (by omega), if_neg (by decide)]; exact r2.sp_eq
      · intro a h2 h3; rw [rd_wr _ _ _ _ (by omega), if_neg h2]; exact hms a h2 h3
    cases v with
    | k a =>
      refine .stop l2 (.go g2.off a) (by simp [one, hp, hp', R]) (by simp [one, hp, hp']) (.inl ⟨rfl, .inr ?_⟩) (r2.keeps hC)
      rw [st (by simp only [Val.get]; omega)]; exact congrArg (fun m => Outcome.next m none) fin.symm
    | t a =>
      refine .stop l2 (.goAny g2.off (.t a)) (by simp [one, hp, hp', R]) (by simp [one, hp, hp']) (.inl ⟨rfl, .inr ?_⟩) (r2.keeps hC)
      rw [st (by simp only [Val.get]; omega)]; exact congrArg (fun m => Outcome.next m none) fin.symm
  by_cases x1 : x = .k 1
  · subst x1
    refine .stop l2 (.setSp v (g.ip + 1)) (by simp [one, hp, hp', R]) (by simp [one, hp, hp']) (.inl ⟨rfl, .inr ?_⟩) (r2.keeps hC)
    rw [st (by simp only [Val.get]; omega)]; simp only [Exit.state, End.run]
    congr 1; symm
    apply sync
    · rw [Val.get, rd_wr _ _ _ _ (by omega), if_neg (by decide), ip2, ii]
    · rw [Val.get, rd_wr _ _ _ _ (by omega), if_pos rfl]
    · intro a h2 h3; rw [Val.get, rd_wr _ _ _ _ (by omega), if_neg h3]; exact hms a h2 h3
  have on (hf : Free c CE (x.get l2.e)) (hh : ¬ (0 ≤ x.get l2.e - (sp + g2.off) ∧ x.get l2.e - (sp + g2.off) < g2.held.length))
      (r : List St) (hr : runs CE sp r l = .inl { l2 with m := l2.m.wr (x.get l2.e) (v.get l2.e) }) (he : one g 4 arg = (r, g2, none)) :
      Sim CE sp s0 s g l (one g 4 arg) := by
    rw [he]
    refine .on _ _ hr rfl (st (by omega)) (r2.stored hC _ hf hh hN') ?_
    rw [rd_wr _ _ _ _ (by omega), if_neg (by omega)]; exact ip2
  have hard (he : one g 4 arg = (ls ++ (ls' ++ [.free x g2.off g2.held.length g.ip g.off, .store x v]), g2, none)) :
      Sim CE sp s0 s g l (one g 4 arg) := by
    by_cases hf : Free c CE (x.get l2.e) ∧ ¬ (0 ≤ x.get l2.e - (sp + g2.off) ∧ x.get l2.e - (sp + g2.off) < g2.held.length)
    · refine on hf.1 hf.2 _ ?_ he
      rw [← List.append_assoc, run_pair _ _ _ _ R]; simp only [runs, St.run]; rw [if_pos hf]
    · refine .early l2 ?_ (same_state h m2)
      rw [he, ← List.append_assoc, run_pair _ _ _ _ R]; simp only [runs, St.run]; rw [if_neg hf]
  cases x with
  | t n => exact hard (by simp [one, hp, hp'])
  | k a =>
    by_cases ha : 2 ≤ a ∧ a < 256
    · have hl := r2.low
      refine on (.inr ha) (by simp only [Val.get]; omega) (ls ++ (ls' ++ [.low a v])) ?_ ?_
      · rw [← List.append_assoc, run_pair _ _ _ _ R]; rfl
      · simp only [Val.k.injEq] at x0 x1; simp [one, hp, hp', ha, x0, x1]
    · refine hard ?_
      simp only [Val.k.injEq] at x0 x1; simp [one, hp, hp', ha, x0, x1]

theorem branch_ok {arg : Int} (h : At CE sp s0 g s l 5) (ha : s.rd (g.ip + 1) = arg) (h2 : c.inMem (g.ip + 1))
    (hd : sp + (one g 5 arg).2.1.down ≤ c.N) : Sim CE sp s0 s g l (one g 5 arg) := by
  obtain ⟨e1, i1, r1⟩ := h.s1 (by decide)
  have hC := h.ce
  have hN := c.hR
  have hlo := h.lo
  rcases hp : G.pop { g with ip := g.ip + 1 } with ⟨x, ls, g1⟩
  have hp2 : G.pop { g with ip := g.ip + 2 } = (x, ls, { g1 with ip := g.ip + 2 }) := by
    unfold G.pop at hp ⊢; simp only at hp ⊢; split at hp <;> (obtain ⟨rfl, rfl, rfl⟩ := hp; simp_all)
  have E : one g 5 arg = (ls, { g1 with ip := g.ip + 2 }, some (.branch g1.off x arg (g.ip + 2))) := by simp [one, hp2, G.off]
  rw [E] at hd ⊢
  obtain ⟨l1, R1, m1, v1, q1, r2, o1, f1, ii, -⟩ := pop_ok r1 hC hp hd
  have ip2 := ip_pop (p := sp + g1.off) i1
  have q2 := operand_eq ip2 h2
  have cell : ((s.wr 0 (g.ip + 1)).wr 1 (sp + g1.off)).rd (g.ip + 1) = arg := by
    rw [rd_wr _ _ _ _ (by omega), if_neg (by omega), rd_wr _ _ _ _ (by omega), if_neg (by omega), ha]
  rw [cell] at q2
  refine .stop l1 _ R1 rfl (.inl ⟨rfl, .inr ?_⟩) (r2.keeps hC)
  apply wstep_next; rw [e1]
  simp only [exec1, show ¬((5 : Int) = 0) by decide, show ¬((5 : Int) = 1) by decide, show ¬((5 : Int) = 2) by decide, show ¬((5 : Int) = 3) by decide,
    show ¬((5 : Int) = 4) by decide, if_false, if_true, q1, q2, bind, Except.bind, pure, Except.pure, ← v1]
  simp only [Exit.state, End.run]
  congr 1; symm
  have h0 : c.inMem 0 := by omega
  have hs := r2.sp_eq
  have hms : ∀ a, a ≠ 0 → a ≠ 1 → ((s.wr 0 (g.ip + 1)).wr 1 (sp + g1.off)).rd a = l1.m.rd a := r2.mem
  split
  · refine sync ?_ ?_ ?_
    · rw [rd_wr _ _ _ _ h0, if_pos rfl]
    · rw [rd_wr _ _ _ _ h0, if_neg (by decide), rd_wr _ _ _ _ h0, if_neg (by decide)]; exact hs
    · intro a h3 h4; rw [rd_wr _ _ _ _ h0, if_neg h3, rd_wr _ _ _ _ h0, if_neg h3]; exact hms a h3 h4
  · refine sync ?_ ?_ ?_
    · rw [rd_wr _ _ _ _ h0, if_pos rfl]; omega
    · rw [rd_wr _ _ _ _ h0, if_neg (by decide)]; exact hs
    · intro a h3 h4; rw [rd_wr _ _ _ _ h0, if_neg h3]; exact hms a h3 h4

theorem halt_ok {arg : Int} (h : At CE sp s0 g s l 7) : Sim CE sp s0 s g l (one g 7 arg) := by
  obtain ⟨e1, i1, r1⟩ := h.s1 (by decide)
  refine .stop l (.halt (g.ip + 1) g.off) (by simp [one, runs]) (by simp [one]) (.inr ⟨rfl, ?_⟩) (h.rel.keeps h.ce)
  apply wstep_halt; rw [e1]
  simp only [exec1, show ¬((7 : Int) = 0) by decide, show ¬((7 : Int) = 1) by decide, show ¬((7 : Int) = 2) by decide, show ¬((7 : Int) = 3) by decide,
    show ¬((7 : Int) = 4) by decide, show ¬((7 : Int) = 5) by decide, show ¬((7 : Int) = 6) by decide, if_false, if_true, pure, Except.pure]
  simp only [Exit.state, End.run]
  congr 1; symm
  exact sync i1 r1.sp_eq r1.mem

/-! ## HOST -/

def fop (id : Int) (a b : Int) : Except Fault Int :=
  if id = 0 then checkFit (c := c) (a + b) else if id = 1 then checkFit (c := c) (a - b) else if id = 2 then checkFit (c := c) (a * b)
  else if id = 3 then (if b = 0 then .error .divZero else checkFit (c := c) (a.tdiv b))
  else if id = 4 then (if b = 0 then .error .divZero else if a = c.minC ∧ b = -1 then .error .overflow else .ok (a.tmod b))
  else .ok (arith c id a b)

theorem host_two {id : Int} (s : Mem c) (h : 0 ≤ id ∧ id ≤ 11) (h5 : id ≠ 5) :
    host id s = (fun s => .next s none) <$> binop s (fop (c := c) id) := by
  have : id = 0 ∨ id = 1 ∨ id = 2 ∨ id = 3 ∨ id = 4 ∨ id = 6 ∨ id = 7 ∨ id = 8 ∨ id = 9 ∨ id = 10 ∨ id = 11 := by omega
  rcases this with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> rfl

theorem fit_cases (v : Int) : checkFit (c := c) v = .ok (wrap c v) ∨ checkFit (c := c) v = .error .overflow := by
  unfold checkFit
  split
  · exact .inl (by rw [wrap_fits (Cfg.fitsB_iff.mp ‹_›)])
  · exact .inr rfl

theorem fit_same (v : Int) : checkFit (c := c) v = .ok v ∨ checkFit (c := c) v = .error .overflow := by
  unfold checkFit; split
  · exact .inl rfl
  · exact .inr rfl

theorem fop_cases {id a b : Int} (hb : id = 3 ∨ id = 4 → ¬ (b = 0 ∨ b = -1)) :
    fop (c := c) id a b = .ok (arith c id a b) ∨ fop (c := c) id a b = .error .overflow := by
  by_cases h0 : id = 0
  · subst h0; exact fit_cases (a + b)
  by_cases h1 : id = 1
  · subst h1; exact fit_cases (a - b)
  by_cases h2 : id = 2
  · subst h2; exact fit_cases (a * b)
  by_cases h3 : id = 3
  · subst h3
    have n : ¬ b = 0 := fun h => hb (.inl rfl) (.inl h)
    have e : fop (c := c) 3 a b = checkFit (c := c) (a.tdiv b) := by
      unfold fop; rw [if_neg (by decide), if_neg (by decide), if_neg (by decide), if_pos rfl, if_neg n]
    rw [e]; exact fit_same _
  by_cases h4 : id = 4
  · subst h4
    have n : ¬ b = 0 := fun h => hb (.inr rfl) (.inl h)
    have n' : ¬ (a = c.minC ∧ b = -1) := fun h => hb (.inr rfl) (.inr h.2)
    left
    unfold fop; rw [if_neg (by decide), if_neg (by decide), if_neg (by decide), if_neg (by decide), if_pos rfl, if_neg n, if_neg n']; rfl
  · left; unfold fop; rw [if_neg h0, if_neg h1, if_neg h2, if_neg h3, if_neg h4]

theorem At.host {arg : Int} (h : At CE sp s0 g s l 6) (ha : s.rd (g.ip + 1) = arg) (h2 : c.inMem (g.ip + 1)) :
    step s = match S1.host arg ((s.wr 0 (g.ip + 1)).wr 0 (g.ip + 2)) with | .ok o => o | .error f => .fault f none := by
  obtain ⟨e1, -, -⟩ := h.s1 (by decide)
  obtain ⟨e2, -, -⟩ := h.s2 ha h2
  have e3 (t : Mem c) : exec1 6 t = (operand t >>= fun x => S1.host x.1 x.2) := rfl
  rw [e1, e3, e2]; rfl

theorem guard_run (CE sp : Int) (id : Int) (y : Val) (a off : Int) (l : L c) :
    runs CE sp (guard id y a off) l = if (id = 3 ∨ id = 4) ∧ (y.get l.e = 0 ∨ y.get l.e = -1) then .inr (l, a, off) else .inl l := by
  unfold guard
  by_cases h : id = 3 ∨ id = 4
  · cases y with
    | t n => by_cases hy : l.e n = 0 ∨ l.e n = -1 <;> simp [h, hy, runs, St.run, Val.get]
    | k b => by_cases hy : b = 0 ∨ b = -1 <;> simp [h, hy, runs, St.run, Val.get]
  · simp [h, runs]

theorem two_ok {arg : Int} (h : At CE sp s0 g s l 6) (ha : s.rd (g.ip + 1) = arg) (h2 : c.inMem (g.ip + 1)) (hr : 0 ≤ arg ∧ arg ≤ 11) (h5 : arg ≠ 5)
    (hd : sp + (one g 6 arg).2.1.down ≤ c.N) (hu : ∀ o ∈ pushesOf (one g 6 arg).1, CE ≤ sp + o) : Sim CE sp s0 s g l (one g 6 arg) := by
  have e1 := h.host ha h2
  obtain ⟨-, i1, r1⟩ := h.s2 ha h2
  have hC := h.ce
  rcases hp : G.pop { g with ip := g.ip + 2 } with ⟨y, ls, g1⟩
  rcases hp' : g1.pop with ⟨x, ls', g2⟩
  have E : one g 6 arg = ((ls ++ (ls' ++ (guard arg y g.ip g.off ++ [.bin (g2.names + 1) arg x y]))) ++ (G.push { g2 with names := g2.names + 1 } (.t (g2.names + 1))).1,
      (G.push { g2 with names := g2.names + 1 } (.t (g2.names + 1))).2, none) := by
    simp [one, hp, hp', h5, hr]
  have hd2 : sp + g2.down ≤ c.N := by rw [E] at hd; exact hd
  obtain ⟨l2, l1, R1, R2, m2, v1, q1, q2, r2, o1, o2, ii⟩ := pop2 r1 hC hp hp' hd2
  have R : runs CE sp (ls ++ ls') l = .inl l2 := by rw [run_pair _ _ _ _ R1, R2]
  have G1 := guard_run CE sp arg y g.ip g.off l2
  by_cases bad : (arg = 3 ∨ arg = 4) ∧ (y.get l2.e = 0 ∨ y.get l2.e = -1)
  · refine .early l2 ?_ (same_state h m2)
    rw [E, ← List.append_assoc ls, List.append_assoc (ls ++ ls'), run_pair _ _ _ _ R, List.append_assoc (guard _ _ _ _), runs_append, G1, if_pos bad]
  rw [if_neg bad] at G1
  rw [host_two _ hr h5] at e1
  simp only [binop, q1, q2, bind, Except.bind] at e1
  refine push_last h E (l1 := { l2 with e := l2.e.set (g2.names + 1) (arith c arg (x.get l2.e) (y.get l2.e)) })
    (by rw [← List.append_assoc ls, run_pair _ _ _ _ R, runs_append, G1]; rfl)
    (r2.named _) (by rw [ip_pop (ip_pop i1)]; exact ii.symm) hu (by intro n hn; cases hn; exact Nat.le_refl _) (off_le _) ?_
  intro s' hs'
  rw [get_new] at hs'
  rcases fop_cases (c := c) (id := arg) (a := x.get l2.e) (b := y.get l2.e) (fun h3 hb => bad ⟨h3, hb⟩) with hf | hf
  · apply wstep_next; rw [e1, hf]; simp only [hs']; rfl
  · rw [wstep_over (x := none) (by rw [e1, hf]; rfl)]
    have : arg = 0 ∨ arg = 1 ∨ arg = 2 ∨ arg = 3 := by
      have four : arg ≠ 4 := by
        rintro rfl
        have n : ¬ y.get l2.e = 0 := fun h => bad ⟨.inr rfl, .inl h⟩
        have n' : ¬ (x.get l2.e = c.minC ∧ y.get l2.e = -1) := fun h => bad ⟨.inr rfl, .inr h.2⟩
        unfold fop at hf
        rw [if_neg (by decide), if_neg (by decide), if_neg (by decide), if_neg (by decide), if_pos rfl, if_neg n, if_neg n'] at hf
        cases hf
      rcases Int.lt_or_le arg 4 with h | h
      · omega
      · unfold fop at hf
        rw [if_neg (by omega), if_neg (by omega), if_neg (by omega), if_neg (by omega), if_neg four] at hf
        cases hf
    unfold wrapStep
    simp only [h.ip, h.op, ha]
    rcases this with rfl | rfl | rfl | rfl
    · simp only [binop, q1, q2, bind, Except.bind]; exact congrArg (fun r => match (generalizing := false) (Functor.map (fun s => Outcome.next s none) r : Except Fault (Outcome c)) with | .ok o => o | .error f => .fault f none) hs'
    · simp only [binop, q1, q2, bind, Except.bind]; exact congrArg (fun r => match (generalizing := false) (Functor.map (fun s => Outcome.next s none) r : Except Fault (Outcome c)) with | .ok o => o | .error f => .fault f none) hs'
    · simp only [binop, q1, q2, bind, Except.bind]; exact congrArg (fun r => match (generalizing := false) (Functor.map (fun s => Outcome.next s none) r : Except Fault (Outcome c)) with | .ok o => o | .error f => .fault f none) hs'
    · have n : ¬ y.get l2.e = -1 := fun h => bad ⟨.inl rfl, .inr h⟩
      simp only [binop, q1, q2, bind, Except.bind, if_neg n]; exact congrArg (fun r => match (generalizing := false) (Functor.map (fun s => Outcome.next s none) r : Except Fault (Outcome c)) with | .ok o => o | .error f => .fault f none) hs'

theorem neg_ok (h : At CE sp s0 g s l 6) (ha : s.rd (g.ip + 1) = 5) (h2 : c.inMem (g.ip + 1))
    (hd : sp + (one g 6 5).2.1.down ≤ c.N) (hu : ∀ o ∈ pushesOf (one g 6 5).1, CE ≤ sp + o) : Sim CE sp s0 s g l (one g 6 5) := by
  have e1 := h.host ha h2
  obtain ⟨-, i1, r1⟩ := h.s2 ha h2
  have hC := h.ce
  rcases hp : G.pop { g with ip := g.ip + 2 } with ⟨x, ls, g1⟩
  have E : one g 6 5 = ((ls ++ [.neg (g1.names + 1) x]) ++ (G.push { g1 with names := g1.names + 1 } (.t (g1.names + 1))).1,
      (G.push { g1 with names := g1.names + 1 } (.t (g1.names + 1))).2, none) := by simp [one, hp]
  have hd2 : sp + g1.down ≤ c.N := by rw [E] at hd; exact hd
  obtain ⟨l1, R1, m1, v1, q1, r2, o1, f1, ii, -⟩ := pop_ok r1 hC hp hd2
  simp only [S1.host, show ¬((5 : Int) = 0) by decide, show ¬((5 : Int) = 1) by decide, show ¬((5 : Int) = 2) by decide, show ¬((5 : Int) = 3) by decide,
    show ¬((5 : Int) = 4) by decide, if_false, if_true, q1, bind, Except.bind, ← v1, pure, Except.pure] at e1
  refine push_last h E (l1 := { l1 with e := l1.e.set (g1.names + 1) (wrap c (0 - x.get l1.e)) })
    (by rw [run_pair _ _ _ _ R1]; rfl)
    (r2.named _) (by rw [ip_pop i1]; exact ii.symm) hu (by intro n hn; cases hn; exact Nat.le_refl _) (off_le _) ?_
  intro s' hs'
  rw [get_new, Int.zero_sub] at hs'
  rcases fit_cases (c := c) (-x.get l1.e) with hf | hf
  · apply wstep_next; rw [e1, hf]; simp only [hs']
  · rw [wstep_over (x := none) (by rw [e1, hf])]
    unfold wrapStep
    simp only [h.ip, h.op, ha, ne_eq, not_true, show ¬((6 : Int) = 2) by decide, show ¬((5 : Int) = 0) by decide, show ¬((5 : Int) = 1) by decide, show ¬((5 : Int) = 2) by decide,
      show ¬((5 : Int) = 3) by decide, if_false, if_true, q1, bind, Except.bind, ← v1, hs', pure, Except.pure]

theorem host_ok {arg : Int} (h : At CE sp s0 g s l 6) (ha : s.rd (g.ip + 1) = arg) (h2 : c.inMem (g.ip + 1))
    (hd : sp + (one g 6 arg).2.1.down ≤ c.N) (hu : ∀ o ∈ pushesOf (one g 6 arg).1, CE ≤ sp + o) : Sim CE sp s0 s g l (one g 6 arg) := by
  by_cases h5 : arg = 5
  · subst h5; exact neg_ok h ha h2 hd hu
  by_cases hr : 0 ≤ arg ∧ arg ≤ 11
  · exact two_ok h ha h2 hr h5 hd hu
  · refine .stop l (.handOver g.ip g.off) (by simp [one, h5, hr, runs]) (by simp [one, h5, hr]) (.inl ⟨rfl, .inl ⟨rfl, ?_⟩⟩) (h.rel.keeps h.ce)
    exact same_state h rfl

/-- Any instruction inside a block. -/
theorem one_ok {op arg : Int} (h : At CE sp s0 g s l op) (h7 : 0 ≤ op ∧ op ≤ 7) (ha : op = 0 ∨ op = 5 ∨ op = 6 → s.rd (g.ip + 1) = arg ∧ c.inMem (g.ip + 1))
    (hN' : CE ≤ c.N) (hd : sp + (one g op arg).2.1.down ≤ c.N) (hu : ∀ o ∈ pushesOf (one g op arg).1, CE ≤ sp + o) : Sim CE sp s0 s g l (one g op arg) := by
  have : op = 0 ∨ op = 1 ∨ op = 2 ∨ op = 3 ∨ op = 4 ∨ op = 5 ∨ op = 6 ∨ op = 7 := by omega
  rcases this with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  · exact lit_ok h (ha (by simp)).1 (ha (by simp)).2 hu
  · exact dup_ok h hd hu
  · exact drop_ok h hd
  · exact fetch_ok h hd hu
  · exact store_ok h hd hN'
  · exact branch_ok h (ha (by simp)).1 (ha (by simp)).2 hd
  · exact host_ok h (ha (by simp)).1 (ha (by simp)).2 hd hu
  · exact halt_ok h
end

/-! ## A whole block -/

theorem pop_down (g : G) : g.down ≤ g.pop.2.2.down ∧ g.pop.2.2.ip = g.ip := by
  unfold G.pop; split <;> simp

theorem one_goes (g : G) (op arg : Int) : g.down ≤ (one g op arg).2.1.down ∧
    ((one g op arg).2.2 = none → (one g op arg).2.1.ip = g.ip + if op = 0 ∨ op = 5 ∨ op = 6 then 2 else 1) := by
  generalize hz : (if op = 0 ∨ op = 5 ∨ op = 6 then (2 : Int) else 1) = z
  unfold one
  simp only [hz]
  have p1 := pop_down { g with ip := g.ip + z }
  have p2 := pop_down (G.pop { g with ip := g.ip + z }).2.2
  simp only at p1
  have two : g.down ≤ (G.pop (G.pop { g with ip := g.ip + z }).2.2).2.2.down := Nat.le_trans p1.1 p2.1
  have ip2 : (G.pop (G.pop { g with ip := g.ip + z }).2.2).2.2.ip = g.ip + z := p2.2.trans p1.2
  by_cases o0 : op = 0
  · simp only [if_pos o0, G.push]; exact ⟨Nat.le_refl _, fun _ => trivial⟩
  by_cases o1 : op = 1
  · simp only [if_neg o0, if_pos o1, G.push]; exact ⟨p1.1, fun _ => p1.2⟩
  by_cases o2 : op = 2
  · simp only [if_neg o0, if_neg o1, if_pos o2]
    split
    · exact ⟨Nat.le_refl _, fun _ => rfl⟩
    · exact ⟨Nat.le_succ _, fun _ => rfl⟩
  by_cases o3 : op = 3
  · simp only [if_neg o0, if_neg o1, if_neg o2, if_pos o3, G.push]
    split
    · exact ⟨p1.1, fun _ => p1.2⟩
    · split <;> exact ⟨p1.1, fun _ => p1.2⟩
  by_cases o4 : op = 4
  · simp only [if_neg o0, if_neg o1, if_neg o2, if_neg o3, if_pos o4]
    split
    · split <;> exact ⟨two, fun _ => ip2⟩
    · split
      · exact ⟨two, fun _ => ip2⟩
      · split
        · split <;> exact ⟨two, fun _ => ip2⟩
        · exact ⟨two, fun _ => ip2⟩
  by_cases o5 : op = 5
  · simp only [if_neg o0, if_neg o1, if_neg o2, if_neg o3, if_neg o4, if_pos o5]; exact ⟨p1.1, fun _ => p1.2⟩
  by_cases o6 : op = 6
  · simp only [if_neg o0, if_neg o1, if_neg o2, if_neg o3, if_neg o4, if_neg o5, if_pos o6, G.push]
    split
    · exact ⟨p1.1, fun _ => p1.2⟩
    · split
      · exact ⟨two, fun _ => ip2⟩
      · exact ⟨Nat.le_refl _, fun _ => rfl⟩
  · simp only [if_neg o0, if_neg o1, if_neg o2, if_neg o3, if_neg o4, if_neg o5, if_neg o6]; exact ⟨Nat.le_refl _, fun h => by simp at h⟩

theorem block_down (more : Bool) (n : Nat) (g : G) (cells : List Int) : g.down ≤ (block more n g cells).2.1.down := by
  induction n generalizing g cells with
  | zero => exact Nat.le_refl _
  | succ n ih =>
    have on (op arg : Int) (rest : List Int) : g.down ≤ (follow (one g op arg) (fun g => block more n g rest)).2.1.down := by
      have h := (one_goes g op arg).1
      rcases he : one g op arg with ⟨l, g', e⟩
      rw [he] at h
      cases e with
      | some e => exact h
      | none => exact Nat.le_trans h (ih g' rest)
    cases cells with
    | nil => exact Nat.le_refl _
    | cons op rest =>
      unfold block; simp only
      split
      · cases rest with
        | nil => exact Nat.le_refl _
        | cons arg rest => exact on _ _ _
      · split
        · exact on _ _ _
        · exact Nat.le_refl _

/-- What a block may do, against `wexec`, the model run for some number of steps from `s`: the
state it leaves is the model's after that many steps, or both halt with it.  And the code
region of C's M is that of `s0`.  `ne`, that the block has an instruction: unless it hands
over, it does at least one. -/
def Right (CE : Int) (s0 : Mem c) (ne : Prop) (x : Exit c) (s : Mem c) : Prop :=
  (∃ n, (x.halted = false ∧ (x.slow = false → ne → 1 ≤ n) ∧ wexec n s = .running x.state []) ∨ (x.halted = true ∧ wexec n s = .halted x.state [])) ∧ Keeps CE s0 x.m

theorem Leaves.right {CE : Int} {s0 : Mem c} {ne : Prop} {x : Exit c} {s : Mem c} (h : Leaves x s) (k : Keeps CE s0 x.m) : Right CE s0 ne x s := by
  refine ⟨?_, k⟩
  rcases h with ⟨h, ⟨hs, h'⟩ | h'⟩ | ⟨h, h'⟩
  · exact ⟨0, .inl ⟨h, (fun (e : x.slow = false) => absurd (hs.symm.trans e) (by decide)), by rw [h']; rfl⟩⟩
  · exact ⟨1, .inl ⟨h, fun _ _ => Nat.le_refl 1, by simp only [wexec, h']; rfl⟩⟩
  · exact ⟨1, .inr ⟨h, by simp only [wexec, h']⟩⟩

theorem Right.next {CE : Int} {s0 : Mem c} {ne : Prop} {x : Exit c} {s s' : Mem c} {ne' : Prop} (h : Right CE s0 ne' x s') (hs : wstep s = .next s' none) : Right CE s0 ne x s := by
  obtain ⟨⟨n, h⟩, k⟩ := h
  refine ⟨⟨n + 1, ?_⟩, k⟩
  simp only [wexec, hs, Option.toList]
  rcases h with ⟨h, -, h'⟩ | ⟨h, h'⟩
  · exact .inl ⟨h, fun _ _ => Nat.le_add_left 1 n, by rw [h']; rfl⟩
  · exact .inr ⟨h, by rw [h']; rfl⟩

theorem End.run_m (e : End) (sp : Int) (l : L c) : (e.run sp l).m = l.m := by cases e <;> rfl

/-- The statements and the end, without BEGIN. -/
def leave (CE sp : Int) (l : List St) (e : End) (x : L c) : Exit c :=
  match runs CE sp l x with
  | .inl l => e.run sp l
  | .inr (l, a, off) => ⟨false, true, a, sp + off, l.m⟩

theorem leave_inl {CE sp : Int} {ls : List St} {e : End} {l l' : L c} (h : runs CE sp ls l = .inl l') : leave CE sp ls e l = e.run sp l' := by
  unfold leave; rw [h]
theorem leave_inr {CE sp a off : Int} {ls : List St} {e : End} {l l' : L c} (h : runs CE sp ls l = .inr (l', a, off)) :
    leave CE sp ls e l = ⟨false, true, a, sp + off, l'.m⟩ := by unfold leave; rw [h]

theorem block_ok (more : Bool) (n : Nat) {CE sp : Int} {s0 s : Mem c} {g : G} {l : L c} {cells : List Int}
    (h : Rel CE sp s0 g s l) (hi : s.rd 0 = g.ip) (hC : 256 ≤ CE) (hN' : CE ≤ c.N) (lo : 256 ≤ g.ip) (hi' : g.ip + cells.length ≤ CE)
    (hc : ∀ (i : Nat) v, cells[i]? = some v → s0.rd (g.ip + i) = v)
    (hd : sp + (block more n g cells).2.1.down ≤ c.N) (hu : ∀ o ∈ pushesOf (block more n g cells).1, CE ≤ sp + o) :
    Right CE s0 (cells ≠ []) (leave CE sp (block more n g cells).1 (block more n g cells).2.2 l) s := by
  induction n generalizing s g l cells with
  | zero =>
    refine Leaves.right (x := ⟨false, true, g.ip, sp + g.off, l.m⟩) (.inl ⟨rfl, .inl ⟨rfl, sync hi h.sp_eq h.mem⟩⟩) (h.keeps hC)
  | succ n ih =>
    have here (e : End) (he : e.run sp l = ⟨false, true, g.ip, sp + g.off, l.m⟩) : Right CE s0 (cells ≠ []) (leave CE sp [] e l) s := by
      have : leave CE sp [] e l = ⟨false, true, g.ip, sp + g.off, l.m⟩ := he
      rw [this]
      exact Leaves.right (.inl ⟨rfl, .inl ⟨rfl, sync hi h.sp_eq h.mem⟩⟩) (h.keeps hC)
    have on (op arg : Int) (rest : List Int) (h7 : 0 ≤ op ∧ op ≤ 7) (ho : s.rd g.ip = op)
        (ha : op = 0 ∨ op = 5 ∨ op = 6 → s.rd (g.ip + 1) = arg ∧ c.inMem (g.ip + 1)) (hlt : g.ip < CE)
        (hr : g.ip + (if op = 0 ∨ op = 5 ∨ op = 6 then (2 : Int) else 1) + rest.length ≤ CE)
        (hcr : ∀ (i : Nat) v, rest[i]? = some v → s0.rd (g.ip + (if op = 0 ∨ op = 5 ∨ op = 6 then (2 : Int) else 1) + i) = v)
        (r : List St × G × End)
        (hb : r = follow (one g op arg) (fun g => block more n g rest))
        (hd : sp + r.2.1.down ≤ c.N) (hu : ∀ o ∈ pushesOf r.1, CE ≤ sp + o) :
        Right CE s0 (cells ≠ []) (leave CE sp r.1 r.2.2 l) s := by
      have A : At CE sp s0 g s l op := ⟨h, hi, ho, hC, by omega, by omega⟩
      have hg := one_goes g op arg
      have hone := one_ok (arg := arg) A h7 ha hN'
      have same_code {m : Mem c} (hS : (m.wr 0 g.ip).wr 1 (sp + g.off) = s) : Keeps CE s0 m := by
        intro a h1 h2
        have := c.hR
        have k := h.code a h1 h2
        rw [← hS, rd_wr _ _ _ _ (by omega), if_neg (by omega), rd_wr _ _ _ _ (by omega), if_neg (by omega)] at k
        exact k
      rcases hq : one g op arg with ⟨ls, g', e⟩
      rw [hq] at hb hg hone
      cases e with
      | some e =>
        subst hb
        cases hone hd hu with
        | early l' hR hS => 
          rw [show leave CE sp (follow (ls, g', some e) _).1 _ l = _ from leave_inr hR]; exact Leaves.right (.inl ⟨rfl, .inl ⟨rfl, hS⟩⟩) (same_code hS)
        | on l' s' _ hn => cases hn
        | stop l' e' hR he hL hK => 
          cases he; rw [show leave CE sp (follow (ls, g', some e) _).1 _ l = _ from leave_inl hR]; exact Leaves.right hL (by rw [End.run_m]; exact hK)
      | none =>
        subst hb
        have hd' := block_down more n g' rest
        have hd : sp + (block more n g' rest).2.1.down ≤ c.N := hd
        have hu : ∀ o ∈ pushesOf (ls ++ (block more n g' rest).1), CE ≤ sp + o := hu
        show Right CE s0 (cells ≠ []) (leave CE sp (ls ++ (block more n g' rest).1) (block more n g' rest).2.2 l) s
        have hone := hone (by show sp + (g'.down : Int) ≤ c.N; omega) (fun o ho => hu o (by rw [pushesOf_append, List.mem_append]; exact .inl ho))
        cases hone with
        | early l' hR hS => 
          rw [leave_inr (by rw [runs_append, show runs CE sp ls l = _ from hR])]; exact Leaves.right (.inl ⟨rfl, .inl ⟨rfl, hS⟩⟩) (same_code hS)
        | on l' s' hR _ hs hrel hip =>
          have hp := hg.2 rfl
          have hR : runs CE sp ls l = .inl l' := hR
          have hrel : Rel CE sp s0 g' s' l' := hrel
          have hip : s'.rd 0 = g'.ip := hip
          have hp : g'.ip = _ := hp
          have := ih hrel hip (by rw [hp]; split <;> omega) (by rw [hp]; exact hr) (by rw [hp]; exact hcr) hd (mem_tail hu)
          refine Right.next (ne' := rest ≠ []) ?_ hs
          simp only [leave] at this ⊢
          rw [runs_append, hR]; exact this
        | stop l' e' _ he _ _ => cases he
    have cell (i : Nat) (v : Int) (hv : cells[i]? = some v) : s.rd (g.ip + i) = v := by
      have : i < cells.length := by
        rcases Nat.lt_or_ge i cells.length with h | h
        · exact h
        · rw [List.getElem?_eq_none h] at hv; cases hv
      rw [h.code _ (by omega) (by omega)]; exact hc i v hv
    cases cells with
    | nil =>
      cases more
      · exact here _ rfl
      · refine ⟨⟨0, .inl ⟨rfl, fun _ hne => absurd rfl hne, ?_⟩⟩, h.keeps hC⟩
        show Result.running s [] = _
        congr 1; exact (sync hi h.sp_eq h.mem).symm
    | cons op rest =>
      have h0 : s.rd g.ip = op := by have := cell 0 op rfl; simpa using this
      simp only [List.length_cons] at hi'
      by_cases two : op = 0 ∨ op = 5 ∨ op = 6
      · cases rest with
        | nil =>
          have e : block more (n + 1) g [op] = ([], g, .handOver g.ip g.off) := by simp only [block, if_pos two]
          rw [e]; exact here _ rfl
        | cons arg rest =>
          simp only [List.length_cons] at hi'
          refine on op arg rest (by omega) h0 (fun _ => ⟨by simpa using cell 1 arg rfl, by omega⟩) (by omega) (by rw [if_pos two]; omega) ?_ _ ?_ hd hu
          · intro i v hv; rw [if_pos two]
            have := hc (i + 2) v (by simpa using hv)
            rw [← this]; congr 1; push_cast; omega
          · simp only [block, if_pos two]
      · by_cases h7 : 0 ≤ op ∧ op ≤ 7
        · refine on op 0 rest h7 h0 (fun h => absurd h two) (by omega) (by rw [if_neg two]; omega) ?_ _ ?_ hd hu
          · intro i v hv; rw [if_neg two]
            have := hc (i + 1) v (by simpa using hv)
            rw [← this]; congr 1; push_cast; omega
          · simp only [block, if_neg two, if_pos h7]
        · have e : block more (n + 1) g (op :: rest) = ([], g, .handOver g.ip g.off) := by simp only [block, if_neg two, if_neg h7]
          rw [e]; exact here _ rfl

theorem upOf_ok (l : List St) : ∀ o ∈ pushesOf l, -o ≤ (upOf l : Int) := by
  unfold upOf
  generalize pushesOf l = p
  induction p with
  | nil => simp
  | cons a r ih =>
    intro o ho
    simp only [List.foldr_cons]
    rcases List.mem_cons.mp ho with rfl | ho
    · omega
    · have := ih o ho; omega

/-- **A translated block is right.**

`CE` is CODE_END.  Let `s` be any state of the model whose IP is the block's address and in which the
cells of the block are those it was made from (s1_aot.c compares them).  Let `m` be C's M, which
may be old in cells 0 and 1 but nowhere else, `e` whatever the C variables hold before they are set, and
the C variable `sp` the stack pointer.  Then what the block leaves, by any of its ways out, is the state of the
model after some number of steps from `s`, all of M included; it returns only where the model halts;
and it has written nothing between 256 and CE, so every block that could run before still can.
`c` is any size of memory and any width of a cell. -/
theorem block_correct (more : Bool) (start : Int) (cells : List Int) (CE : Int) (s m : Mem c) (e : Env)
    (hC : 256 ≤ CE) (hN : CE ≤ c.N) (lo : 256 ≤ start) (hi : start + cells.length ≤ CE)
    (ip : s.rd 0 = start) (old : ∀ a, a ≠ 0 → a ≠ 1 → s.rd a = m.rd a)
    (same : ∀ (i : Nat) v, cells[i]? = some v → s.rd (start + i) = v) :
    Right CE s (cells ≠ []) ((translate more start cells).run CE (s.rd 1) ⟨e, m⟩) s := by
  unfold Block.run
  split
  · rename_i hb
    have hb : CE + (upOf (block more (cells.length + 1) ⟨start, [], 0, 0⟩ cells).1 : Int) ≤ s.rd 1 ∧
      s.rd 1 ≤ c.N - ((block more (cells.length + 1) ⟨start, [], 0, 0⟩ cells).2.1.down : Int) := hb
    have R : Rel CE (s.rd 1) s ⟨start, [], 0, 0⟩ s ⟨e, m⟩ := by
      refine ⟨by simp [G.off], by simp [G.off]; omega, by simp; omega, old, ?_, ?_, fun _ _ _ => rfl⟩
      · intro i v hv; simp at hv
      · intro i n hv; simp at hv
    exact block_ok more (cells.length + 1) R ip hC hN lo hi same (by omega)
      (fun o ho => by have := upOf_ok _ o ho; omega)
  · exact Leaves.right (.inl ⟨rfl, .inl ⟨rfl, sync ip rfl old⟩⟩) (fun a _ _ => (old a (by omega) (by omega)).symm)

/-- The same against the pinned model's own `exec`: right, or the model stops at a result that does not fit a cell. -/
theorem block_correct_exec {CE : Int} {s : Mem c} {x : Exit c} {ne : Prop} (h : Right CE s ne x s) :
    ∃ n, exec n s = .running x.state [] ∨ exec n s = .halted x.state [] ∨ ∃ tr, exec n s = .faulted .overflow tr := by
  obtain ⟨⟨n, h⟩, -⟩ := h
  refine ⟨n, ?_⟩
  rcases wexec_eq n s with e | e
  · rcases h with ⟨-, -, h⟩ | ⟨-, h⟩
    · exact .inl (e ▸ h)
    · exact .inr (.inl (e ▸ h))
  · exact .inr (.inr e)

end Aot

#print axioms Aot.block_correct
