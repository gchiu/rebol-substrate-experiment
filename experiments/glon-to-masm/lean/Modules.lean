/-
Modules.lean - modules that are loaded, replaced and taken out while the program runs (../modules).  Three models and what holds of them:

1. The bookkeeping of modules.glon: where each module's code is, which units are open, and the calls that are being left.  After ANY sequence of loading,
   taking out, failing guards, leaving and coming back: the code of two modules never overlaps, code that somebody still goes back to is still there,
   and a unit is closed at most once, while its functions are still kept from the collector (`always`).  Before the repair of `g2m/close` the last was
   false: `twice`.
2. The slots of unpack.glon: if the scan finds nothing that points into a slot, then whatever is written there, all that the program can reach is
   the same cells with the same contents (`reuse_safe`).

3. Loading in steps.  A statement of a module is done between two swaps of its names' values.  Whatever it does to those names and to the module's own cells,
   also when it stops half way, no other cell is changed afterwards (`unseen`, `all_or_nothing`); the change gives all names their new values at once
   (`swap_all`).  The first model with one module in the making, and everything a program does meanwhile: `always2`.
What a statement writes to, and that the scan looks at every cell that is in use, are assumptions here, which ../modules/replace.py tests.

These are proofs about models, by hand after the Glon text.  check-modules.py runs random sequences on the first and on modules.glon itself.
-/
namespace Glon.Modules

/-! ## 1. The bookkeeping -/

/-- What the fourth item of a module's record says: not loaded to its end; in use; stopped by a guard; taken out. -/
inductive St | loading | inUse (u : Nat) | failed (u : Nat) | out (u : Nat) deriving DecidableEq, Repr
def St.unit? : St → Option Nat | .loading => none | .inUse u => some u | .failed u => some u | .out u => some u
def St.stays : St → Bool | .inUse _ => true | _ => false

structure Mod where
  name : Nat
  lo : Nat
  size : Nat
  st : St
  deriving DecidableEq, Repr
def Mod.has (m : Mod) (a : Nat) : Prop := m.lo ≤ a ∧ a < m.lo + m.size
def Mod.apart (m n : Mod) : Prop := m.lo + m.size ≤ n.lo ∨ n.lo + n.size ≤ m.lo

/-- `units`: g2m/units, which keeps their functions from the collector.  `closed`: every time that a unit's functions were written to, to give them their own
bodies back.  `back`: for each call that is being left, the places in code that it goes back to.  `leaving`: how many there are, as the program counts them; an error that goes past
such a call is not counted.  `next`: units made so far. -/
structure World where
  mods : List Mod
  units : List Nat
  closed : List Nat
  leaving : Nat
  back : List (List Nat)
  next : Nat
  deriving DecidableEq, Repr

/-- g2m/close as it is now: only a unit that is still in g2m/units. -/
def close (u : Nat) (w : World) : World := if u ∈ w.units then { w with units := w.units.erase u, closed := u :: w.closed } else w
def closeAll : List Nat → World → World | [], w => w | u :: us, w => closeAll us (close u w)
/-- g2m/sweep -/
def sweep (w : World) : World :=
  if w.leaving = 0 then
    let w' := closeAll ((w.mods.filter (!·.st.stays)).filterMap (·.st.unit?)) w
    { w' with mods := w.mods.filter (·.st.stays) }
  else w
def Mod.takeOut (n : Nat) (m : Mod) : Mod := if m.name = n then { m with st := match m.st with | .inUse u => .out u | .failed u => .out u | s => s } else m
/-- g2m/unload -/
def unload (n : Nat) (w : World) : World :=
  let w' := closeAll ((w.mods.filter (·.name = n)).filterMap (·.st.unit?)) w
  sweep { w' with mods := w.mods.map (Mod.takeOut n) }

/-- g2m/room: past every module that is in the way, until none is.  Each round goes up; `fuel` bounds the rounds. -/
def room (ms : List Mod) (hi cells : Nat) : Nat → Nat → Option Nat
  | 0, _ => none
  | fuel + 1, a => match ms.find? (fun m => decide (a < m.lo + m.size ∧ m.lo < a + cells)) with
    | some m => room ms hi cells fuel (m.lo + m.size)
    | none => if a + cells ≤ hi then some a else none

inductive Op
  | load (name cells : Nat)            -- to its end
  | part (name cells : Nat)            -- an error in the middle
  | unload (name : Nat)
  | sweep
  | fail (name : Nat)                  -- a guard stops its unit
  | leave (back : List Nat)            -- calls are left, which go back to these places
  | came (i : Nat)                     -- the evaluator has done what was left of one of them
  | lost (i : Nat)                     -- an error went past one of them: it will not come back, and nothing notices
  | recount                            -- g2m/waiting, when loading begins: how many there really are
  deriving Repr

variable (lo hi : Nat)

/-- `aside`: a module that is being made in steps meanwhile (part 3); its room is taken too. -/
def add (name cells : Nat) (full : Bool) (w : World) (aside : List Mod := []) : World :=
  let w := sweep (unload name w)
  match room (w.mods ++ aside) hi cells ((w.mods ++ aside).length + 1) lo with
  | none => w
  | some a => if full then { w with mods := ⟨name, a, cells, .inUse w.next⟩ :: w.mods, units := w.next :: w.units, next := w.next + 1 }
              else { w with mods := ⟨name, a, cells, .loading⟩ :: w.mods }
def Mod.stop (n : Nat) (m : Mod) : Mod := if m.name = n then { m with st := match m.st with | .inUse u => .failed u | s => s } else m
def step (w : World) (o : Op) (aside : List Mod := []) : World := match o with
  | .load n c => add lo hi n c true w aside
  | .part n c => add lo hi n c false w aside
  | .unload n => unload n w
  | .sweep => sweep w
  | .fail n => { w with mods := w.mods.map (Mod.stop n) }
  | .leave b => if b.all (fun a => w.mods.any (fun m => decide (m.lo ≤ a ∧ a < m.lo + m.size))) then { w with leaving := w.leaving + 1, back := b :: w.back } else w
  | .came i => if i < w.back.length then sweep { w with leaving := w.leaving - 1, back := w.back.eraseIdx i } else w
  | .lost i => { w with back := w.back.eraseIdx i }
  | .recount => sweep { w with leaving := w.back.length }
def start : World := ⟨[], [], [], 0, [], 0⟩

/-- What always holds. -/
structure Good (w : World) : Prop where
  apart : w.mods.Pairwise Mod.apart                                     -- no code of one module over another's
  inside : ∀ m ∈ w.mods, lo ≤ m.lo ∧ m.lo + m.size ≤ hi                 -- nor outside the arena
  there : ∀ b ∈ w.back, ∀ a ∈ b, ∃ m ∈ w.mods, m.has a                           -- what is gone back to is still the code it was
  home : w.back.length ≤ w.leaving                                      -- counted too high perhaps, never too low
  once : w.closed.Nodup                                                 -- closed once only
  kept : ∀ u ∈ w.closed, u ∉ w.units
  units : w.units.Nodup
  known : (∀ u ∈ w.units, u < w.next) ∧ (∀ u ∈ w.closed, u < w.next)
  use : ∀ m ∈ w.mods, ∀ u, m.st = .inUse u → u ∈ w.units                -- the functions of a module in use are kept from the collector
  own : w.mods.Pairwise (fun m n => ∀ u, m.st.unit? = some u → n.st.unit? ≠ some u)
  made : ∀ m ∈ w.mods, ∀ u, m.st.unit? = some u → u < w.next

/-! ### closing -/

@[simp] theorem close_mods (u w) : (close u w).mods = w.mods := by unfold close; split <;> rfl
@[simp] theorem close_back (u w) : (close u w).back = w.back := by unfold close; split <;> rfl
@[simp] theorem close_leaving (u w) : (close u w).leaving = w.leaving := by unfold close; split <;> rfl
@[simp] theorem close_next (u w) : (close u w).next = w.next := by unfold close; split <;> rfl
@[simp] theorem closeAll_same (us w) : (closeAll us w).mods = w.mods ∧ (closeAll us w).back = w.back ∧ (closeAll us w).leaving = w.leaving ∧ (closeAll us w).next = w.next := by
  induction us generalizing w with
  | nil => simp [closeAll]
  | cons u us ih => simp [closeAll, ih]

/-- The part of `Good` that closing touches. -/
structure Books (w : World) : Prop where
  once : w.closed.Nodup
  kept : ∀ u ∈ w.closed, u ∉ w.units
  units : w.units.Nodup
  known : (∀ u ∈ w.units, u < w.next) ∧ (∀ u ∈ w.closed, u < w.next)

theorem close_books {u w} (h : Books w) : Books (close u w) := by
  unfold close; split
  · next hu =>
    have hc : u ∉ w.closed := fun c => h.kept u c hu
    refine ⟨List.nodup_cons.mpr ⟨hc, h.once⟩, ?_, h.units.erase u, ?_, ?_⟩
    · intro v hv hv'; rcases List.mem_cons.mp hv with rfl | hv
      · exact (List.Nodup.not_mem_erase h.units) hv'
      · exact h.kept v hv (List.mem_of_mem_erase hv')
    · intro v hv; exact h.known.1 v (List.mem_of_mem_erase hv)
    · intro v hv; rcases List.mem_cons.mp hv with rfl | hv
      · exact h.known.1 _ hu
      · exact h.known.2 v hv
  · exact h
theorem closeAll_books {us w} (h : Books w) : Books (closeAll us w) := by
  induction us generalizing w with
  | nil => exact h
  | cons u us ih => exact ih (close_books h)
theorem mem_close {u v w} (h : v ∈ w.units) (n : v ≠ u) : v ∈ (close u w).units := by
  unfold close; split
  · exact (List.mem_erase_of_ne n).mpr h
  · exact h
theorem mem_closeAll {us v w} (h : v ∈ w.units) (n : v ∉ us) : v ∈ (closeAll us w).units := by
  induction us generalizing w with
  | nil => exact h
  | cons u us ih =>
    simp only [List.mem_cons, not_or] at n
    exact ih (mem_close h n.1) n.2

theorem Good.books {lo hi w} (h : Good lo hi w) : Books w := ⟨h.once, h.kept, h.units, h.known⟩

/-- Two modules with the same unit are the same module. -/
theorem own_eq {ms : List Mod} (h : ms.Pairwise (fun m n => ∀ u, m.st.unit? = some u → n.st.unit? ≠ some u)) {m n u} (hm : m ∈ ms) (hn : n ∈ ms)
    (mu : m.st.unit? = some u) (nu : n.st.unit? = some u) : m = n := by
  induction ms with
  | nil => cases hm
  | cons k ks ih =>
    rw [List.pairwise_cons] at h
    rcases List.mem_cons.mp hm with rfl | hm' <;> rcases List.mem_cons.mp hn with rfl | hn'
    · rfl
    · exact absurd nu (h.1 n hn' u mu)
    · exact absurd mu (h.1 m hm' u nu)
    · exact ih h.2 hm' hn'

/-! ### each step -/

theorem sweep_good {w} (h : Good lo hi w) : Good lo hi (sweep w) := by
  unfold sweep; split
  · next h0 =>
    have b := closeAll_books (us := (w.mods.filter (!·.st.stays)).filterMap (·.st.unit?)) h.books
    have s := closeAll_same ((w.mods.filter (!·.st.stays)).filterMap (·.st.unit?)) w
    refine ⟨h.apart.filter _, fun m hm => h.inside m (List.mem_filter.mp hm).1, ?_, ?_, b.once, b.kept, b.units, b.known, ?_, h.own.filter _, ?_⟩
    · have e : w.back = [] := List.length_eq_zero_iff.mp (Nat.le_zero.mp (h0 ▸ h.home))
      intro b hb; simp only [s.2.1, e] at hb; cases hb
    · simp only [s.2.1, s.2.2.1]; exact h.home
    · intro m hm u hu
      have hm' := (List.mem_filter.mp hm).1
      refine mem_closeAll (h.use m hm' u hu) ?_
      intro hin
      obtain ⟨n, hn, nu⟩ := List.mem_filterMap.mp hin
      have hnf := List.mem_filter.mp hn
      have : m = n := own_eq h.own hm' hnf.1 (by simp [hu, St.unit?]) nu
      subst this; simp [hu, St.stays] at hnf
    · intro m hm u hu; simp only [s.2.2.2]; exact h.made m (List.mem_filter.mp hm).1 u hu
  · exact h

theorem takeOut_lo (n m) : (Mod.takeOut n m).lo = m.lo ∧ (Mod.takeOut n m).size = m.size := by unfold Mod.takeOut; split <;> simp
theorem takeOut_unit (n m) : (Mod.takeOut n m).st.unit? = m.st.unit? := by
  unfold Mod.takeOut; split
  · cases m.st <;> simp [St.unit?]
  · rfl
theorem takeOut_use {n m u} (h : (Mod.takeOut n m).st = .inUse u) : m.st = .inUse u ∧ m.name ≠ n := by
  unfold Mod.takeOut at h; split at h
  · cases hs : m.st <;> simp [hs] at h
  · next hn => exact ⟨h, hn⟩
theorem stop_lo (n m) : (Mod.stop n m).lo = m.lo ∧ (Mod.stop n m).size = m.size := by unfold Mod.stop; split <;> simp
theorem stop_unit (n m) : (Mod.stop n m).st.unit? = m.st.unit? := by
  unfold Mod.stop; split
  · cases m.st <;> simp [St.unit?]
  · rfl
theorem stop_use {n m u} (h : (Mod.stop n m).st = .inUse u) : m.st = .inUse u := by
  unfold Mod.stop at h; split at h
  · cases hs : m.st <;> simp [hs] at h
  · exact h

theorem unload_good {n w} (h : Good lo hi w) : Good lo hi (unload n w) := by
  unfold unload
  apply sweep_good
  have b := closeAll_books (us := (w.mods.filter (·.name = n)).filterMap (·.st.unit?)) h.books
  have s := closeAll_same ((w.mods.filter (·.name = n)).filterMap (·.st.unit?)) w
  refine ⟨?_, ?_, ?_, ?_, b.once, b.kept, b.units, b.known, ?_, ?_, ?_⟩
  · refine List.pairwise_map.mpr (h.apart.imp ?_); intro a c hac; simpa [Mod.apart, takeOut_lo] using hac
  · intro m hm; obtain ⟨k, hk, rfl⟩ := List.mem_map.mp hm; simpa [takeOut_lo] using h.inside k hk
  · intro b hb a ha; simp only [s.2.1] at hb; obtain ⟨m, hm, hh⟩ := h.there b hb a ha
    exact ⟨_, List.mem_map.mpr ⟨m, hm, rfl⟩, by simpa [Mod.has, takeOut_lo] using hh⟩
  · simp only [s.2.1, s.2.2.1]; exact h.home
  · intro m hm u hu; obtain ⟨k, hk, rfl⟩ := List.mem_map.mp hm
    obtain ⟨ku, kn⟩ := takeOut_use hu
    refine mem_closeAll (h.use k hk u ku) ?_
    intro hin; obtain ⟨j, hj, ju⟩ := List.mem_filterMap.mp hin
    have hjf := List.mem_filter.mp hj
    have : k = j := own_eq h.own hk hjf.1 (by simp [ku, St.unit?]) ju
    subst this; simp at hjf; exact kn hjf.2
  · refine List.pairwise_map.mpr (h.own.imp ?_); intro a c hac u; simpa [takeOut_unit] using hac u
  · intro m hm u hu; obtain ⟨k, hk, rfl⟩ := List.mem_map.mp hm; simp only [s.2.2.2]; exact h.made k hk u (by simpa [takeOut_unit] using hu)

theorem room_free {ms : List Mod} {hi cells fuel a b} (h : room ms hi cells fuel a = some b) (from_ : lo ≤ a) :
    (lo ≤ b ∨ ∃ m ∈ ms, b = m.lo + m.size) ∧ b + cells ≤ hi ∧ ∀ m ∈ ms, m.lo + m.size ≤ b ∨ b + cells ≤ m.lo := by
  suffices H : ∀ fuel a, (lo ≤ a ∨ ∃ m ∈ ms, a = m.lo + m.size) → room ms hi cells fuel a = some b →
      (lo ≤ b ∨ ∃ m ∈ ms, b = m.lo + m.size) ∧ b + cells ≤ hi ∧ ∀ m ∈ ms, m.lo + m.size ≤ b ∨ b + cells ≤ m.lo from H fuel a (.inl from_) h
  intro fuel; induction fuel with
  | zero => intro a _ h; simp [room] at h
  | succ f ih =>
    intro a ha h; unfold room at h; split at h
    · next m hm => exact ih _ (.inr ⟨m, List.mem_of_find?_eq_some hm, rfl⟩) h
    · next hn =>
      split at h
      · next hc =>
        cases h; refine ⟨ha, hc, fun m hm => ?_⟩
        have := List.find?_eq_none.mp hn m hm
        simp only [decide_eq_true_eq] at this; omega
      · cases h

theorem add_good {n c full w} {aside : List Mod} (h : Good lo hi w) (ins : ∀ m ∈ aside, lo ≤ m.lo) : Good lo hi (add lo hi n c full w aside) := by
  unfold add
  have g := sweep_good lo hi (unload_good lo hi (n := n) h)
  generalize sweep (unload n w) = v at g ⊢
  simp only
  split
  · exact g
  · next a hr =>
    obtain ⟨hlo, hhi, hfree⟩ := room_free lo hr (Nat.le_refl _)
    have hlo' : lo ≤ a := by
      rcases hlo with h | ⟨m, hm, rfl⟩
      · exact h
      · rcases List.mem_append.mp hm with hm | hm
        · exact Nat.le_trans (g.inside m hm).1 (Nat.le_add_right _ _)
        · exact Nat.le_trans (ins m hm) (Nat.le_add_right _ _)
    split
    · refine ⟨List.pairwise_cons.mpr ⟨fun m hm => ?_, g.apart⟩, ?_, ?_, g.home, g.once, ?_, List.nodup_cons.mpr ⟨fun x => Nat.lt_irrefl _ (g.known.1 _ x), g.units⟩, ⟨?_, ?_⟩, ?_, List.pairwise_cons.mpr ⟨?_, g.own⟩, ?_⟩
      · have := hfree m (List.mem_append_left _ hm); unfold Mod.apart; simp only; omega
      · intro m hm; rcases List.mem_cons.mp hm with rfl | hm; exact ⟨hlo', hhi⟩; exact g.inside m hm
      · intro b hb x hx; obtain ⟨m, hm, hh⟩ := g.there b hb x hx; exact ⟨m, List.mem_cons_of_mem _ hm, hh⟩
      · intro u hu hu'; rcases List.mem_cons.mp hu' with rfl | hu'; exact Nat.lt_irrefl _ (g.known.2 _ hu); exact g.kept u hu hu'
      · intro u hu; rcases List.mem_cons.mp hu with rfl | hu; exact Nat.lt_succ_self _; exact Nat.lt_succ_of_lt (g.known.1 u hu)
      · intro u hu; exact Nat.lt_succ_of_lt (g.known.2 u hu)
      · intro m hm u hu; rcases List.mem_cons.mp hm with rfl | hm
        · simp only [St.inUse.injEq] at hu; subst hu; exact List.mem_cons_self
        · exact List.mem_cons_of_mem _ (g.use m hm u hu)
      · intro m hm u hu hmu; simp only [St.unit?, Option.some.injEq] at hu; subst hu; exact Nat.lt_irrefl _ (g.made m hm _ hmu)
      · intro m hm u hu; rcases List.mem_cons.mp hm with rfl | hm
        · simp only [St.unit?, Option.some.injEq] at hu; subst hu; exact Nat.lt_succ_self _
        · exact Nat.lt_succ_of_lt (g.made m hm u hu)
    · refine ⟨List.pairwise_cons.mpr ⟨fun m hm => ?_, g.apart⟩, ?_, ?_, g.home, g.once, g.kept, g.units, g.known, ?_, List.pairwise_cons.mpr ⟨?_, g.own⟩, ?_⟩
      · have := hfree m (List.mem_append_left _ hm); unfold Mod.apart; simp only; omega
      · intro m hm; rcases List.mem_cons.mp hm with rfl | hm; exact ⟨hlo', hhi⟩; exact g.inside m hm
      · intro b hb x hx; obtain ⟨m, hm, hh⟩ := g.there b hb x hx; exact ⟨m, List.mem_cons_of_mem _ hm, hh⟩
      · intro m hm u hu; rcases List.mem_cons.mp hm with rfl | hm; cases hu; exact g.use m hm u hu
      · intro m _ u hu; simp [St.unit?] at hu
      · intro m hm u hu; rcases List.mem_cons.mp hm with rfl | hm; simp [St.unit?] at hu; exact g.made m hm u hu

theorem step_good {w} {aside : List Mod} (o : Op) (h : Good lo hi w) (ins : ∀ m ∈ aside, lo ≤ m.lo) : Good lo hi (step lo hi w o aside) := by
  cases o with
  | load n c => exact add_good lo hi h ins
  | part n c => exact add_good lo hi h ins
  | unload n => exact unload_good lo hi h
  | sweep => exact sweep_good lo hi h
  | fail n =>
    refine ⟨List.pairwise_map.mpr (h.apart.imp ?_), ?_, ?_, h.home, h.once, h.kept, h.units, h.known, ?_, List.pairwise_map.mpr (h.own.imp ?_), ?_⟩
    · intro a c hac; simpa [Mod.apart, stop_lo] using hac
    · intro m hm; obtain ⟨k, hk, rfl⟩ := List.mem_map.mp hm; simpa [stop_lo] using h.inside k hk
    · intro b hb a ha; obtain ⟨m, hm, hh⟩ := h.there b hb a ha; exact ⟨_, List.mem_map.mpr ⟨m, hm, rfl⟩, by simpa [Mod.has, stop_lo] using hh⟩
    · intro m hm u hu; obtain ⟨k, hk, rfl⟩ := List.mem_map.mp hm; exact h.use k hk u (stop_use hu)
    · intro a c hac u; simpa [stop_unit] using hac u
    · intro m hm u hu; obtain ⟨k, hk, rfl⟩ := List.mem_map.mp hm; exact h.made k hk u (by simpa [stop_unit] using hu)
  | leave b =>
    unfold step; simp only; split
    · next hb =>
      refine ⟨h.apart, h.inside, ?_, by simpa using h.home, h.once, h.kept, h.units, h.known, h.use, h.own, h.made⟩
      intro c hc a ha; rcases List.mem_cons.mp hc with rfl | hc
      · have := List.all_eq_true.mp hb a ha; obtain ⟨m, hm, hh⟩ := List.any_eq_true.mp this; exact ⟨m, hm, by simpa [Mod.has] using hh⟩
      · exact h.there c hc a ha
    · exact h
  | came i =>
    unfold step; simp only; split
    · next hlt =>
      refine sweep_good lo hi ⟨h.apart, h.inside, fun b hb => h.there b (List.mem_of_mem_eraseIdx hb), ?_, h.once, h.kept, h.units, h.known, h.use, h.own, h.made⟩
      have := h.home; simp only [List.length_eraseIdx, hlt, if_true]; omega
    · exact h
  | lost i =>
    refine ⟨h.apart, h.inside, fun b hb => h.there b (List.mem_of_mem_eraseIdx hb), ?_, h.once, h.kept, h.units, h.known, h.use, h.own, h.made⟩
    exact Nat.le_trans (List.length_eraseIdx_le _ _) h.home
  | recount => exact sweep_good lo hi ⟨h.apart, h.inside, h.there, Nat.le_refl _, h.once, h.kept, h.units, h.known, h.use, h.own, h.made⟩

theorem start_good : Good lo hi start := by
  constructor <;> simp [start]

/-- Whatever is done, in whatever order. -/
theorem always (ops : List Op) : Good lo hi (ops.foldl (fun w o => step lo hi w o) start) := by
  suffices H : ∀ (ops : List Op) w, Good lo hi w → Good lo hi (ops.foldl (fun w o => step lo hi w o) w) from H ops _ (start_good lo hi)
  intro ops; induction ops with
  | nil => intro w h; exact h
  | cons o os ih => intro w h; exact ih _ (step_good lo hi o h (by simp))

/-! ### before the repair -/

/-- g2m/close as it was: it wrote to the unit's functions whether they were still kept or not. -/
def closeOld (u : Nat) (w : World) : World := { w with units := w.units.erase u, closed := u :: w.closed }
def closeAllOld : List Nat → World → World | [], w => w | u :: us, w => closeAllOld us (closeOld u w)
def sweepOld (w : World) : World :=
  if w.leaving = 0 then { closeAllOld ((w.mods.filter (!·.st.stays)).filterMap (·.st.unit?)) w with mods := w.mods.filter (·.st.stays) } else w
def unloadOld (n : Nat) (w : World) : World :=
  sweepOld { closeAllOld ((w.mods.filter (·.name = n)).filterMap (·.st.unit?)) w with mods := w.mods.map (Mod.takeOut n) }

def cameOld (w : World) : World := { w with leaving := 0, back := [] }
/-- Loaded, left in the middle of a call, taken out there, and tidied after the call: unit 0 was written to twice, the second time when nothing kept its functions. -/
theorem twice : (sweepOld (cameOld (unloadOld 7 (step 0 100 (step 0 100 start (.load 7 10)) (.leave [3]))))).closed = [0, 0] := by decide
/-- The same, as it is now. -/
theorem once_now : ([.load 7 10, .leave [3], .unload 7, .came 0, .sweep].foldl (fun w o => step 0 100 w o) start).closed = [0] := by decide

/-- Counting anew gives all room back that nothing in use has, when no call really waits, whatever went past the others. -/
theorem recounted (w : World) (h : w.back = []) : ∀ m ∈ (step lo hi w .recount).mods, m.st.stays = true := by
  intro m hm; simp only [step, sweep, h, List.length_nil, if_true] at hm; exact (List.mem_filter.mp hm).2
/-- Without it the room was gone for good: an error past one call, and the module that was taken out stays where it is. -/
theorem stuck : ([.load 7 10, .leave [3], .lost 0, .unload 7, .sweep].foldl (fun w o => step 0 100 w o) start).mods.length = 1
    ∧ ([.load 7 10, .leave [3], .lost 0, .unload 7, .recount].foldl (fun w o => step 0 100 w o) start).mods = [] := by decide

/-! ## 2. Slots -/

abbrev Mem := Nat → Int

/-- g2m/pointers for a plain range: how many cells of from..from+n hold a number in low..low+size.  SCRATCH_B is low - 1; the tests are v - B > 0 and v - B ≤ size. -/
def pointers (M : Mem) (low size : Int) : Nat → Nat → Nat
  | _, 0 => 0
  | a, n + 1 => (if M a - (low - 1) > 0 ∧ M a - (low - 1) ≤ size then 1 else 0) + pointers M low size (a + 1) n

theorem pointers_zero {M low size} : ∀ {n a}, pointers M low size a n = 0 ↔ ∀ b, a ≤ b → b < a + n → ¬ (low ≤ M b ∧ M b < low + size) := by
  intro n; induction n with
  | zero => intro a; simp [pointers]; intro b h h'; omega
  | succ n ih =>
    intro a; simp only [pointers, Nat.add_eq_zero_iff, ih]
    constructor
    · rintro ⟨h, k⟩ b hb hb'
      rcases Nat.eq_or_lt_of_le hb with rfl | hb
      · intro ⟨p, q⟩; rw [if_pos ⟨by omega, by omega⟩] at h; cases h
      · exact k b hb (by omega)
    · intro h; refine ⟨?_, fun b hb hb' => h b (by omega) (by omega)⟩
      rw [if_neg]; intro ⟨p, q⟩; exact h a (Nat.le_refl _) (by omega) ⟨by omega, by omega⟩

/-- A block's value is its address, a multiple of 16, and a tag below 16; and a slot is a whole number of 16s, so the value is in the slot when the block is. -/
theorem tagged_inside {p t low size : Nat} (hp : 16 ∣ p) (hl : 16 ∣ low) (hs : 16 ∣ size) (ht : t < 16) (h : low ≤ p ∧ p < low + size) : low ≤ p + t ∧ p + t < low + size := by omega

/-- What the program can come to: the cells it has at hand (`root`), and the cells of whatever a cell that it can come to points to.  `leads v b`: b is a cell of
the object that the number v is an address in, tagged or not. -/
inductive Reach (M : Mem) (root : Nat → Prop) (leads : Int → Nat → Prop) : Nat → Prop
  | root {a} : root a → Reach M root leads a
  | step {a b} : Reach M root leads a → leads (M a) b → Reach M root leads b

/-- If no cell that is in use outside a slot points into it, nothing the program can reach is in the slot; and after anything at all has been written there, the
program reaches the same cells, with the same contents.
`seen`: the cells that are looked at.  `closed`: all that can be reached from outside is among them, or in the slot itself. -/
theorem reuse_safe {M M' : Mem} {root seen : Nat → Prop} {leads : Int → Nat → Prop} {slot : Nat → Prop} {low size : Int}
    (whole : ∀ v b, leads v b → slot b → low ≤ v ∧ v < low + size)                  -- no object is partly in the slot, and the address of one in it is a number in it
    (roots : ∀ a, root a → seen a) (closed : ∀ a b, seen a → leads (M a) b → seen b ∨ slot b)
    (outside : ∀ a, seen a → ¬ slot a)
    (none : ∀ a, seen a → ¬ (low ≤ M a ∧ M a < low + size))                          -- the scan found nothing
    (other : ∀ a, ¬ slot a → M' a = M a) :                                           -- only the slot is written to
    (∀ a, Reach M root leads a → ¬ slot a) ∧ (∀ a, Reach M' root leads a ↔ Reach M root leads a) ∧ (∀ a, Reach M root leads a → M' a = M a) := by
  have s : ∀ a, Reach M root leads a → seen a := by
    intro a h; induction h with
    | root r => exact roots _ r
    | step _ l ih => rcases closed _ _ ih l with h | h; exact h; exact absurd (whole _ _ l h) (none _ ih)
  have o : ∀ a, Reach M root leads a → ¬ slot a := fun a h => outside a (s a h)
  refine ⟨o, fun a => ⟨fun h => ?_, fun h => ?_⟩, fun a h => other a (o a h)⟩
  · induction h with
    | root r => exact .root r
    | step _ l ih => rw [other _ (o _ ih)] at l; exact .step ih l
  · induction h with
    | root r => exact .root r
    | step r l ih => rw [← other _ (o _ r)] at l; exact .step ih l

/-- Between the scan and the use of the slot the program runs on.  It writes only what it has: values from cells that are looked at, new addresses, results; none
of them is in the slot.  So the slot stays free. -/
theorem stays_free {P : Int → Prop} {seen : Nat → Prop} : ∀ (ws : List (Nat × Int)) (M : Mem), (∀ a, seen a → ¬ P (M a)) → (∀ w ∈ ws, ¬ P w.2) →
    ∀ a, seen a → ¬ P ((ws.foldl (fun M w => fun a => if a = w.1 then w.2 else M a) M) a)
  | [], _, h, _ => h
  | w :: ws, M, h, n => by
    refine stays_free ws _ (fun a ha => ?_) (fun v hv => n v (List.mem_cons_of_mem _ hv))
    show ¬ P (if a = w.1 then w.2 else M a)
    split
    · exact n w List.mem_cons_self
    · exact h a ha

/-- The slot's places in the table of functions.  A number of a place is only in blocks, functions and records of calls of the slot's own functions, and each
of those that is outside the slot has an address in it (`mentions`).  So when nothing points into the slot, nobody looks at its places. -/
theorem places_free {M : Mem} {seen : Nat → Prop} {place : Nat → Nat → Prop} {low size : Int}
    (mentions : ∀ a p, seen a → place a p → ∃ b, seen b ∧ low ≤ M b ∧ M b < low + size)
    (none : ∀ a, seen a → ¬ (low ≤ M a ∧ M a < low + size)) : ∀ a p, seen a → ¬ place a p :=
  fun a p ha hp => let ⟨b, hb, h⟩ := mentions a p ha hp; none b hb h

/-! ## 3. Loading in steps

A module is made while the program runs on.  Its names have two values, of which the program sees the old one; `swap` is g2m/swap. -/

/-- One block of g2m/chain: where the value of a name is, and its other value. -/
abbrev Chain := List (Nat × Int)
def put (M : Mem) (a : Nat) (v : Int) : Mem := fun b => if b = a then v else M b
def swap : Mem → Chain → Mem × Chain
  | M, [] => (M, [])
  | M, (a, v) :: c => let r := swap (put M a v) c; (r.1, (a, M a) :: r.2)
def Chain.names (c : Chain) : List Nat := c.map Prod.fst

theorem swap_names : ∀ (c : Chain) (M : Mem), (swap M c).2.names = c.names
  | [], _ => rfl
  | (a, v) :: c, M => by simp [swap, Chain.names]; simpa [Chain.names] using swap_names c (put M a v)
/-- Other cells stay. -/
theorem swap_other : ∀ (c : Chain) (M : Mem) (b : Nat), b ∉ c.names → (swap M c).1 b = M b
  | [], _, _, _ => rfl
  | (a, v) :: c, M, b, h => by
    simp only [Chain.names, List.map_cons, List.mem_cons, not_or] at h
    show (swap (put M a v) c).1 b = M b
    rw [swap_other c (put M a v) b h.2]; simp [put, h.1]
/-- Every name has its other value, all at once. -/
theorem swap_all : ∀ (c : Chain) (M : Mem), c.names.Nodup → ∀ p ∈ c, (swap M c).1 p.1 = p.2
  | [], _, _, _, hp => absurd hp List.not_mem_nil
  | (a, v) :: c, M, n, p, hp => by
    simp only [Chain.names, List.map_cons, List.nodup_cons] at n
    show (swap (put M a v) c).1 p.1 = p.2
    rcases List.mem_cons.mp hp with rfl | hp
    · rw [swap_other c _ _ n.1]; simp [put]
    · exact swap_all c _ n.2 p hp
/-- And what each had is kept. -/
theorem swap_kept : ∀ (c : Chain) (M : Mem), c.names.Nodup → ∀ p ∈ (swap M c).2, p.2 = M p.1
  | [], _, _, _, hp => absurd hp List.not_mem_nil
  | (a, v) :: c, M, n, p, hp => by
    simp only [Chain.names, List.map_cons, List.nodup_cons] at n
    rcases List.mem_cons.mp hp with rfl | hp
    · rfl
    · have hn : p.1 ∈ Chain.names c := by rw [← swap_names c (put M a v)]; exact List.mem_map.mpr ⟨p, hp, rfl⟩
      rw [swap_kept c _ n.2 p hp]; simp only [put]; rw [if_neg]; intro h; exact n.1 (h ▸ hn)

/-- **What a statement does between the two swaps is not seen.**  It may be anything, also half of what it should be, when it fails: `N` is the memory it leaves.  `own`
are the cells that are the new module's: its slot, its room in the arena, objects it has made.  As long as it writes only to names of the chain and to those, then
after the swap back every other cell is what it was before.  So it is for each step, and for giving up at any moment. -/
theorem unseen {M N : Mem} {c : Chain} {own : Nat → Prop} (n : c.names.Nodup)
    (only : ∀ a, a ∉ c.names → ¬ own a → N a = (swap M c).1 a) : ∀ a, ¬ own a ∨ a ∈ c.names → (swap N (swap M c).2).1 a = M a := by
  intro a ha
  by_cases h : a ∈ c.names
  · have h' : a ∈ (swap M c).2.names := by rw [swap_names]; exact h
    obtain ⟨p, hp, rfl⟩ := List.mem_map.mp h'
    rw [swap_all _ N (by rw [swap_names]; exact n) p hp, swap_kept c M n p hp]
  · rcases ha with ha | ha
    · rw [swap_other _ N a (by rw [swap_names]; exact h), only a h ha, swap_other c M a h]
    · exact absurd ha h
/-- The new values that a statement has given are there again when the next one begins. -/
theorem goes_on {N : Mem} {c : Chain} (n : c.names.Nodup) : ∀ a, (swap (swap N c).1 (swap N c).2).1 a = N a := by
  intro a
  by_cases h : a ∈ c.names
  · have h' : a ∈ (swap N c).2.names := by rw [swap_names]; exact h
    obtain ⟨p, hp, rfl⟩ := List.mem_map.mp h'
    rw [swap_all _ _ (by rw [swap_names]; exact n) p hp, swap_kept c N n p hp]
  · rw [swap_other _ _ a (by rw [swap_names]; exact h), swap_other c N a h]

/-- Any number of statements, each between two swaps, while the program itself writes nothing. -/
def statements : List (Mem → Mem) → Mem → Chain → Mem × Chain
  | [], M, c => (M, c)
  | f :: fs, M, c => let r := swap M c; let q := swap (f r.1) r.2; statements fs q.1 q.2
/-- **All or nothing.**  After any number of statements the program sees what it saw before the first: every cell that is not the new module's own. -/
theorem all_or_nothing {own : Nat → Prop} : ∀ (fs : List (Mem → Mem)) (M : Mem) (c : Chain), c.names.Nodup → (∀ a ∈ c.names, ¬ own a) →
    (∀ f ∈ fs, ∀ (N : Mem) a, a ∉ c.names → ¬ own a → f N a = N a) → (statements fs M c).2.names = c.names ∧ ∀ a, ¬ own a → (statements fs M c).1 a = M a
  | [], _, _, _, _, _ => ⟨rfl, fun _ _ => rfl⟩
  | f :: fs, M, c, n, o, w => by
    have e : (swap (f (swap M c).1) (swap M c).2).2.names = c.names := by rw [swap_names, swap_names]
    have h := all_or_nothing fs (swap (f (swap M c).1) (swap M c).2).1 (swap (f (swap M c).1) (swap M c).2).2 (by rw [e]; exact n) (by rw [e]; exact o)
      (by rw [e]; exact fun g hg => w g (List.mem_cons_of_mem _ hg))
    refine ⟨h.1.trans e, fun a ha => (h.2 a ha).trans ?_⟩
    exact unseen n (fun a hn ho => w f List.mem_cons_self _ a hn ho) a (.inl ha)

/-! ### the books meanwhile -/

/-- The program's world, and the module that is being made, if there is one. -/
structure Two where
  w : World
  new : Option Mod
def Two.aside (t : Two) : List Mod := t.new.toList
inductive Op2
  | old (o : Op)                       -- whatever the program does meanwhile
  | make (name cells : Nat)            -- g2m/look and the statement g2m/module
  | change
  | undo
  deriving Repr
/-- g2m/look: when both do not fit, the old one goes on without its code. -/
def spare (n c : Nat) (w : World) : World :=
  let w := sweep w
  match room w.mods hi c (w.mods.length + 1) lo with | some _ => w | none => unload n w
/-- g2m/change -/
def change (m : Mod) (w : World) : World :=
  let v := unload m.name w
  sweep { v with mods := { m with st := .inUse v.next } :: v.mods, units := v.next :: v.units, next := v.next + 1 }
def step2 (t : Two) : Op2 → Two
  | .old o => { t with w := step lo hi t.w o t.aside }
  | .make n c => match t.new with
    | some _ => t
    | none => let w := spare lo hi n c t.w; match room w.mods hi c (w.mods.length + 1) lo with | some a => ⟨w, some ⟨n, a, c, .loading⟩⟩ | none => ⟨w, none⟩
  | .change => match t.new with | none => t | some m => ⟨change m t.w, none⟩
  | .undo => ⟨sweep t.w, none⟩

structure Good2 (t : Two) : Prop where
  w : Good lo hi t.w
  new : ∀ m, t.new = some m → (lo ≤ m.lo ∧ m.lo + m.size ≤ hi) ∧ ∀ k ∈ t.w.mods, Mod.apart m k             -- its code is over nobody's, nor anybody's over its

/-- Closing, sweeping and taking out leave every module that stays where it is. -/
theorem sweep_places {w m} (h : m ∈ (sweep w).mods) : m ∈ w.mods := by
  unfold sweep at h; split at h
  · exact (List.mem_filter.mp h).1
  · exact h
theorem unload_places {n w m} (h : m ∈ (unload n w).mods) : ∃ k ∈ w.mods, k.lo = m.lo ∧ k.size = m.size := by
  have := sweep_places h; obtain ⟨k, hk, rfl⟩ := List.mem_map.mp this; exact ⟨k, hk, (takeOut_lo n k).1.symm, (takeOut_lo n k).2.symm⟩
theorem apart_same {m k j : Mod} (h : Mod.apart m k) (a : k.lo = j.lo) (b : k.size = j.size) : Mod.apart m j := by unfold Mod.apart at *; omega

theorem step_places {w o m} {aside : List Mod} (h : m ∈ (step lo hi w o aside).mods) :
    (∃ k ∈ w.mods, k.lo = m.lo ∧ k.size = m.size) ∨ ∀ k ∈ aside, Mod.apart k m := by
  have two : ∀ {n c full}, m ∈ (add lo hi n c full w aside).mods → (∃ k ∈ w.mods, k.lo = m.lo ∧ k.size = m.size) ∨ ∀ k ∈ aside, Mod.apart k m := by
    intro n c full h; unfold add at h; simp only at h; split at h
    · exact .inl (unload_places (sweep_places h))
    · next a hr =>
      obtain ⟨_, _, hfree⟩ := room_free lo hr (Nat.le_refl _)
      have new : ∀ s, ∀ k ∈ aside, Mod.apart k ⟨n, a, c, s⟩ := by intro s k hk; have := hfree k (List.mem_append_right _ hk); unfold Mod.apart; simp only; omega
      split at h <;> rcases List.mem_cons.mp h with rfl | h
      · exact .inr (new _)
      · exact .inl (unload_places (sweep_places h))
      · exact .inr (new _)
      · exact .inl (unload_places (sweep_places h))
  cases o with
  | load n c => exact two h
  | part n c => exact two h
  | unload n => exact .inl (unload_places h)
  | sweep => exact .inl ⟨m, sweep_places h, rfl, rfl⟩
  | fail n => obtain ⟨k, hk, rfl⟩ := List.mem_map.mp h; exact .inl ⟨k, hk, (stop_lo n k).1.symm, (stop_lo n k).2.symm⟩
  | leave b => unfold step at h; simp only at h; split at h <;> exact .inl ⟨m, h, rfl, rfl⟩
  | came i =>
    unfold step at h; simp only at h; split at h
    · have h' := sweep_places h; exact .inl ⟨m, h', rfl, rfl⟩
    · exact .inl ⟨m, h, rfl, rfl⟩
  | lost i => exact .inl ⟨m, h, rfl, rfl⟩
  | recount => have h' := sweep_places h; exact .inl ⟨m, h', rfl, rfl⟩

theorem change_good {m w} (h : Good lo hi w) (i : lo ≤ m.lo ∧ m.lo + m.size ≤ hi) (ap : ∀ k ∈ w.mods, Mod.apart m k) : Good lo hi (change m w) := by
  unfold change
  have g := unload_good lo hi (n := m.name) h
  have ap' : ∀ k ∈ (unload m.name w).mods, Mod.apart m k := fun k hk => let ⟨j, hj, a, b⟩ := unload_places hk; apart_same (ap j hj) a b
  generalize unload m.name w = v at g ap' ⊢
  apply sweep_good
  refine ⟨List.pairwise_cons.mpr ⟨ap', g.apart⟩, ?_, ?_, g.home, g.once, ?_, List.nodup_cons.mpr ⟨fun x => Nat.lt_irrefl _ (g.known.1 _ x), g.units⟩, ⟨?_, ?_⟩, ?_, List.pairwise_cons.mpr ⟨?_, g.own⟩, ?_⟩
  · intro k hk; rcases List.mem_cons.mp hk with rfl | hk; exact i; exact g.inside k hk
  · intro b hb x hx; obtain ⟨k, hk, hh⟩ := g.there b hb x hx; exact ⟨k, List.mem_cons_of_mem _ hk, hh⟩
  · intro u hu hu'; rcases List.mem_cons.mp hu' with rfl | hu'; exact Nat.lt_irrefl _ (g.known.2 _ hu); exact g.kept u hu hu'
  · intro u hu; rcases List.mem_cons.mp hu with rfl | hu; exact Nat.lt_succ_self _; exact Nat.lt_succ_of_lt (g.known.1 u hu)
  · intro u hu; exact Nat.lt_succ_of_lt (g.known.2 u hu)
  · intro k hk u hu; rcases List.mem_cons.mp hk with rfl | hk
    · simp only [St.inUse.injEq] at hu; subst hu; exact List.mem_cons_self
    · exact List.mem_cons_of_mem _ (g.use k hk u hu)
  · intro k hk u hu hku; simp only [St.unit?, Option.some.injEq] at hu; subst hu; exact Nat.lt_irrefl _ (g.made k hk _ hku)
  · intro k hk u hu; rcases List.mem_cons.mp hk with rfl | hk
    · simp only [St.unit?, Option.some.injEq] at hu; subst hu; exact Nat.lt_succ_self _
    · exact Nat.lt_succ_of_lt (g.made k hk u hu)

theorem step2_good {t} (o : Op2) (h : Good2 lo hi t) : Good2 lo hi (step2 lo hi t o) := by
  cases o with
  | old o =>
    have ins : ∀ k ∈ t.aside, lo ≤ k.lo := by intro k hk; exact (h.new k (by simpa [Two.aside] using hk)).1.1
    refine ⟨step_good lo hi o h.w ins, fun m hm => ⟨(h.new m hm).1, fun k hk => ?_⟩⟩
    rcases step_places lo hi hk with ⟨j, hj, a, b⟩ | n
    · exact apart_same ((h.new m hm).2 j hj) a b
    · exact n m (by have : t.new = some m := hm; simp [Two.aside, this])
  | make n c =>
    unfold step2; simp only; split
    · exact h
    · have g : Good lo hi (spare lo hi n c t.w) := by
        unfold spare; simp only; split
        · exact sweep_good lo hi h.w
        · exact unload_good lo hi (sweep_good lo hi h.w)
      generalize spare lo hi n c t.w = v at g ⊢
      split
      · next a hr =>
        obtain ⟨hlo, hhi, hfree⟩ := room_free lo hr (Nat.le_refl _)
        refine ⟨g, fun m hm => ?_⟩
        simp only [Option.some.injEq] at hm; subst hm
        refine ⟨⟨?_, hhi⟩, fun k hk => by have := hfree k hk; unfold Mod.apart; simp only; omega⟩
        rcases hlo with h | ⟨k, hk, rfl⟩
        · exact h
        · exact Nat.le_trans (g.inside k hk).1 (Nat.le_add_right _ _)
      · exact ⟨g, fun m hm => by cases hm⟩
  | change =>
    unfold step2; simp only; split
    · exact h
    · next m hm => exact ⟨change_good lo hi h.w (h.new m hm).1 (h.new m hm).2, fun k hk => by cases hk⟩
  | undo => exact ⟨sweep_good lo hi h.w, fun m hm => by cases hm⟩

/-- **The whole life of modules**, with whatever the program does between the steps of a loading: no code over other code, nothing taken away that is still gone back to,
every unit closed once at most, and what is being made in nobody's way. -/
theorem always2 (ops : List Op2) : Good2 lo hi (ops.foldl (step2 lo hi) ⟨start, none⟩) := by
  suffices H : ∀ (ops : List Op2) t, Good2 lo hi t → Good2 lo hi (ops.foldl (step2 lo hi) t) from H ops _ ⟨start_good lo hi, fun m hm => by cases hm⟩
  intro ops; induction ops with
  | nil => intro t h; exact h
  | cons o os ih => intro t h; exact ih _ (step2_good lo hi o h)
/-- Giving up after making leaves the program's world as it was, tidied, if there was room for both. -/
theorem undo_make {w : World} {n c a : Nat} (r : room (sweep w).mods hi c ((sweep w).mods.length + 1) lo = some a) :
    step2 lo hi (step2 lo hi ⟨w, none⟩ (.make n c)) .undo = ⟨sweep (sweep w), none⟩ := by
  simp [step2, spare, r]

end Glon.Modules
#print axioms Glon.Modules.always
#print axioms Glon.Modules.twice
#print axioms Glon.Modules.once_now
#print axioms Glon.Modules.recounted
#print axioms Glon.Modules.stuck
#print axioms Glon.Modules.room_free
#print axioms Glon.Modules.pointers_zero
#print axioms Glon.Modules.tagged_inside
#print axioms Glon.Modules.reuse_safe
#print axioms Glon.Modules.stays_free
#print axioms Glon.Modules.places_free
#print axioms Glon.Modules.swap_all
#print axioms Glon.Modules.unseen
#print axioms Glon.Modules.goes_on
#print axioms Glon.Modules.all_or_nothing
#print axioms Glon.Modules.change_good
#print axioms Glon.Modules.always2
#print axioms Glon.Modules.undo_make
