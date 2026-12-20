/-
The derived words of s1.c — the exact cell sequences emitted by the frozen
assembler (asm_swap, asm_toR, asm_fromR, asm_fetchR, asm_exit, asm_call,
asm_branch) — and their contracts, proved against the MODEL.

Layout assumed by every contract (the layout s1.c documents, CODE_BASE <
DS_INIT < RS_INIT): registers and scratch below 10, code above them, the data
stack above the code, the return stack above the data stack. Each contract
states exactly which cells it may write (its footprint, as a `Frame`).
-/
import S1.Exec

namespace S1
variable {c : Cfg}

/-! ## Code, exactly as the frozen assembler emits it
(LIT 0, DUP 1, DROP 2, @ 3, ! 4, 0BRANCH 5, HOST 6; SC_A = 8, SC_B = 9;
REG_IP 0, REG_RP 2; HOST_ADD 0, HOST_SUB 1, HOST_MUL 2) -/

/-- asm_swap: LIT SC_B ! LIT SC_A ! LIT SC_B @ LIT SC_A @ -/
def swapCode : List Int := [0, 9, 4, 0, 8, 4, 0, 9, 3, 0, 8, 3]
/-- asm_toR: LIT RP @ LIT 1 SUB LIT RP ! LIT RP @ ! -/
def toRCode : List Int := [0, 2, 3, 0, 1, 6, 1, 0, 2, 4, 0, 2, 3, 4]
/-- asm_fromR: LIT RP @ @ LIT RP @ LIT 1 ADD LIT RP ! -/
def fromRCode : List Int := [0, 2, 3, 3, 0, 2, 3, 0, 1, 6, 0, 0, 2, 4]
/-- asm_fetchR: LIT RP @ @ -/
def fetchRCode : List Int := [0, 2, 3, 3]
/-- asm_exit: R@ LIT RP @ LIT 1 ADD LIT RP ! LIT IP ! -/
def exitCode : List Int := [0, 2, 3, 3, 0, 2, 3, 0, 1, 6, 0, 0, 2, 4, 0, 0, 4]
/-- asm_branch t: LIT t LIT IP ! -/
def branchCode (t : Int) : List Int := [0, t, 0, 0, 4]
/-- asm_call callee, assembled at p: LIT <cont> >R LIT callee LIT IP ! — 2 + 14 + 5 = 21
cells; asm_call patches <cont> to the address after the expansion, p + 21. -/
def callCode (p callee : Int) : List Int := [0, p + 21] ++ toRCode ++ [0, callee, 0, 0, 4]

theorem callCode_length (p q : Int) : (callCode p q).length = 21 := rfl
theorem swapCode_length : swapCode.length = 12 := rfl
theorem exitCode_length : exitCode.length = 17 := rfl

theorem exitCode_eq : exitCode = fetchRCode ++ [0, 2, 3, 0, 1, 6, 0, 0, 2, 4, 0, 0, 4] := rfl

/-- Re-base a code placement. -/
theorem CodeAt.shift {s : Mem c} {p i j : Int} {xs : List Int} :
    CodeAt s p (i + j) xs ↔ CodeAt s (p + i) j xs := by
  induction xs generalizing j with
  | nil => simp [CodeAt]
  | cons x xs ih =>
    simp only [CodeAt]
    rw [show p + (i + j) = p + i + j by omega, show i + j + 1 = i + (j + 1) by omega, ih]

macro "s1_code" h:ident : tactic => `(tactic| (
  simp only [CodeAt, swapCode, toRCode, fromRCode, fetchRCode, exitCode, branchCode,
    callCode, List.cons_append, List.nil_append] at $h:ident
  s1_norm))

/-! ## SWAP ( a b -- b a ), b on top: afterwards a is on top -/

theorem swap_spec (s : Mem c) (p sp a b : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 swapCode)
    (htop : s.rd sp = b) (hsec : s.rd (sp + 1) = a)
    (hp : 10 ≤ p) (hps : p + 12 ≤ sp - 1) (hsN : sp + 2 ≤ c.N) :
    After 8 s fun s' =>
      s'.rd 0 = p + 12 ∧ s'.rd 1 = sp ∧ s'.rd sp = a ∧ s'.rd (sp + 1) = b ∧
      Frame s s' (fun x => x = 0 ∨ x = 1 ∨ x = 8 ∨ x = 9 ∨ x = sp - 1 ∨ x = sp ∨ x = sp + 1) := by
  s1_code hcode
  s1_run
  all_goals s1_post

/-! ## >R ( x -- ) and the return stack gains x -/

theorem toR_spec (s : Mem c) (p sp rp x : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp) (hcode : CodeAt s p 0 toRCode)
    (hx : s.rd sp = x)
    (hp : 10 ≤ p) (hps : p + 14 ≤ sp - 2) (hsr : sp + 1 ≤ rp - 1) (hrN : rp ≤ c.N) :
    After 9 s fun s' =>
      s'.rd 0 = p + 14 ∧ s'.rd 1 = sp + 1 ∧ s'.rd 2 = rp - 1 ∧ s'.rd (rp - 1) = x ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = 2 ∨ y = sp - 2 ∨ y = sp - 1 ∨ y = rp - 1) := by
  have hN := c.hN
  s1_code hcode
  s1_run
  all_goals s1_post

/-! ## R> ( -- x ), x taken from the return stack -/

theorem fromR_spec (s : Mem c) (p sp rp x : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp) (hcode : CodeAt s p 0 fromRCode)
    (hx : s.rd rp = x)
    (hp : 10 ≤ p) (hps : p + 14 ≤ sp - 3) (hsr : sp ≤ rp) (hrN : rp + 1 ≤ c.N) :
    After 9 s fun s' =>
      s'.rd 0 = p + 14 ∧ s'.rd 1 = sp - 1 ∧ s'.rd 2 = rp + 1 ∧ s'.rd (sp - 1) = x ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = 2 ∨ y = sp - 3 ∨ y = sp - 2 ∨ y = sp - 1) := by
  have hN := c.hN
  s1_code hcode
  s1_run
  all_goals s1_post

/-! ## R@ ( -- x ), the return stack unchanged -/

theorem fetchR_spec (s : Mem c) (p sp rp x : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp) (hcode : CodeAt s p 0 fetchRCode)
    (hx : s.rd rp = x)
    (hp : 10 ≤ p) (hps : p + 4 ≤ sp - 1) (hsr : sp ≤ rp) (hrN : rp + 1 ≤ c.N) :
    After 3 s fun s' =>
      s'.rd 0 = p + 4 ∧ s'.rd 1 = sp - 1 ∧ s'.rd 2 = rp ∧ s'.rd (sp - 1) = x ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = sp - 1) := by
  s1_code hcode
  s1_run
  all_goals s1_post

/-! ## EXIT: return to the address on top of the return stack -/

theorem exit_spec (s : Mem c) (p sp rp ret : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp) (hcode : CodeAt s p 0 exitCode)
    (hret : s.rd rp = ret)
    (hp : 10 ≤ p) (hps : p + 17 ≤ sp - 3) (hsr : sp ≤ rp) (hrN : rp + 1 ≤ c.N) :
    After 11 s fun s' =>
      s'.rd 0 = ret ∧ s'.rd 1 = sp ∧ s'.rd 2 = rp + 1 ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = 2 ∨ y = sp - 3 ∨ y = sp - 2 ∨ y = sp - 1) := by
  have hN := c.hN
  s1_code hcode
  s1_run
  all_goals s1_post

/-! ## BRANCH t -/

theorem branch_spec (s : Mem c) (p sp t : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 (branchCode t))
    (hp : 10 ≤ p) (hps : p + 5 ≤ sp - 2) (hsN : sp ≤ c.N) :
    After 3 s fun s' =>
      s'.rd 0 = t ∧ s'.rd 1 = sp ∧ Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = sp - 2 ∨ y = sp - 1) := by
  s1_code hcode
  s1_run
  all_goals s1_post

/-! ## LIT v: the primitive, as a contract (used to build CALL's) -/

theorem lit_spec (s : Mem c) (p sp v : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [0, v])
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp - 1) (hsN : sp ≤ c.N) :
    After 1 s fun s' =>
      s'.rd 0 = p + 2 ∧ s'.rd 1 = sp - 1 ∧ s'.rd (sp - 1) = v ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = sp - 1) := by
  s1_code hcode
  s1_run
  all_goals s1_post

/-! ## CALL callee — proved FROM the LIT and >R contracts, not by re-expanding >R -/

theorem call_spec (s : Mem c) (p sp rp q : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp) (hcode : CodeAt s p 0 (callCode p q))
    (hp : 10 ≤ p) (hps : p + 21 ≤ sp - 3) (hsr : sp + 1 ≤ rp) (hrN : rp ≤ c.N) :
    After (1 + (9 + 3)) s fun s' =>
      s'.rd 0 = q ∧ s'.rd 1 = sp ∧ s'.rd 2 = rp - 1 ∧ s'.rd (rp - 1) = p + 21 ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = 2 ∨ y = sp - 3 ∨ y = sp - 2 ∨ y = sp - 1 ∨
                           y = rp - 1) := by
  -- split the code into LIT <cont>, >R, and the jump
  have hc := hcode
  simp only [callCode, CodeAt.append] at hc
  obtain ⟨⟨hlit, htoR⟩, hjmp⟩ := hc
  simp only [List.length_cons, List.length_nil, List.length_append, toRCode, Nat.zero_add,
    Nat.reduceAdd, Int.cast_ofNat_Int, Int.zero_add] at htoR hjmp
  -- 1. LIT p+21
  refine After.seq (lit_spec s p sp (p + 21) hip hsp hlit hp (by omega) (by omega)) ?_
  intro s1 ⟨h1ip, h1sp, h1top, h1f⟩
  -- 2. >R, by its contract
  have htoR1 : CodeAt s1 (p + 2) 0 toRCode := by
    have := CodeAt.frame h1f htoR (by intro k _ _; simp only [not_or, List.length_cons, List.length_nil, Nat.reduceAdd, Int.cast_ofNat_Int] at *; omega)
    simpa [toRCode] using (CodeAt.shift (i := 2) (j := 0)).mp (by simpa [toRCode] using this)
  have h1rp : s1.rd 2 = rp := by rw [h1f 2 (by omega)]; exact hrp
  refine After.seq (toR_spec s1 (p + 2) (sp - 1) rp (p + 21) h1ip h1sp h1rp htoR1 h1top
    (by omega) (by omega) (by omega) hrN) ?_
  intro s2 ⟨h2ip, h2sp, h2rp, h2ret, h2f⟩
  -- 3. LIT q LIT IP ! : symbolic
  have hj2 : CodeAt s2 p 16 [0, q, 0, 0, 4] :=
    CodeAt.frame h2f (CodeAt.frame h1f hjmp (by intro k _ _; simp only [not_or, List.length_cons, List.length_nil, Nat.reduceAdd, Int.cast_ofNat_Int] at *; omega))
      (by intro k _ _; simp only [not_or, List.length_cons, List.length_nil, Nat.reduceAdd, Int.cast_ofNat_Int] at *; omega)
  s1_code hj2
  s1_norm
  s1_run
  all_goals first
    | s1_post
    | (intro y hy
       simp only [not_or] at hy
       simp (disch := s1_disch) only [Mem.rd_wr_ne]
       rw [h2f y (by omega), h1f y (by omega)])

end S1
