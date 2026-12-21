/-
GL-FV2 Phase 2: composing words that produce output.

`Runs n s tr Q`: after exactly n steps from `s` the machine is still running,
has produced exactly the events `tr`, and is in a state satisfying `Q`.
`After` is the special case tr = []. `Runs.seq` concatenates traces, so the
output of a word is proved from the outputs of its parts, like its effect on
memory.

Two uses:
  COUNTDOWN ( n -- )   prints n, n-1, ..., 1:
    p+0 L: DUP 0BRANCH E   p+3 DUP PRINT   p+6 LIT 1 SUB   p+10 BRANCH L   p+15 E: DROP
  SUMPRINT ( n -- )    SUM followed by PRINT: the loop of Loop.lean, then output.

All statements are about the model.
-/
import S1.Loop

namespace S1
variable {c : Cfg}

def Runs (n : Nat) (s : Mem c) (tr : List Event) (Q : Mem c → Prop) : Prop :=
  match exec n s with
  | .running s' tr' => tr' = tr ∧ Q s'
  | _ => False

theorem Runs.of_after {n : Nat} {s : Mem c} {Q : Mem c → Prop} (h : After n s Q) :
    Runs n s [] Q := by
  unfold After at h; unfold Runs
  cases hx : exec n s with
  | running s' tr =>
    rw [hx] at h
    cases tr with
    | nil => simp only [hx]; first | exact ⟨rfl, h⟩ | exact ⟨trivial, h⟩ | exact h
    | cons _ _ => exact h.elim
  | halted _ _ => rw [hx] at h; exact h.elim
  | faulted _ _ => rw [hx] at h; exact h.elim

theorem Runs.mono {n : Nat} {s : Mem c} {tr : List Event} {Q R : Mem c → Prop}
    (h : Runs n s tr Q) (hQR : ∀ s', Q s' → R s') : Runs n s tr R := by
  unfold Runs at *
  split at h
  · exact ⟨h.1, hQR _ h.2⟩
  · exact h.elim

/-- **Sequential composition with output**: the traces concatenate. -/
theorem Runs.seq {n m : Nat} {s : Mem c} {t1 t2 : List Event} {Q R : Mem c → Prop}
    (h1 : Runs n s t1 Q) (h2 : ∀ s', Q s' → Runs m s' t2 R) : Runs (n + m) s (t1 ++ t2) R := by
  unfold Runs at *
  rw [exec_add]
  cases hx : exec n s with
  | running s' tr =>
    rw [hx] at h1
    obtain ⟨rfl, hq⟩ := h1
    have h := h2 s' hq
    cases hy : exec m s' with
    | running s'' tr' =>
      rw [hy] at h
      obtain ⟨rfl, hr⟩ := h
      simp only [hy, Result.cons]
      first | exact ⟨rfl, hr⟩ | exact ⟨trivial, hr⟩ | exact hr
    | halted _ _ => rw [hy] at h; exact h.elim
    | faulted _ _ => rw [hy] at h; exact h.elim
  | halted _ _ => rw [hx] at h1; exact h1.elim
  | faulted _ _ => rw [hx] at h1; exact h1.elim

/-- A silent run, then a run with output. -/
theorem Runs.seqA {n m : Nat} {s : Mem c} {t : List Event} {Q R : Mem c → Prop}
    (h1 : After n s Q) (h2 : ∀ s', Q s' → Runs m s' t R) : Runs (n + m) s t R := by
  simpa using Runs.seq (Runs.of_after h1) h2

/-- One step with an event is a one-step run with that one-event trace. -/
theorem Runs.of_stepOut {s : Mem c} {e : Event} {Q : Mem c → Prop}
    (h : StepOut s (some e) Q) : Runs 1 s [e] Q := by
  unfold StepOut at h; unfold Runs
  simp only [exec]
  split at h
  · rename_i s' e' he
    obtain ⟨rfl, hq⟩ := h
    rw [he]
    exact ⟨rfl, hq⟩
  · exact h.elim

/-! ## COUNTDOWN -/

def cdCode (p : Int) : List Int :=
  [1] ++ [5, p + 15] ++ [1] ++ [6, 14] ++ [0, 1] ++ [6, 1] ++ branchCode p ++ [2]

theorem cdCode_length (p : Int) : (cdCode p).length = 16 := rfl

theorem cdCode_parts {s : Mem c} {p : Int} (h : CodeAt s p 0 (cdCode p)) :
    CodeAt s p 0 [1] ∧ CodeAt s (p + 1) 0 [5, p + 15] ∧ CodeAt s (p + 3) 0 [1] ∧
    CodeAt s (p + 4) 0 [6, 14] ∧ CodeAt s (p + 6) 0 [0, 1] ∧ CodeAt s (p + 8) 0 [6, 1] ∧
    CodeAt s (p + 10) 0 (branchCode p) ∧ CodeAt s (p + 15) 0 [2] := by
  simp only [cdCode, CodeAt.append, List.length_append, branchCode_length, List.length_cons,
    List.length_nil, Nat.reduceAdd, Int.cast_ofNat_Int, Int.zero_add] at h
  obtain ⟨⟨⟨⟨⟨⟨⟨h1, h2⟩, h3⟩, h4⟩, h5⟩, h6⟩, h7⟩, h8⟩ := h
  exact ⟨h1, h2.rebase, h3.rebase, h4.rebase, h5.rebase, h6.rebase, h7.rebase, h8.rebase⟩

/-- What COUNTDOWN from k prints. -/
def downFrom : Nat → List Event
  | 0 => []
  | k + 1 => .print ((k : Int) + 1) :: downFrom k

def CdLayout (c : Cfg) (p sp : Int) : Prop := 10 ≤ p ∧ p + 16 ≤ sp - 2 ∧ sp + 1 ≤ c.N

def CdHead (p sp : Int) (s : Mem c) (n : Int) : Prop :=
  s.rd 0 = p ∧ s.rd 1 = sp ∧ s.rd sp = n ∧ CodeAt s p 0 (cdCode p)

def cdFp (sp : Int) (y : Int) : Prop := y = 0 ∨ y = 1 ∨ (sp - 2 ≤ y ∧ y ≤ sp)

theorem cd_keep {s s' : Mem c} {p sp : Int} (hL : CdLayout c p sp)
    (hf : Frame s s' (cdFp sp)) {q : Int} {xs : List Int} (hc : CodeAt s q 0 xs)
    (h1 : 10 ≤ q) (h2 : q + xs.length ≤ sp - 2) : CodeAt s' q 0 xs :=
  CodeAt.keep hf hc (by intro k _ _; simp only [cdFp, CdLayout] at *; omega)

theorem cdFp_gl {s s1 s2 : Mem c} {sp : Int} {fp : Int → Prop}
    (g : Frame s s1 (cdFp sp)) (f : Frame s1 s2 fp) (h : ∀ y, fp y → cdFp sp y) :
    Frame s s2 (cdFp sp) :=
  (g.trans f).mono (by intro y hy; rcases hy with hy | hy; exact hy; exact h y hy)

/-- One iteration prints n and leaves n - 1: 9 steps, trace [print n]. -/
theorem cd_body (s : Mem c) (p sp n : Int) (hL : CdLayout c p sp) (hh : CdHead p sp s n)
    (hn : n ≠ 0) (hfit : c.fits (n - 1)) :
    Runs (1 + (1 + (1 + (1 + (1 + (1 + 3)))))) s [.print n] fun s' =>
      CdHead p sp s' (n - 1) ∧ Frame s s' (cdFp sp) := by
  -- [layout]
  have hL' := hL
  obtain ⟨hp, hps, hsN⟩ := hL'
  obtain ⟨hip, hsp, hn', hcode⟩ := hh
  obtain ⟨c1, c2, c3, c4, c5, c6, c7, -⟩ := cdCode_parts hcode
  -- [algo] DUP, 0BRANCH (falls through), DUP
  refine Runs.seqA (dup_spec s p sp n hip hsp c1 hn' hp (by omega) (by omega)) ?_
  intro s1 ⟨e1ip, e1sp, e1n, e1n', f1⟩
  have g1 : Frame s s1 (cdFp sp) := f1.mono (by intro y hy; simp only [cdFp]; omega)
  refine Runs.seqA (zbranch_not_taken_spec s1 (p + 1) (sp - 1) (p + 15) n e1ip e1sp
    (cd_keep hL g1 c2 (by omega) (by simp; omega)) e1n hn (by omega) (by omega)
    (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, f2⟩
  have g2 := cdFp_gl g1 f2 (by intro y hy; simp only [cdFp]; omega)
  refine Runs.seqA (dup_spec s2 (p + 3) sp n (by rw [e2ip]; omega) (by rw [e2sp]; omega)
    (cd_keep hL g2 c3 (by omega) (by simp; omega)) (by rw [f2 _ (by omega)]; exact e1n')
    (by omega) (by omega) (by omega)) ?_
  intro s3 ⟨e3ip, e3sp, e3n, e3n', f3⟩
  have g3 := cdFp_gl g2 f3 (by intro y hy; simp only [cdFp]; omega)
  -- [algo] PRINT: the one event
  refine Runs.seq (Runs.of_stepOut (hostPrint_spec s3 (p + 4) (sp - 1) n (by rw [e3ip]; omega)
    e3sp (cd_keep hL g3 c4 (by omega) (by simp; omega)) e3n (by omega) (by omega)
    (by omega))) ?_
  intro s4 ⟨e4ip, e4sp, f4⟩
  have g4 := cdFp_gl g3 f4 (by intro y hy; simp only [cdFp]; omega)
  -- [algo] LIT 1, SUB, BRANCH
  refine Runs.seqA (lit_spec s4 (p + 6) sp 1 (by rw [e4ip]; omega) (by rw [e4sp]; omega)
    (cd_keep hL g4 c5 (by omega) (by simp; omega)) (by omega) (by omega) (by omega)) ?_
  intro s5 ⟨e5ip, e5sp, e5one, f5⟩
  have g5 := cdFp_gl g4 f5 (by intro y hy; simp only [cdFp]; omega)
  refine Runs.seqA (hostSub_spec s5 (p + 8) (sp - 1) n 1 (by rw [e5ip]; omega) e5sp e5one
    (by rw [show sp - 1 + 1 = sp by omega, f5 _ (by omega), f4 _ (by omega)]; exact e3n')
    (by omega) (by omega) (by omega) (cd_keep hL g5 c6 (by omega) (by simp; omega)) hfit) ?_
  intro s6 ⟨e6ip, e6sp, e6v, f6⟩
  have g6 := cdFp_gl g5 f6 (by intro y hy; simp only [cdFp]; omega)
  refine Runs.of_after (After.mono (branch_spec s6 (p + 10) sp p (by rw [e6ip]; omega)
    (by rw [e6sp]; omega) (cd_keep hL g6 c7 (by omega) (by rw [branchCode_length]; omega))
    (by omega) (by omega) (by omega)) ?_)
  intro s7 ⟨e7ip, e7sp, f7⟩
  have g7 := cdFp_gl g6 f7 (by intro y hy; simp only [cdFp]; omega)
  -- [layout]
  refine ⟨⟨e7ip, e7sp, ?_, cd_keep hL g7 hcode (by omega) (by rw [cdCode_length]; omega)⟩, g7⟩
  rw [f7 _ (by omega), show sp = sp - 1 + 1 by omega]; exact e6v

/-- DUP, 0BRANCH (taken), DROP. -/
theorem cd_exit (s : Mem c) (p sp : Int) (hL : CdLayout c p sp) (hh : CdHead p sp s 0) :
    After (1 + (1 + 1)) s fun s' =>
      s'.rd 0 = p + 16 ∧ s'.rd 1 = sp + 1 ∧ Frame s s' (cdFp sp) := by
  have hL' := hL
  obtain ⟨hp, hps, hsN⟩ := hL'
  obtain ⟨hip, hsp, hn', hcode⟩ := hh
  obtain ⟨c1, c2, -, -, -, -, -, c8⟩ := cdCode_parts hcode
  refine After.seq (dup_spec s p sp 0 hip hsp c1 hn' hp (by omega) (by omega)) ?_
  intro s1 ⟨e1ip, e1sp, e1n, _, f1⟩
  have g1 : Frame s s1 (cdFp sp) := f1.mono (by intro y hy; simp only [cdFp]; omega)
  refine After.seq (zbranch_taken_spec s1 (p + 1) (sp - 1) (p + 15) e1ip e1sp
    (cd_keep hL g1 c2 (by omega) (by simp; omega)) e1n (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, f2⟩
  have g2 := cdFp_gl g1 f2 (by intro y hy; simp only [cdFp]; omega)
  refine After.mono (drop_spec s2 (p + 15) sp e2ip (by rw [e2sp]; omega)
    (cd_keep hL g2 c8 (by omega) (by simp; omega)) (by omega) (by omega) (by omega)) ?_
  intro s3 ⟨e3ip, e3sp, f3⟩
  exact ⟨by rw [e3ip]; omega, e3sp, cdFp_gl g2 f3 (by intro y hy; simp only [cdFp]; omega)⟩

/-- **COUNTDOWN from k prints k, k-1, ..., 1**, in 9k + 3 steps. The trace
is proved by induction, one event per iteration, by `Runs.seq`. -/
theorem countdown_spec (p sp : Int) (hL : CdLayout c p sp) (k : Nat) :
    ∀ s : Mem c, CdHead p sp s k → c.fits k →
      Runs (9 * k + 3) s (downFrom k) fun s' =>
        s'.rd 0 = p + 16 ∧ s'.rd 1 = sp + 1 ∧ Frame s s' (cdFp sp) := by
  induction k with
  | zero =>
    intro s hh _
    exact Runs.of_after (cd_exit s p sp hL (by simpa using hh))
  | succ k ih =>
    intro s hh hfit
    have hfk : c.fits (k : Int) := Cfg.fits_of_between (by omega) (by omega) hfit
    rw [show 9 * (k + 1) + 3 = 9 + (9 * k + 3) by omega]
    refine Runs.seq (cd_body s p sp ((k : Int) + 1) hL (by simpa using hh) (by omega)
      (by simpa using hfk)) ?_
    intro s1 ⟨hh1, g1⟩
    refine Runs.mono (ih s1 (by simpa using hh1) hfk) ?_
    intro s2 ⟨h1, h2, g2⟩
    exact ⟨h1, h2, g1.trans_same g2⟩

/-! ## SUM, then PRINT -/

def sumPrintCode (p : Int) : List Int := sumCode p ++ [6, 14]

/-- **SUMPRINT ( n -- ) prints 1 + ... + n**: the silent SUM contract,
composed with PRINT's one-event contract. -/
theorem sumPrint_spec (s : Mem c) (p sp rp : Int) (n : Nat)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (sumPrintCode p)) (hn : s.rd sp = n) (hfit : c.fits (tri n))
    (hp : 10 ≤ p) (hps : p + 60 ≤ sp - 4) (hsr : sp + 2 ≤ rp) (hrN : rp ≤ c.N) :
    Runs (((1 + 8) + (27 * n + 3)) + 1) s [.print (tri n)] fun s' =>
      s'.rd 0 = p + 60 ∧ s'.rd 1 = sp + 1 ∧ Frame s s' (fun y => sumFp sp rp y ∨ y = 0 ∨ y = 1) := by
  have hc := hcode
  simp only [sumPrintCode, CodeAt.append, sumCode_length, Int.cast_ofNat_Int, Int.zero_add] at hc
  obtain ⟨hsum, hpr⟩ := hc
  refine Runs.seqA (sum_spec s p sp rp n hip hsp hrp hsum hn hfit hp (by omega) hsr hrN) ?_
  intro s1 ⟨e1ip, e1sp, _, e1v, f1⟩
  refine Runs.mono (Runs.of_stepOut (hostPrint_spec s1 (p + 58) sp (tri n) e1ip e1sp
    (CodeAt.keep f1 hpr.rebase (by intro k _ hk; simp only [sumFp]; simp at hk; omega)) e1v
    (by omega) (by omega) (by omega))) ?_
  intro s2 ⟨e2ip, e2sp, f2⟩
  exact ⟨by rw [e2ip]; omega, e2sp, f1.trans f2⟩

end S1
