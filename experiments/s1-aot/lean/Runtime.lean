/-
Runtime.lean - the part of s1_aot.c that decides which translated block may run, and what it does
when code changes, in Lean.  RuntimeProof.lean proves it right.  Names are those of s1_aot.c.

The blocks run as BlocksProof.lean proved them.  That this file says what the C text of s1_aot.c
does is not proved; TraceRuntime.lean runs both on the same programs and compares them turn by turn.
-/
import Blocks
open S1
namespace Aot
variable {c : Cfg}

/-! ## The frozen turn -/

/-- One turn of the frozen loop: `wstep`, and after an unknown HOST id C goes on. -/
def fstep (s : Mem c) : Outcome c :=
  match wstep s with
  | .fault (.badHost _) _ => .next (s.wr 0 (s.rd 0 + 2)) none
  | o => o

/-! ## Which blocks are alive -/

/-- A block of the table: `more` as in `translate`. -/
structure Blk where
  at_ : Int
  cells : List Int
  more : Bool

abbrev Blk.stop (b : Blk) : Int := b.at_ + b.cells.length
abbrev Blk.has (b : Blk) (a : Int) : Prop := b.at_ ≤ a ∧ a < b.stop

/-- `native[]`, `covered[]` and `seen[]`. -/
structure Tab where
  native : Int → Nat
  covered : Int → Nat
  seen : Int → Int

/-- memcmp(M + at, was + b->was, ...) == 0 -/
def same (m : Int → Int) : Int → List Int → Bool
  | _, [] => true
  | a, v :: r => m a == v && same m (a + 1) r

/-- Block `n` comes alive. -/
def Tab.add (t : Tab) (n : Nat) (b : Blk) : Tab :=
  { t with native := fun a => if a = b.at_ then n else t.native a
           covered := fun a => if b.has a then t.covered a + 1 else t.covered a }

/-- Block `b` is dropped. -/
def Tab.drop (t : Tab) (b : Blk) : Tab :=
  { t with native := fun a => if a = b.at_ then 0 else t.native a
           covered := fun a => if b.has a then t.covered a - 1 else t.covered a }

/-- The loop of look_again(), from block `n`. -/
def lookFrom (m : Int → Int) : Nat → List Blk → Tab → Tab
  | _, [], t => t
  | n, b :: r, t => lookFrom m (n + 1) r (if same m b.at_ b.cells then t.add n b else t)

def look (bl : List Blk) (m : Int → Int) : Tab := lookFrom m 1 bl ⟨fun _ => 0, fun _ => 0, m⟩

/-- The loop of wrote(a), from block `n`. -/
def wroteFrom (m : Int → Int) (a : Int) : Nat → List Blk → Tab → Tab
  | _, [], t => t
  | n, b :: r, t =>
    wroteFrom m a (n + 1) r (if ¬ b.has a ∨ t.native b.at_ ≠ n then t else if b.cells[(a - b.at_).toNat]? = some (m a) then t else t.drop b)

def wrote (bl : List Blk) (CE : Int) (m : Int → Int) (a : Int) (t : Tab) : Tab :=
  if ¬ (0 ≤ a ∧ a < CE) ∨ t.covered a = 0 then t else wroteFrom m a 1 bl t

/-- `s1_run` starts: compare the code region with `seen`. -/
def begin_ (bl : List Blk) (CE : Int) (m : Int → Int) (t : Tab) : Tab :=
  if same (fun a => t.seen a - m a) 256 (List.replicate (CE - 256).toNat 0) then t else look bl m

/-! ## The machine -/

/-- Where s1_run is: at `enter`, at `jump`, in `GO(n, ip)`, or at NEXT inside the interpreter. -/
inductive Mode where
  | enter | jump | go (n : Nat) | next
  deriving DecidableEq, Repr

/-- `m` is C's M, which may be old in cells 0 and 1.  (C always writes them back before `enter`.) -/
structure RS (c : Cfg) where
  mode : Mode
  ip : Int
  sp : Int
  m : Mem c
  t : Tab

/-- What S1 would have in memory. -/
def RS.state (r : RS c) : Mem c := (r.m.wr 0 r.ip).wr 1 r.sp

inductive Turn (c : Cfg) where
  | go (r : RS c) (e : Option Event)
  /-- s1_run returns: HALT, or an unknown opcode.  Or else the frozen text itself does something C gives no
  meaning, which is where the model stops. -/
  | stop (o : Outcome c) (t : Tab)

/-- The machine after a frozen turn, where C has one. -/
def after : Outcome c → Option (Mem c)
  | .next s _ => some s
  | .halt s => some s
  | .fault _ s => s

abbrev Clear (c : Cfg) (r : Int) : Prop := 4 ≤ r ∧ r < c.N
abbrev Stacked (c : Cfg) (CE s : Int) : Prop := CE ≤ s ∧ s ≤ c.N - 2

/-- What careful() does to the tables.  `a`: M[sp] before the turn; `m`: M after it. -/
def looks (bl : List Blk) (N : Nat) (CE sp a : Int) (m : Int → Int) (t : Tab) : Tab :=
  if ¬ (4 ≤ sp ∧ sp < N) then look bl m
  else
    let t := wrote bl CE m a t
    if sp ≤ CE then wrote bl CE m (sp + 1) (wrote bl CE m sp (wrote bl CE m (sp - 1) t)) else t

/-- SYNC, then careful(): one frozen turn, and then the blocks it may have changed. -/
def careful (bl : List Blk) (CE ip sp : Int) (m : Mem c) (t : Tab) : Turn c :=
  let s := (m.wr 0 ip).wr 1 sp
  let o := fstep s
  let t := match after o with
    | some s' => looks bl c.N CE sp (s.rd sp) s'.rd t
    | none => t
  match o with
  | .next s' e => .go ⟨.enter, s'.rd 0, s'.rd 1, s', t⟩ e
  | o => .stop o t

/-- What one instruction of the interpreter does. -/
inductive I (c : Cfg) where
  | slow
  | halt
  | on (mode : Mode) (ip sp : Int) (m : Mem c)

/-- NEXT, or by POPPED to `enter`. -/
def popped (c : Cfg) (sp : Int) : Mode := if sp > c.N - 2 then .enter else .next

def interp (CE ip sp : Int) (m : Mem c) : I c :=
  if ip > c.N - 2 then .slow else
  let op := m.rd ip
  if op = 0 then if sp ≤ CE then .slow else .on .next (ip + 2) (sp - 1) (m.wr (sp - 1) (m.rd (ip + 1)))
  else if op = 1 then if sp ≤ CE then .slow else .on .next (ip + 1) (sp - 1) (m.wr (sp - 1) (m.rd sp))
  else if op = 2 then .on (popped c (sp + 1)) (ip + 1) (sp + 1) m
  else if op = 3 then if ¬ Plain c (m.rd sp) then .slow else .on .next (ip + 1) sp (m.wr sp (m.rd (m.rd sp)))
  else if op = 4 then
    if ¬ Free c CE (m.rd sp) then if m.rd sp ≠ 0 then .slow else .on .jump (m.rd (sp + 1)) (sp + 2) m
    else .on (popped c (sp + 2)) (ip + 1) (sp + 2) (m.wr (m.rd sp) (m.rd (sp + 1)))
  else if op = 5 then if m.rd sp = 0 then .on .jump (m.rd (ip + 1)) (sp + 1) m else .on (popped c (sp + 1)) (ip + 2) (sp + 1) m
  else if op = 6 then
    let id := m.rd (ip + 1)
    if ¬ (0 ≤ id ∧ id ≤ 11) then .slow
    else if id = 5 then .on .next (ip + 2) sp (m.wr sp (wrap c (0 - m.rd sp)))
    else if (id = 3 ∨ id = 4) ∧ (m.rd sp = 0 ∨ m.rd sp = -1) then .slow
    else .on (popped c (sp + 1)) (ip + 2) (sp + 1) (m.wr (sp + 1) (arith c id (m.rd (sp + 1)) (m.rd sp)))
  else if op = 7 then .halt
  else .slow

/-- One turn: a block, an instruction of the interpreter, or a frozen turn.
`link n a`: whether block `n` goes on to `a` with `GO(k, a)`, and which `k`; if not, with `GO_ANY(a)`.
Whatever translate.py wrote there is right, so this is left open. -/
def turn (bl : List Blk) (CE : Int) (link : Nat → Int → Option Nat) (r : RS c) : Turn c :=
  -- `(_ : Unit)`: worked out only where it is asked for
  let slow (_ : Unit) := careful bl CE r.ip r.sp r.m r.t
  let next (_ : Unit) : Turn c := match interp CE r.ip r.sp r.m with
    | .slow => slow ()
    | .halt => .stop (.halt ((r.m.wr 0 (r.ip + 1)).wr 1 r.sp)) r.t
    | .on mode ip sp m => .go ⟨mode, ip, sp, m, r.t⟩ none
  let entered (_ : Unit) := if ¬ (Clear c r.ip ∧ Stacked c CE r.sp) then slow () else next ()      -- enter_synced
  let run (n : Nat) : Turn c := match bl[n - 1]? with
    | none => .stop (.fault .unsequenced none) r.t                                -- no such label: `turn_ok`
    | some b =>
      let x := (translate b.more b.at_ b.cells).run CE r.sp ⟨fun _ => 0, r.m⟩
      if x.halted then .stop (.halt x.state) r.t
      else if x.slow then careful bl CE x.ip x.sp x.m r.t
      else .go ⟨match link n x.ip with | some k => .go k | none => .jump, x.ip, x.sp, x.m, r.t⟩ none
  let jump (_ : Unit) := if (0 ≤ r.ip ∧ r.ip < CE) ∧ r.t.native r.ip ≠ 0 then run (r.t.native r.ip) else entered ()
  match r.mode with
  | .next => next ()
  | .enter => if ¬ (Clear c r.ip ∧ Stacked c CE r.sp) then slow () else jump ()
  | .jump => jump ()
  | .go n => if n ≠ 0 ∧ r.t.native r.ip = n then run n else entered ()

/-- `s1_run(start)`, on a machine whose M is `m` and whose tables are `t`. -/
def begin (bl : List Blk) (CE start : Int) (m : Mem c) (t : Tab) : RS c :=
  let m := m.wr 0 start
  ⟨.enter, start, m.rd 1, m, begin_ bl CE m.rd t⟩

/-- At most `k` turns, and what they put out. -/
def turns (bl : List Blk) (CE : Int) (link : Nat → Int → Option Nat) : Nat → RS c → Turn c × List Event
  | 0, r => (.go r none, [])
  | k + 1, r =>
    match turn bl CE link r with
    | .go r e => let q := turns bl CE link k r; (q.1, e.toList ++ q.2)
    | o => (o, [])

/-- At most `n` turns of the frozen loop. -/
def frozen : Nat → Mem c → Outcome c × List Event
  | 0, s => (.next s none, [])
  | n + 1, s =>
    match fstep s with
    | .next s e => let q := frozen n s; (q.1, e.toList ++ q.2)
    | o => (o, [])

end Aot
