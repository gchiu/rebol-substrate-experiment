/-
Search.lean -- is the search for references complete?  g2m/held (../modules/unpack.glon) looks for numbers in a slot, and a slot is written to only when
there is none.  Modules.lean shows that this is safe if every cell that the program can come to is looked at.  Here is what that rests on: the whole memory
is divided, every cell is looked at, or in the slot, or it is in one of the sorts of `Left`; and for each of those it is said why it does not matter (`Sound`).
check-search.py compares the numbers here with the build, and the search with this model, in a running Glon.
-/
import Modules
namespace Glon.Search
open Glon.Modules

/-! ## 1. The memory, of the compiler's profile (r0_s1_layout.h, and what scripts/glon-profile.sh made) -/

notation "dsEnd" => (20480 : Nat)          -- the main data stack grows down from here, towards the code
notation "rsEnd" => (24576 : Nat)          -- the main return stack
notation "heap" => (32768 : Nat)           -- collected memory; from rsEnd to here are the runtime's own cells
notation "heapEnd" => (1605632 : Nat)      -- the collector's list of work
notation "places" => (1665632 : Nat)       -- the table of functions: for each, the number of the one around it
notation "loader" => (1666656 : Nat)       -- permanent memory
notation "arena" => (2166656 : Nat)        -- the tasks' stacks
notation "table" => (2176856 : Nat)        -- the tasks' records
notation "tasks" => (3 : Nat)
notation "taskCells" => (3400 : Nat)
notation "taskDs" => (400 : Nat)
notation "memory" => (2178416 : Nat)

/-- What the search reads before it begins.  A task whose record says that it has ended is not `live`. -/
structure World where
  M : Mem
  sp : Nat                                  -- the main stacks: from the registers, or in a task from the scheduler's record
  rp : Nat
  hp : Nat                                  -- collected memory in use
  lhp : Nat                                 -- permanent memory in use
  live : Nat → Bool
  tsp : Nat → Nat                           -- a task's stacks: from its record, or for the one that runs from the registers
  trp : Nat → Nat
  slots : Nat                               -- where they begin, how many there are, and the size of each
  count : Nat
  size : Nat
  used : Nat → Nat                          -- how much of each slot has ever had something in it

variable (w : World)
def World.low (k : Nat) := w.slots + k * w.size
def taskAt (t : Nat) := arena + t * taskCells
def record (t : Nat) := table + 16 * t

/-- The search is made with a sound world: the stacks are where they belong, and the slots are in permanent memory. -/
structure World.Fits : Prop where
  sp : w.sp ≤ dsEnd
  rp : dsEnd ≤ w.rp ∧ w.rp ≤ rsEnd
  hp : heap ≤ w.hp ∧ w.hp ≤ heapEnd
  lhp : w.slots + w.count * w.size ≤ w.lhp ∧ w.lhp ≤ arena
  slots : loader ≤ w.slots
  task : ∀ t < tasks, taskAt t ≤ w.tsp t ∧ w.tsp t ≤ taskAt t + taskDs ∧ taskAt t + taskDs ≤ w.trp t ∧ w.trp t ≤ taskAt t + taskCells

/-! ## 2. Collected memory -/

/-- The flags of an object: 0 when it is free; its kind is a quarter of them. -/
def kind (M : Mem) (o : Nat) : Int := M (o + 1) / 4
/-- Where the cells of the object at o end that are looked at (from o + 16): labels po-context, po-closure, po-two and po-other of g2m/pointers. -/
def ends (M : Mem) (o : Nat) : Nat :=
  if kind M o = 1 then o + 17 + (M (o + 17) * 2).toNat + 2 else
  if kind M o = 2 then o + 16 + 5 else
  if kind M o = 7 then o + 16 + (M (o + 16)).toNat + 2 else
  o + (M o).toNat
/-- Objects that are passed over: free ones, and strings. -/
def passed (M : Mem) (o : Nat) : Prop := kind M o = 0 ∨ kind M o = 6
instance (M o) : Decidable (passed M o) := by unfold passed; infer_instance

/-- The part of g2m/pointers that goes from object to object. -/
def walk (M : Mem) (low size : Int) (hp : Nat) : Nat → Nat → Nat
  | 0, _ => 0
  | fuel + 1, o => if o < hp then
      (if passed M o then 0 else pointers M low size (o + 16) (ends M o - (o + 16))) + walk M low size hp fuel (o + (M o).toNat)
    else 0

/-- Collected memory is a row of objects up to hp, each at least 32 cells; that is what the allocator makes and the collector's own sweep walks along. -/
inductive Tiled (M : Mem) (hp : Nat) : Nat → List Nat → Prop
  | done : Tiled M hp hp []
  | next {o os} : 32 ≤ (M o).toNat → o < hp → Tiled M hp (o + (M o).toNat) os → Tiled M hp o (o :: os)

theorem Tiled.before {M hp o os} (h : Tiled M hp o os) : o ≤ hp := by induction h with | done => omega | next _ _ _ ih => omega
theorem Tiled.length {M hp o os} (h : Tiled M hp o os) : os.length ≤ hp - o := by
  induction h with
  | done => simp
  | next a b c ih => have := c.before; simp only [List.length_cons]; omega
/-- So each of its cells is in one object. -/
theorem Tiled.cell {M hp o os} (h : Tiled M hp o os) {a : Nat} (l : o ≤ a) (r : a < hp) : ∃ p ∈ os, p ≤ a ∧ a < p + (M p).toNat := by
  induction h with
  | done => omega
  | next s b _ ih =>
    rename_i o os _
    by_cases c : a < o + (M o).toNat
    · exact ⟨o, List.mem_cons_self, l, c⟩
    · obtain ⟨p, hp, h⟩ := ih (by omega); exact ⟨p, List.mem_cons_of_mem _ hp, h⟩

/-- The walk comes to every object. -/
theorem walk_zero {M low size hp} : ∀ {fuel o os}, Tiled M hp o os → os.length ≤ fuel → walk M low size hp fuel o = 0 →
    ∀ p ∈ os, ¬ passed M p → ∀ a, p + 16 ≤ a → a < ends M p → ¬ (low ≤ M a ∧ M a < low + size) := by
  intro fuel; induction fuel with
  | zero => intro o os _ l _ p hp; have : os = [] := List.length_eq_zero_iff.mp (by omega); subst this; cases hp
  | succ fuel ih =>
    intro o os t l z p hp np a h1 h2
    cases t with
    | done => cases hp
    | next s b t =>
      unfold walk at z; rw [if_pos b, Nat.add_eq_zero_iff] at z
      rcases List.mem_cons.mp hp with rfl | hp
      · have z := z.1; rw [if_neg np] at z; exact pointers_zero.mp z a h1 (by omega)
      · exact ih t (by simp only [List.length_cons] at l; omega) z.2 p hp np a h1 h2

/-! ## 3. The search: g2m/held, range by range -/

/-- from .. to -/
def range (from_ to : Nat) (k : Nat) := pointers w.M (w.low k) w.size from_ (to - from_)
def sum (f : Nat → Nat) : Nat → Nat | 0 => 0 | n + 1 => sum f n + f n
theorem sum_zero {f} : ∀ {n}, sum f n = 0 → ∀ i < n, f i = 0
  | 0, _, _, h => by omega
  | n + 1, z, i, h => by
    unfold sum at z; rcases Nat.lt_succ_iff_lt_or_eq.mp h with h | rfl
    · exact sum_zero (by omega) i h
    · omega

def ofTask (k t : Nat) : Nat := if w.live t then
  range w (record t) (record t + 16) k + range w (record t + 80) (record t + 96) k + range w (w.tsp t) (taskAt t + taskDs) k + range w (w.trp t) (taskAt t + taskCells) k else 0

def held (k : Nat) : Nat :=
  range w w.rp heap k + walk w.M (w.low k) w.size w.hp (w.hp - heap) heap                    -- the return stack, the runtime's cells, the objects
  + range w loader w.slots k + range w (w.low w.count) w.lhp k                                -- permanent memory
  + sum (fun j => if j = k then 0 else range w (w.low j) (w.low j + w.used j) k) w.count      -- the other slots
  + range w w.sp dsEnd k                                                                       -- the data stack
  + sum (ofTask w k) tasks

/-! ## 4. The cells that are left out -/

/-- Every cell that is neither looked at nor in the slot is one of these. -/
inductive Left (k : Nat) (os : List Nat) (a : Nat) : Prop
  | code : a < w.sp → Left k os a                                                             -- the registers of the machine, the code, and what the data stack does not use
  | belowReturn : dsEnd ≤ a → a < w.rp → Left k os a
  | header {o} : o ∈ os → o ≤ a → a < o + 16 → Left k os a
  | free {o} : o ∈ os → kind w.M o = 0 → o + 16 ≤ a → a < o + (w.M o).toNat → Left k os a
  | string {o} : o ∈ os → kind w.M o = 6 → o + 16 ≤ a → a < o + (w.M o).toNat → Left k os a
  | slack {o} : o ∈ os → ¬ passed w.M o → ends w.M o ≤ a → a < o + (w.M o).toNat → Left k os a    -- cells that an object has and does not use
  | aboveHeap : w.hp ≤ a → a < heapEnd → Left k os a
  | work : heapEnd ≤ a → a < places → Left k os a                                             -- the collector's list, which is empty when it has ended
  | placeTable : places ≤ a → a < loader → Left k os a                                        -- numbers below 1,024
  | restOfSlot {j} : j < w.count → j ≠ k → w.low j + w.used j ≤ a → a < w.low j + w.size → Left k os a
  | aboveLoader : w.lhp ≤ a → a < arena → Left k os a
  | ended {t} : t < tasks → w.live t = false → taskAt t ≤ a ∧ a < taskAt t + taskCells ∨ record t ≤ a ∧ a < record t + 16 ∨ record t + 80 ≤ a ∧ a < record t + 96 → Left k os a
  | belowTask {t} : t < tasks → taskAt t ≤ a ∧ a < w.tsp t ∨ taskAt t + taskDs ≤ a ∧ a < w.trp t → Left k os a
  | restOfTable : table + 48 ≤ a ∧ a < table + 80 ∨ table + 128 ≤ a → Left k os a

def inSlot (k a : Nat) : Prop := w.low k ≤ a ∧ a < w.low k + w.size
def hits (k a : Nat) : Prop := (w.low k : Int) ≤ w.M a ∧ w.M a < (w.low k : Int) + w.size

theorem range_zero {w : World} {f t k a} (h : range w f t k = 0) (l : f ≤ a) (r : a < t) : ¬ hits w k a := pointers_zero.mp h a l (by omega)

theorem in_some_slot {s n z a : Nat} (l : s ≤ a) (r : a < s + n * z) : ∃ j < n, s + j * z ≤ a ∧ a < s + j * z + z := by
  have hz : 0 < z := by rcases Nat.eq_zero_or_pos z with rfl | h; simp at r; omega; exact h
  refine ⟨(a - s) / z, (Nat.div_lt_iff_lt_mul hz).mpr (by omega), ?_, ?_⟩
  · have := Nat.div_mul_le_self (a - s) z; omega
  · have := Nat.lt_div_mul_add (a := a - s) hz; omega

/-- **The division is complete.**  When the search finds nothing, a cell of the memory has no number in the slot, or it is in the slot, or it is one of the cells
that were left out.  There is no other. -/
theorem everywhere {w : World} {k : Nat} {os : List Nat} (f : w.Fits) (t : Tiled w.M w.hp heap os) (z : held w k = 0) (a : Nat) (_ : a < memory) :
    ¬ hits w k a ∨ inSlot w k a ∨ Left w k os a := by
  unfold held at z
  have z1 : range w w.rp heap k = 0 := by omega
  have z2 : walk w.M (w.low k) w.size w.hp (w.hp - heap) heap = 0 := by omega
  have z3 : range w loader w.slots k = 0 := by omega
  have z4 : range w (w.low w.count) w.lhp k = 0 := by omega
  have z5 : sum (fun j => if j = k then 0 else range w (w.low j) (w.low j + w.used j) k) w.count = 0 := by omega
  have z5 := sum_zero z5
  have z6 : range w w.sp dsEnd k = 0 := by omega
  have z7 : sum (ofTask w k) tasks = 0 := by omega
  have z7 := sum_zero z7
  have fs := f.sp; have fr := f.rp; have fh := f.hp; have fl := f.lhp; have fo := f.slots
  by_cases c1 : a < w.sp; · exact .inr (.inr (.code c1))
  by_cases c2 : a < dsEnd; · exact .inl (range_zero z6 (by omega) c2)
  by_cases c3 : a < w.rp; · exact .inr (.inr (.belowReturn (by omega) c3))
  by_cases c4 : a < heap; · exact .inl (range_zero z1 (by omega) c4)
  by_cases c5 : a < w.hp
  · obtain ⟨o, ho, l, r⟩ := t.cell (by omega) c5
    by_cases h : a < o + 16; · exact .inr (.inr (.header ho l h))
    by_cases p : passed w.M o
    · rcases p with p | p
      · exact .inr (.inr (.free ho p (by omega) r))
      · exact .inr (.inr (.string ho p (by omega) r))
    by_cases e : a < ends w.M o
    · exact .inl (walk_zero t t.length z2 o ho p a (by omega) e)
    · exact .inr (.inr (.slack ho p (by omega) r))
  by_cases c6 : a < heapEnd; · exact .inr (.inr (.aboveHeap (by omega) c6))
  by_cases c7 : a < places; · exact .inr (.inr (.work (by omega) c7))
  by_cases c8 : a < loader; · exact .inr (.inr (.placeTable (by omega) c8))
  by_cases c9 : a < w.slots; · exact .inl (range_zero z3 (by omega) c9)
  by_cases c10 : a < w.slots + w.count * w.size
  · obtain ⟨j, hj, l, r⟩ := in_some_slot (by omega) c10
    by_cases e : j = k; · subst e; exact .inr (.inl ⟨l, r⟩)
    by_cases u : a < w.low j + w.used j
    · have := z5 j hj; simp only [if_neg e] at this; exact .inl (range_zero this l u)
    · exact .inr (.inr (.restOfSlot hj e (by omega) r))
  by_cases c11 : a < w.lhp; · exact .inl (range_zero z4 (by unfold World.low; omega) c11)
  by_cases c12 : a < arena; · exact .inr (.inr (.aboveLoader (by omega) c12))
  by_cases c13 : a < table
  · obtain ⟨t, ht, l, r⟩ := in_some_slot (s := arena) (n := tasks) (a := a) (z := taskCells) (by omega) (by omega)
    have ft := f.task t ht; have zt := z7 t ht; unfold ofTask at zt
    cases lv : w.live t with
    | false => exact .inr (.inr (.ended ht lv (.inl ⟨l, r⟩)))
    | true =>
      rw [if_pos lv] at zt
      by_cases d1 : a < w.tsp t; · exact .inr (.inr (.belowTask ht (.inl ⟨l, d1⟩)))
      by_cases d2 : a < taskAt t + taskDs; · exact .inl (range_zero (show range w (w.tsp t) (taskAt t + taskDs) k = 0 by omega) (by omega) d2)
      by_cases d3 : a < w.trp t; · exact .inr (.inr (.belowTask ht (.inr ⟨by omega, d3⟩)))
      exact .inl (range_zero (show range w (w.trp t) (taskAt t + taskCells) k = 0 by omega) (by omega) r)
  by_cases c14 : a < table + 48
  · obtain ⟨t, ht, l, r⟩ := in_some_slot (s := table) (n := tasks) (a := a) (z := 16) (by omega) (by omega)
    have zt := z7 t ht; unfold ofTask at zt
    cases lv : w.live t with
    | false => exact .inr (.inr (.ended ht lv (.inr (.inl (by unfold record; omega)))))
    | true => rw [if_pos lv] at zt; exact .inl (range_zero (show range w (record t) (record t + 16) k = 0 by omega) (by unfold record; omega) (by unfold record; omega))
  by_cases c15 : a < table + 80; · exact .inr (.inr (.restOfTable (.inl ⟨by omega, c15⟩)))
  by_cases c16 : a < table + 128
  · obtain ⟨t, ht, l, r⟩ := in_some_slot (s := table + 80) (n := tasks) (a := a) (z := 16) (by omega) (by omega)
    have zt := z7 t ht; unfold ofTask at zt
    cases lv : w.live t with
    | false => exact .inr (.inr (.ended ht lv (.inr (.inr (by unfold record; omega)))))
    | true => rw [if_pos lv] at zt; exact .inl (range_zero (show range w (record t + 80) (record t + 96) k = 0 by omega) (by unfold record; omega) (by unfold record; omega))
  exact .inr (.inr (.restOfTable (.inr (by omega))))

/-! ## 5. What is assumed, and what follows -/

/-- `uses a`: the program, or the runtime for it, may still read the cell a before it writes it.  This is what is ASSUMED of the runtime and of compiled code: a cell
that is left out is not used, or what it has is not an address in the slot.  Each line can be looked at for itself. -/
structure Sound (w : World) (k : Nat) (os : List Nat) (uses : Nat → Prop) : Prop where
  /-- code has addresses of code, of tables and of variables, but none of a module's text; the registers have none; below its top the data stack is not used -/
  code : ∀ a < w.sp, uses a → ¬ hits w k a
  belowReturn : ∀ a, dsEnd ≤ a → a < w.rp → ¬ uses a
  /-- an object's size and flags, which are smaller than any slot's address; nothing reads the other 14 -/
  header : ∀ o ∈ os, ∀ a, o ≤ a → a < o + 16 → uses a → ¬ hits w k a
  /-- the collector has just been: what it frees nobody has -/
  free : ∀ o ∈ os, kind w.M o = 0 → ∀ a, o + 16 ≤ a → a < o + (w.M o).toNat → ¬ uses a
  /-- a length and bytes -/
  string : ∀ o ∈ os, kind w.M o = 6 → ∀ a, o + 16 ≤ a → a < o + (w.M o).toNat → uses a → ¬ hits w k a
  slack : ∀ o ∈ os, ¬ passed w.M o → ∀ a, ends w.M o ≤ a → a < o + (w.M o).toNat → ¬ uses a
  aboveHeap : ∀ a, w.hp ≤ a → a < heapEnd → ¬ uses a
  work : ∀ a, heapEnd ≤ a → a < places → ¬ uses a
  placeTable : ∀ a, places ≤ a → a < loader → w.M a < 1024
  /-- the loader writes to a slot only below what it has put in its record of used cells -/
  restOfSlot : ∀ j < w.count, j ≠ k → ∀ a, w.low j + w.used j ≤ a → a < w.low j + w.size → ¬ uses a
  aboveLoader : ∀ a, w.lhp ≤ a → a < arena → ¬ uses a
  ended : ∀ t < tasks, w.live t = false → ∀ a, (taskAt t ≤ a ∧ a < taskAt t + taskCells ∨ record t ≤ a ∧ a < record t + 16 ∨ record t + 80 ≤ a ∧ a < record t + 96) →
    uses a → ¬ hits w k a
  belowTask : ∀ t < tasks, ∀ a, (taskAt t ≤ a ∧ a < w.tsp t ∨ taskAt t + taskDs ≤ a ∧ a < w.trp t) → ¬ uses a
  restOfTable : ∀ a, (table + 48 ≤ a ∧ a < table + 80 ∨ table + 128 ≤ a) → ¬ uses a

/-- **The search is complete.**  If it finds nothing, no cell that is still used, anywhere in the memory but in the slot itself, has a number in the slot. -/
theorem search_complete {w : World} {k : Nat} {os : List Nat} {uses : Nat → Prop} (f : w.Fits) (t : Tiled w.M w.hp heap os) (s : Sound w k os uses) (z : held w k = 0) :
    ∀ a < memory, uses a → ¬ inSlot w k a → ¬ hits w k a := by
  intro a m u n
  rcases everywhere f t z a m with h | h | h
  · exact h
  · exact absurd h n
  · cases h with
    | code h => exact s.code a h u
    | belowReturn h h' => exact absurd u (s.belowReturn a h h')
    | header o h h' => exact s.header _ o a h h' u
    | free o p h h' => exact absurd u (s.free _ o p a h h')
    | string o p h h' => exact s.string _ o p a h h' u
    | slack o p h h' => exact absurd u (s.slack _ o p a h h')
    | aboveHeap h h' => exact absurd u (s.aboveHeap a h h')
    | work h h' => exact absurd u (s.work a h h')
    | placeTable h h' =>
      have := s.placeTable a h h'; have := f.slots; intro hit; have := hit.1
      have : w.slots ≤ w.low k := Nat.le_add_right _ _
      omega
    | restOfSlot j e h h' => exact absurd u (s.restOfSlot _ j e a h h')
    | aboveLoader h h' => exact absurd u (s.aboveLoader a h h')
    | ended t l h => exact s.ended _ t l a h u
    | belowTask t h => exact absurd u (s.belowTask _ t a h)
    | restOfTable h => exact absurd u (s.restOfTable a h)

/-- With Modules.reuse_safe: after a search that finds nothing, anything may be written in the slot, and the program reads the same as before.
`leads v b`: b is a cell of what the number v is an address in. -/
theorem slot_reuse {w : World} {k : Nat} {os : List Nat} {uses : Nat → Prop} {M' : Mem} {root : Nat → Prop} {leads : Int → Nat → Prop}
    (f : w.Fits) (t : Tiled w.M w.hp heap os) (s : Sound w k os uses) (z : held w k = 0)
    (whole : ∀ v b, leads v b → inSlot w k b → (w.low k : Int) ≤ v ∧ v < (w.low k : Int) + w.size)     -- an address in the slot is a number in the slot
    (inside : ∀ a, uses a → a < memory)
    (roots : ∀ a, root a → uses a ∧ ¬ inSlot w k a)                                          -- what the program has at hand is used, and it is not running in the slot
    (follow : ∀ a b, uses a → leads (w.M a) b → uses b)                                       -- what a used cell leads to is used
    (other : ∀ a, ¬ inSlot w k a → M' a = w.M a) :
    (∀ a, Reach w.M root leads a → ¬ inSlot w k a) ∧ (∀ a, Reach M' root leads a ↔ Reach w.M root leads a) ∧ (∀ a, Reach w.M root leads a → M' a = w.M a) :=
  reuse_safe (seen := fun a => uses a ∧ ¬ inSlot w k a) whole roots
    (fun a b h l => (Classical.em (inSlot w k b)).elim .inr (fun n => .inl ⟨follow a b h.1 l, n⟩))
    (fun _ h => h.2) (fun a h => search_complete f t s z a (inside a h.1) h.1 h.2) other

/-! The regions have no holes and do not overlap: the constants, checked against each other. -/
theorem layout : dsEnd < rsEnd ∧ rsEnd < heap ∧ heap < heapEnd ∧ heapEnd < places ∧ places + 1024 = loader ∧ loader < arena ∧
    arena + tasks * taskCells = table ∧ table + 128 ≤ memory ∧ taskDs < taskCells := by decide

/-- For check-search.py: is the cell a looked at?  `o`: the object that it is in, if it is in collected memory. -/
def looked (k o a : Nat) : Bool :=
  (w.sp ≤ a && a < dsEnd) || (w.rp ≤ a && a < heap) || (heap ≤ a && a < w.hp && !decide (passed w.M o) && o + 16 ≤ a && a < ends w.M o) ||
  (loader ≤ a && a < w.slots) || (w.low w.count ≤ a && a < w.lhp) || (List.range w.count).any (fun j => j != k && w.low j ≤ a && a < w.low j + w.used j) ||
  (List.range tasks).any fun t => w.live t && ((record t ≤ a && a < record t + 16) || (record t + 80 ≤ a && a < record t + 96) ||
    (w.tsp t ≤ a && a < taskAt t + taskDs) || (w.trp t ≤ a && a < taskAt t + taskCells))

end Glon.Search
#print axioms Glon.Search.everywhere
#print axioms Glon.Search.search_complete
#print axioms Glon.Search.slot_reuse
