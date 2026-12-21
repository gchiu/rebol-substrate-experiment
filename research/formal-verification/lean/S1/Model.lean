/-
GL-FV1 — a formal model of the frozen S1 machine (s1.c / s1.h at tag s1-frozen-v1,
f90496c26dc45c7a387d8fc8639cd2781507d3d2).

This file is the MODEL. Theorems in this project are about this model. Whether the
compiled C program s1.c behaves like it is a separate question, addressed only
empirically (differential testing, see diff/), never by proof here.

Design rules
* One step of `step` = one iteration of the `for (;;)` loop in `s1_run`.
* Where C defines the behaviour, the model follows it.
* Every case where the C code has undefined behaviour (UB) is an explicit `Fault`.
  The two error paths that C *does* define (unknown opcode: print and return;
  unknown host id: print and continue) are also faults, `badOpcode` and `badHost`,
  because they are invalid programs.  The table in the GL-FV1 report records,
  for every fault, what the real C program does instead.
* Parameters: memory size `N` (MEM_CELLS) and cell width `w` (intptr_t), so one
  model covers the 64-bit, 32-bit (wasm32) and memory-profile builds.
-/
namespace S1

/-- Build parameters. `hN`: every memory address is a representable cell.
`hR` (GL-FV2-R, review finding F8): memory holds at least the four registers and the
scratch cells 8 and 9 that the frozen assembler uses. Without it, a configuration with
`N < 4` would make the model's register writes silent no-ops where C would access out of
bounds. Every real build (MEM_CELLS ≥ 4096) satisfies it. -/
structure Cfg where
  N  : Nat
  w  : Nat
  hw : 1 ≤ w
  hN : (N : Int) < 2 ^ (w - 1)
  hR : 10 ≤ N

/-- The frozen 64-bit build: MEM_CELLS = 65536, intptr_t = 64 bits. -/
def c64 : Cfg := ⟨65536, 64, by decide, by decide, by decide⟩

variable {c : Cfg}

def Cfg.minC (c : Cfg) : Int := -(2 ^ (c.w - 1))
def Cfg.maxC (c : Cfg) : Int := 2 ^ (c.w - 1) - 1

/-- `v` is representable in a cell (C: no signed overflow). -/
abbrev Cfg.fits (c : Cfg) (v : Int) : Prop := c.minC ≤ v ∧ v ≤ c.maxC

/-- The executable test of `fits`. Irreducible so that proof automation decides
it from hypotheses (via `fitsB_iff`) instead of trying to evaluate it. -/
@[irreducible] def Cfg.fitsB (c : Cfg) (v : Int) : Bool := decide (c.fits v)

theorem Cfg.fitsB_iff {c : Cfg} {v : Int} : c.fitsB v = true ↔ c.fits v := by
  unfold Cfg.fitsB; simp

/-- `a` indexes `M` (C: no out-of-bounds access). -/
abbrev Cfg.inMem (c : Cfg) (a : Int) : Prop := 0 ≤ a ∧ a < c.N

/-! ## Memory: the whole machine state, `cell M[MEM_CELLS]` -/

structure Mem (c : Cfg) where
  arr    : Array Int
  size_eq : arr.size = c.N

/-- Read `M[a]`. Out-of-range reads never happen in the model (they fault
first); returning 0 only makes the function total. -/
def Mem.rd (m : Mem c) (a : Int) : Int :=
  if h : 0 ≤ a ∧ a < c.N then m.arr[a.toNat]'(by rw [m.size_eq]; omega) else 0

/-- Write `M[a] = v`. -/
def Mem.wr (m : Mem c) (a v : Int) : Mem c :=
  if h : 0 ≤ a ∧ a < c.N then
    ⟨m.arr.set a.toNat v (by rw [m.size_eq]; omega), by simp [m.size_eq]⟩
  else m

theorem Mem.rd_wr_eq (m : Mem c) {a b : Int} (v : Int) (hab : b = a) (h : c.inMem a) :
    (m.wr a v).rd b = v := by
  subst hab
  simp only [Mem.wr, Mem.rd, h, and_self, dif_pos]
  simp

theorem Mem.rd_wr_ne (m : Mem c) {a b : Int} (v : Int) (hab : b ≠ a) :
    (m.wr a v).rd b = m.rd b := by
  unfold Mem.wr
  split
  · unfold Mem.rd
    split
    · rename_i h1 h2
      simp only [Array.getElem_set]
      have : a.toNat ≠ b.toNat := by omega
      simp [this]
    · rfl
  · rfl

/-- Registers are memory-mapped (s1.h). -/
def REG_IP : Int := 0
def REG_SP : Int := 1
def REG_RP : Int := 2
def REG_HP : Int := 3

def Mem.ip (m : Mem c) : Int := m.rd 0
def Mem.sp (m : Mem c) : Int := m.rd 1
def Mem.rp (m : Mem c) : Int := m.rd 2
def Mem.hp (m : Mem c) : Int := m.rd 3

/-! ## Opcodes and host ids (s1.h) -/

def OP_LIT : Int := 0
def OP_DUP : Int := 1
def OP_DROP : Int := 2
def OP_FETCH : Int := 3
def OP_STORE : Int := 4
def OP_ZBRANCH : Int := 5
def OP_HOST : Int := 6
def OP_HALT : Int := 7

/-! ## Observable events, faults, outcomes -/

/-- Output. `putchar v`: C writes `(unsigned char)(int)v` (an implementation-
defined conversion when v is outside int). `print v`: C writes `"%ld\n"` of
`(long)v` (implementation-defined where long is narrower than intptr_t, e.g.
64-bit Windows). `dump`: the HOST_DUMP line on stderr. -/
inductive Event where
  | putchar (v : Int)
  | print (v : Int)
  | dump (ip sp rp hp top : Int)
  deriving Repr, DecidableEq

inductive Fault where
  /-- index outside `M` (C: UB) -/
  | oob (a : Int)
  /-- signed overflow in a cell operation (C: UB) -/
  | overflow
  /-- division or remainder by zero (C: UB; SIGFPE on x86-64) -/
  | divZero
  /-- one C statement modifies a cell twice, or reads and modifies it,
  without sequencing (C: UB). Arises only when a stack access touches IP or SP. -/
  | unsequenced
  /-- unknown opcode (C: prints a message and returns from s1_run) -/
  | badOpcode (op : Int)
  /-- unknown host id (C: prints a message and CONTINUES) -/
  | badHost (id : Int)
  deriving Repr, DecidableEq

inductive Outcome (c : Cfg) where
  | next (s : Mem c) (e : Option Event)
  | halt (s : Mem c)
  /-- `s` is the state the model keeps at the fault, when C defines one. Only `badOpcode`
  keeps a state: the state in which C's `s1_run` returns, i.e. after `op = M[IP++]`, so IP
  already points past the opcode. (Corrected in GL-FV2-R, review finding F1: the model
  previously kept the state from before the IP increment.) -/
  | fault (f : Fault) (s : Option (Mem c))

/-! ## Stack access: the `push`/`pop` macros of s1.c -/

/-- `pop()` = `M[SP++]`. -/
def pop (s : Mem c) : Except Fault (Int × Mem c) :=
  let sp := s.rd 1
  if sp = 1 then .error .unsequenced            -- reads M[1] while SP++ modifies it
  else if c.inMem sp then .ok (s.rd sp, s.wr 1 (sp + 1))
  else .error (.oob sp)

/-- `push(v)` = `M[--SP] = v`. -/
def push (s : Mem c) (v : Int) : Except Fault (Mem c) :=
  let sp := s.rd 1 - 1
  if sp = 1 then .error .unsequenced            -- --SP and the store both modify M[1]
  else if c.inMem sp then .ok ((s.wr 1 sp).wr sp v)
  else .error (.oob sp)

def checkFit (v : Int) : Except Fault Int :=
  if c.fitsB v then .ok v else .error .overflow

/-- `{ cell b = pop(); cell a = pop(); push(f a b); }` -/
def binop (s : Mem c) (f : Int → Int → Except Fault Int) : Except Fault (Mem c) := do
  let (b, s) ← pop s
  let (a, s) ← pop s
  let r ← f a b
  push s r

def flag (p : Bool) : Int := if p then 1 else 0

/-- `host(id)` with the data stack and registers in `s`. -/
def host (id : Int) (s : Mem c) : Except Fault (Outcome c) :=
  if id = 0 then (fun s => .next s none) <$> binop s (fun a b => checkFit (c := c) (a + b))
  else if id = 1 then (fun s => .next s none) <$> binop s (fun a b => checkFit (c := c) (a - b))
  else if id = 2 then (fun s => .next s none) <$> binop s (fun a b => checkFit (c := c) (a * b))
  else if id = 3 then (fun s => .next s none) <$> binop s (fun a b =>
      if b = 0 then .error .divZero else checkFit (c := c) (a.tdiv b))
  else if id = 4 then (fun s => .next s none) <$> binop s (fun a b =>
      if b = 0 then .error .divZero
      -- a % b is UB in C when a / b is not representable (MIN % -1)
      else if a = c.minC ∧ b = -1 then .error .overflow
      else .ok (a.tmod b))
  else if id = 5 then do                                   -- NEG
      let (v, s) ← pop s
      let r ← checkFit (c := c) (-v)
      let s ← push s r
      return .next s none
  else if id = 6 then (fun s => .next s none) <$> binop s (fun a b => .ok (flag (a == b)))
  else if id = 7 then (fun s => .next s none) <$> binop s (fun a b => .ok (flag (a != b)))
  else if id = 8 then (fun s => .next s none) <$> binop s (fun a b => .ok (flag (decide (a < b))))
  else if id = 9 then (fun s => .next s none) <$> binop s (fun a b => .ok (flag (decide (a > b))))
  else if id = 10 then (fun s => .next s none) <$> binop s (fun a b => .ok (flag (decide (a ≤ b))))
  else if id = 11 then (fun s => .next s none) <$> binop s (fun a b => .ok (flag (decide (a ≥ b))))
  else if id = 12 then do                                  -- ALLOC
      let (n, s) ← pop s
      let a := s.rd 3
      let hp ← checkFit (c := c) (a + n)
      let s ← push (s.wr 3 hp) a
      return .next s none
  else if id = 13 then do                                  -- PUTCHAR
      let (v, s) ← pop s
      return .next s (some (.putchar v))
  else if id = 14 then do                                  -- PRINT
      let (v, s) ← pop s
      return .next s (some (.print v))
  else if id = 15 then                                     -- DUMP (reads M[SP])
      let sp := s.rd 1
      if c.inMem sp then
        .ok (.next s (some (.dump (s.rd 0) sp (s.rd 2) (s.rd 3) (s.rd sp))))
      else .error (.oob sp)
  else .error (.badHost id)

/-- `M[IP++]` for an inline operand: returns the operand and the state with IP
advanced. (IP ≥ 1 here, so this read never aliases IP itself.) -/
def operand (s : Mem c) : Except Fault (Int × Mem c) :=
  let a := s.rd 0
  if c.inMem a then .ok (s.rd a, s.wr 0 (a + 1)) else .error (.oob a)

/-- Execute the instruction `op`; `s` already has IP advanced past `op`. -/
def exec1 (op : Int) (s : Mem c) : Except Fault (Outcome c) :=
  if op = 0 then do                                        -- LIT: push(M[IP++])
    let (v, s) ← operand s
    -- the store target M[SP-1] = M[0] would be modified by IP++ as well
    if s.rd 1 - 1 = 0 then throw .unsequenced
    let s ← push s v
    return .next s none
  else if op = 1 then do                                   -- DUP
    let sp := s.rd 1
    if ¬ c.inMem sp then throw (.oob sp)
    let s ← push s (s.rd sp)
    return .next s none
  else if op = 2 then do                                   -- DROP: SP++
    let sp ← checkFit (c := c) (s.rd 1 + 1)
    return .next (s.wr 1 sp) none
  else if op = 3 then do                                   -- @
    let (a, s) ← pop s
    if ¬ c.inMem a then throw (.oob a)
    let s ← push s (s.rd a)
    return .next s none
  else if op = 4 then do                                   -- !
    let (a, s) ← pop s
    let (v, s) ← pop s
    if ¬ c.inMem a then throw (.oob a)
    return .next (s.wr a v) none
  else if op = 5 then do                                   -- 0BRANCH
    let (f, s) ← pop s
    let (t, s) ← operand s
    return .next (if f = 0 then s.wr 0 t else s) none
  else if op = 6 then do                                   -- HOST
    let (id, s) ← operand s
    host id s
  else if op = 7 then return .halt s                       -- HALT (harness)
  else throw (.badOpcode op)

/-- One iteration of the `s1_run` loop: `op = M[IP++]`, then dispatch. -/
def step (s : Mem c) : Outcome c :=
  let ip := s.rd 0
  if ip = 0 then .fault .unsequenced none                  -- M[IP++] with IP = 0
  else if ¬ c.inMem ip then .fault (.oob ip) none
  else
    let op := s.rd ip
    if 0 ≤ op ∧ op ≤ 7 then
      match exec1 op (s.wr 0 (ip + 1)) with
      | .ok o => o
      | .error f => .fault f none
    else .fault (.badOpcode op) (some (s.wr 0 (ip + 1)))   -- C: IP++ happened; then return

/-! ## Runs -/

inductive Result (c : Cfg) where
  | running (s : Mem c) (tr : List Event)
  | halted (s : Mem c) (tr : List Event)
  | faulted (f : Fault) (tr : List Event)

def Result.cons (evs : List Event) : Result c → Result c
  | .running s tr => .running s (evs ++ tr)
  | .halted s tr => .halted s (evs ++ tr)
  | .faulted f tr => .faulted f (evs ++ tr)

/-- Exactly `n` steps (or fewer, if the machine halts or faults). -/
def exec : Nat → Mem c → Result c
  | 0, s => .running s []
  | n + 1, s =>
    match step s with
    | .next s' e => (exec n s').cons e.toList
    | .halt s' => .halted s' []
    | .fault f _ => .faulted f []

end S1
