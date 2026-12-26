/-
Modules.lean - modules that are loaded, replaced and taken out while the program runs (../modules).  Two models and what holds of them:

1. The bookkeeping of modules.glon: where each module's code is, which units are open, and the calls that are being left.  After ANY sequence of loading,
   taking out, failing guards, leaving and coming back: the code of two modules never overlaps, code that somebody still goes back to is still there,
   and a unit is closed at most once, while its functions are still kept from the collector (`always`).  Before the repair of `g2m/close` the last was
   false: `twice`.
2. The slots of unpack.glon: if the scan finds nothing that points into a slot, then whatever is written there, all that the program can reach is
   the same cells with the same contents (`reuse_safe`).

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
bodies back.  `back`: the places in code that calls which are being left go back to.  `next`: units made so far. -/
structure World where
  mods : List Mod
  units : List Nat
  closed : List Nat
  leaving : Nat
  back : List Nat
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
  | came                               -- the evaluator has done what was left of them
  deriving Repr

variable (lo hi : Nat)

def add (name cells : Nat) (full : Bool) (w : World) : World :=
  let w := sweep (unload name w)
  match room w.mods hi cells (w.mods.length + 1) lo with
  | none => w
  | some a => if full then { w with mods := ⟨name, a, cells, .inUse w.next⟩ :: w.mods, units := w.next :: w.units, next := w.next + 1 }
              else { w with mods := ⟨name, a, cells, .loading⟩ :: w.mods }
def Mod.stop (n : Nat) (m : Mod) : Mod := if m.name = n then { m with st := match m.st with | .inUse u => .failed u | s => s } else m
def step (w : World) : Op → World
  | .load n c => add lo hi n c true w
  | .part n c => add lo hi n c false w
  | .unload n => unload n w
  | .sweep => sweep w
  | .fail n => { w with mods := w.mods.map (Mod.stop n) }
  | .leave b => if b.all (fun a => w.mods.any (fun m => decide (m.lo ≤ a ∧ a < m.lo + m.size))) then { w with leaving := w.leaving + 1, back := b ++ w.back } else w
  | .came => match w.leaving with | 0 => w | 1 => { w with leaving := 0, back := [] } | n + 2 => { w with leaving := n + 1 }
def start : World := ⟨[], [], [], 0, [], 0⟩

/-- What always holds. -/
structure Good (w : World) : Prop where
  apart : w.mods.Pairwise Mod.apart                                     -- no code of one module over another's
  inside : ∀ m ∈ w.mods, lo ≤ m.lo ∧ m.lo + m.size ≤ hi                 -- nor outside the arena
  there : ∀ a ∈ w.back, ∃ m ∈ w.mods, m.has a                           -- what is gone back to is still the code it was
  home : w.leaving = 0 → w.back = []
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
    · intro a ha; simp only [s.2.1, h.home h0] at ha; cases ha
    · intro _; simp only [s.2.1, h.home h0]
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
  · intro a ha; simp only [s.2.1] at ha; obtain ⟨m, hm, hh⟩ := h.there a ha
    exact ⟨_, List.mem_map.mpr ⟨m, hm, rfl⟩, by simpa [Mod.has, takeOut_lo] using hh⟩
  · intro h0; simp only [s.2.2.1] at h0; simp only [s.2.1]; exact h.home h0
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

theorem add_good {n c full w} (h : Good lo hi w) : Good lo hi (add lo hi n c full w) := by
  unfold add
  have g := sweep_good lo hi (unload_good lo hi (n := n) h)
  generalize sweep (unload n w) = v at g ⊢
  simp only
  split
  · exact g
  · next a hr =>
    obtain ⟨hlo, hhi, hfree⟩ := room_free lo hr (Nat.le_refl _)
    have hlo' : lo ≤ a := by rcases hlo with h | ⟨m, hm, rfl⟩; exact h; exact Nat.le_trans (g.inside m hm).1 (Nat.le_add_right _ _)
    split
    · refine ⟨List.pairwise_cons.mpr ⟨fun m hm => ?_, g.apart⟩, ?_, ?_, g.home, g.once, ?_, List.nodup_cons.mpr ⟨fun x => Nat.lt_irrefl _ (g.known.1 _ x), g.units⟩, ⟨?_, ?_⟩, ?_, List.pairwise_cons.mpr ⟨?_, g.own⟩, ?_⟩
      · have := hfree m hm; unfold Mod.apart; simp only; omega
      · intro m hm; rcases List.mem_cons.mp hm with rfl | hm; exact ⟨hlo', hhi⟩; exact g.inside m hm
      · intro x hx; obtain ⟨m, hm, hh⟩ := g.there x hx; exact ⟨m, List.mem_cons_of_mem _ hm, hh⟩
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
      · have := hfree m hm; unfold Mod.apart; simp only; omega
      · intro m hm; rcases List.mem_cons.mp hm with rfl | hm; exact ⟨hlo', hhi⟩; exact g.inside m hm
      · intro x hx; obtain ⟨m, hm, hh⟩ := g.there x hx; exact ⟨m, List.mem_cons_of_mem _ hm, hh⟩
      · intro m hm u hu; rcases List.mem_cons.mp hm with rfl | hm; cases hu; exact g.use m hm u hu
      · intro m _ u hu; simp [St.unit?] at hu
      · intro m hm u hu; rcases List.mem_cons.mp hm with rfl | hm; simp [St.unit?] at hu; exact g.made m hm u hu

theorem step_good {w} (o : Op) (h : Good lo hi w) : Good lo hi (step lo hi w o) := by
  cases o with
  | load n c => exact add_good lo hi h
  | part n c => exact add_good lo hi h
  | unload n => exact unload_good lo hi h
  | sweep => exact sweep_good lo hi h
  | fail n =>
    refine ⟨List.pairwise_map.mpr (h.apart.imp ?_), ?_, ?_, h.home, h.once, h.kept, h.units, h.known, ?_, List.pairwise_map.mpr (h.own.imp ?_), ?_⟩
    · intro a c hac; simpa [Mod.apart, stop_lo] using hac
    · intro m hm; obtain ⟨k, hk, rfl⟩ := List.mem_map.mp hm; simpa [stop_lo] using h.inside k hk
    · intro a ha; obtain ⟨m, hm, hh⟩ := h.there a ha; exact ⟨_, List.mem_map.mpr ⟨m, hm, rfl⟩, by simpa [Mod.has, stop_lo] using hh⟩
    · intro m hm u hu; obtain ⟨k, hk, rfl⟩ := List.mem_map.mp hm; exact h.use k hk u (stop_use hu)
    · intro a c hac u; simpa [stop_unit] using hac u
    · intro m hm u hu; obtain ⟨k, hk, rfl⟩ := List.mem_map.mp hm; exact h.made k hk u (by simpa [stop_unit] using hu)
  | leave b =>
    unfold step; simp only; split
    · next hb =>
      refine ⟨h.apart, h.inside, ?_, fun h0 => absurd h0 (Nat.succ_ne_zero _), h.once, h.kept, h.units, h.known, h.use, h.own, h.made⟩
      intro a ha; rcases List.mem_append.mp ha with ha | ha
      · have := List.all_eq_true.mp hb a ha; obtain ⟨m, hm, hh⟩ := List.any_eq_true.mp this; exact ⟨m, hm, by simpa [Mod.has] using hh⟩
      · exact h.there a ha
    · exact h
  | came =>
    unfold step; simp only; split
    · exact h
    · exact ⟨h.apart, h.inside, fun a ha => absurd ha (List.not_mem_nil), fun _ => rfl, h.once, h.kept, h.units, h.known, h.use, h.own, h.made⟩
    · exact ⟨h.apart, h.inside, h.there, fun h0 => absurd h0 (Nat.succ_ne_zero _), h.once, h.kept, h.units, h.known, h.use, h.own, h.made⟩

theorem start_good : Good lo hi start := by
  constructor <;> simp [start]

/-- Whatever is done, in whatever order. -/
theorem always (ops : List Op) : Good lo hi (ops.foldl (step lo hi) start) := by
  suffices H : ∀ (ops : List Op) w, Good lo hi w → Good lo hi (ops.foldl (step lo hi) w) from H ops _ (start_good lo hi)
  intro ops; induction ops with
  | nil => intro w h; exact h
  | cons o os ih => intro w h; exact ih _ (step_good lo hi o h)

/-! ### before the repair -/

/-- g2m/close as it was: it wrote to the unit's functions whether they were still kept or not. -/
def closeOld (u : Nat) (w : World) : World := { w with units := w.units.erase u, closed := u :: w.closed }
def closeAllOld : List Nat → World → World | [], w => w | u :: us, w => closeAllOld us (closeOld u w)
def sweepOld (w : World) : World :=
  if w.leaving = 0 then { closeAllOld ((w.mods.filter (!·.st.stays)).filterMap (·.st.unit?)) w with mods := w.mods.filter (·.st.stays) } else w
def unloadOld (n : Nat) (w : World) : World :=
  sweepOld { closeAllOld ((w.mods.filter (·.name = n)).filterMap (·.st.unit?)) w with mods := w.mods.map (Mod.takeOut n) }

/-- Loaded, left in the middle of a call, taken out there, and tidied after the call: unit 0 was written to twice, the second time when nothing kept its functions. -/
theorem twice : (sweepOld (step 0 100 (unloadOld 7 (step 0 100 (step 0 100 start (.load 7 10)) (.leave [3]))) .came)).closed = [0, 0] := by decide
/-- The same, as it is now. -/
theorem once_now : ([.load 7 10, .leave [3], .unload 7, .came, .sweep].foldl (step 0 100) start).closed = [0] := by decide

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

end Glon.Modules
#print axioms Glon.Modules.always
#print axioms Glon.Modules.twice
#print axioms Glon.Modules.once_now
#print axioms Glon.Modules.room_free
#print axioms Glon.Modules.pointers_zero
#print axioms Glon.Modules.tagged_inside
#print axioms Glon.Modules.reuse_safe
