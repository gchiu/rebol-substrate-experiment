/-
GL-FV2 Phase 0: the remaining GL-FV1 obligations.

* `swap_exact`: SWAP with the final value of every cell it may write.
* `toR_fromR` and `fromR_toR`: >R and R> are inverses, under stated preconditions.
* `call_exit_spec`: the general CALL/EXIT guarantee for any callee that meets an
  explicit contract, and `call_sq_spec`, which instantiates it with SQ.

The inverse and CALL theorems are proved from contracts (`After.seq`), never by
re-expanding the words. `swap_exact` is proved by symbolic execution, like
`swap_spec`. All statements are about the model.
-/
import S1.Compose

namespace S1
variable {c : Cfg}

/-! ## SWAP, exactly

`swap_spec` (GL-FV1) bounds what SWAP may write. This states the final value of
every one of those cells, so the final state is completely determined by
`(p, sp, a, b)` and the cells outside the footprint.

A finding about the informal description in GL-FV0 ("clobbers exactly M[8] and
M[9]"): SWAP also leaves its last internal literal, 9, in the cell just below the
stack (SP−1). That cell is outside the live stack, but a caller that keeps a value
there loses it. -/
theorem swap_exact (s : Mem c) (p sp a b : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 swapCode)
    (htop : s.rd sp = b) (hsec : s.rd (sp + 1) = a)
    (hp : 10 ≤ p) (hps : p + 12 ≤ sp - 1) (hsN : sp + 2 ≤ c.N) :
    After 8 s fun s' =>
      s'.rd 0 = p + 12 ∧ s'.rd 1 = sp ∧
      s'.rd sp = a ∧ s'.rd (sp + 1) = b ∧
      s'.rd 8 = a ∧ s'.rd 9 = b ∧ s'.rd (sp - 1) = 9 ∧
      Frame s s' (fun x => x = 0 ∨ x = 1 ∨ x = 8 ∨ x = 9 ∨ x = sp - 1 ∨ x = sp ∨ x = sp + 1) := by
  s1_code hcode
  s1_run
  all_goals s1_post

/-! ## >R and R> are inverses

"Inverse" here means the LIVE stack effect and the stack pointers only (GL-FV2-R, review Q8).
Neither law restores the whole state: each leaves its footprint changed (`RP-1`, or
`SP-3..SP-1` below the data stack), as the frames state. -/

/-- `>R R>` ( x -- x ): the data stack and RP are restored. It leaves IP past the
pair; the scratch cells SP−2 and SP−1 below the stack; and RP−1, which now
holds x. -/
theorem toR_fromR (s : Mem c) (p sp rp x : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (toRCode ++ fromRCode)) (hx : s.rd sp = x)
    (hp : 10 ≤ p) (hps : p + 28 ≤ sp - 2) (hsr : sp + 1 ≤ rp - 1) (hrN : rp ≤ c.N) :
    After (9 + 9) s fun s' =>
      s'.rd 0 = p + 28 ∧ s'.rd 1 = sp ∧ s'.rd 2 = rp ∧ s'.rd sp = x ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = 2 ∨ y = sp - 2 ∨ y = sp - 1 ∨ y = rp - 1) := by
  have hc := hcode
  simp only [CodeAt.append] at hc
  obtain ⟨h1, h2⟩ := hc
  have h2' : CodeAt s (p + 14) 0 fromRCode := by
    have := (CodeAt.shift (i := 14) (j := 0)).mp (by simpa [toRCode] using h2)
    exact this
  refine After.seq (toR_spec s p sp rp x hip hsp hrp h1 hx hp (by omega) hsr hrN) ?_
  intro s1 ⟨h1ip, h1sp, h1rp, h1x, h1f⟩
  have hc1 : CodeAt s1 (p + 14) 0 fromRCode :=
    CodeAt.frame h1f h2' (by intro k hk1 hk2; simp only [fromRCode, List.length_cons,
      List.length_nil] at hk2; omega)
  refine After.mono (fromR_spec s1 (p + 14) (sp + 1) (rp - 1) x h1ip h1sp h1rp hc1 h1x
    (by omega) (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨h2ip, h2sp, h2rp, h2x, h2f⟩
  have hsx : s2.rd sp = x := by rw [show sp = sp + 1 - 1 by omega]; exact h2x
  refine ⟨by rw [h2ip]; omega, by rw [h2sp]; omega, by rw [h2rp]; omega, hsx, ?_⟩
  intro y hy
  simp only [not_or] at hy
  by_cases hys : y = sp
  · rw [hys, hsx, hx]   -- SP is written by R> and restored to x
  · rw [h2f y (by simp only [not_or]; omega), h1f y (by simp only [not_or]; omega)]

/-- `R> >R` ( R: x -- x ): the return stack and SP are restored. It leaves IP
past the pair and the scratch cells SP−3 to SP−1 below the data stack. -/
theorem fromR_toR (s : Mem c) (p sp rp x : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (fromRCode ++ toRCode)) (hx : s.rd rp = x)
    (hp : 10 ≤ p) (hps : p + 28 ≤ sp - 3) (hsr : sp ≤ rp) (hrN : rp + 1 ≤ c.N) :
    After (9 + 9) s fun s' =>
      s'.rd 0 = p + 28 ∧ s'.rd 1 = sp ∧ s'.rd 2 = rp ∧ s'.rd rp = x ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = 2 ∨ y = sp - 3 ∨ y = sp - 2 ∨ y = sp - 1) := by
  have hc := hcode
  simp only [CodeAt.append] at hc
  obtain ⟨h1, h2⟩ := hc
  have h2' : CodeAt s (p + 14) 0 toRCode := by
    have := (CodeAt.shift (i := 14) (j := 0)).mp (by simpa [fromRCode] using h2)
    exact this
  refine After.seq (fromR_spec s p sp rp x hip hsp hrp h1 hx hp (by omega) hsr hrN) ?_
  intro s1 ⟨h1ip, h1sp, h1rp, h1x, h1f⟩
  have hc1 : CodeAt s1 (p + 14) 0 toRCode :=
    CodeAt.frame h1f h2' (by intro k hk1 hk2; simp only [toRCode, List.length_cons,
      List.length_nil] at hk2; omega)
  refine After.mono (toR_spec s1 (p + 14) (sp - 1) (rp + 1) x h1ip h1sp h1rp hc1 h1x
    (by omega) (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨h2ip, h2sp, h2rp, h2x, h2f⟩
  have hrx : s2.rd rp = x := by rw [show rp = rp + 1 - 1 by omega]; exact h2x
  refine ⟨by rw [h2ip]; omega, by rw [h2sp]; omega, by rw [h2rp]; omega, hrx, ?_⟩
  intro y hy
  simp only [not_or] at hy
  by_cases hyr : y = rp
  · rw [hyr, hrx, hx]   -- RP's top cell is written by >R and restored to x
  · rw [h2f y (by simp only [not_or]; omega), h1f y (by simp only [not_or]; omega)]

/-! ## The general CALL/EXIT guarantee -/

/-- The cells CALL itself may write (`call_spec`). -/
def callFp (sp rp : Int) (y : Int) : Prop :=
  y = 0 ∨ y = 1 ∨ y = 2 ∨ y = sp - 3 ∨ y = sp - 2 ∨ y = sp - 1 ∨ y = rp - 1

/-- **CALL composed with any callee that meets a contract.**

The assumptions about the callee, all explicit:
* `hcallee`: from any state with IP = q, SP = sp, RP = rp−1 and a return address
  `ret` on top of the return stack that also satisfies `Pre`, the callee runs `m`
  silent steps, **returns to `ret`**, **restores RP** to rp, and establishes
  `Post` while changing only cells in `F`. This is the callee's contract: what it
  does on the data stack is up to `Post`.
* `hpre`: `Pre` survives CALL's own writes. Formally, it holds in every state that
  agrees with `s` outside CALL's footprint. In practice, the callee's code and
  arguments lie outside that footprint. This is STRONGER than requiring `Pre` of the
  actual post-CALL state: `Pre` may not depend on any cell CALL writes (registers, the
  scratch cells SP−3..SP−1, the return slot RP−1), except through `hcallee`'s explicit
  `ret`. A sufficient, deliberate restriction (GL-FV2-R, review finding F9).

Conclusion: CALL followed by the callee behaves as the callee's contract, then
continues at p + 21, after the CALL, with RP restored. Only cells in CALL's
footprint or in `F` change. -/
theorem call_exit_spec (s : Mem c) (p sp rp q : Int) (m : Nat)
    (Pre Post : Mem c → Prop) (F : Int → Prop)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (callCode p q))
    (hp : 10 ≤ p) (hps : p + 21 ≤ sp - 3) (hsr : sp + 1 ≤ rp) (hrN : rp ≤ c.N)
    (hpre : ∀ t, Frame s t (callFp sp rp) → Pre t)
    (hcallee : ∀ (t : Mem c) (ret : Int), t.rd 0 = q → t.rd 1 = sp → t.rd 2 = rp - 1 →
        t.rd (rp - 1) = ret → Pre t →
        After m t fun t' => t'.rd 0 = ret ∧ t'.rd 2 = rp ∧ Post t' ∧ Frame t t' F) :
    After (13 + m) s fun s' =>
      s'.rd 0 = p + 21 ∧ s'.rd 2 = rp ∧ Post s' ∧
      Frame s s' (fun y => callFp sp rp y ∨ F y) := by
  refine After.seq (call_spec s p sp rp q hip hsp hrp hcode hp hps hsr hrN) ?_
  intro s1 ⟨h1ip, h1sp, h1rp, h1ret, h1f⟩
  refine After.mono (hcallee s1 (p + 21) h1ip h1sp h1rp h1ret (hpre s1 h1f)) ?_
  intro s2 ⟨h2ip, h2rp, h2post, h2f⟩
  refine ⟨h2ip, h2rp, h2post, ?_⟩
  intro y hy
  simp only [not_or] at hy
  rw [h2f y hy.2, h1f y hy.1]

/-- The general theorem used with a real callee: CALL SQ ( x -- x·x ), proved
from `call_exit_spec` and `sq_spec` alone. -/
theorem call_sq_spec (s : Mem c) (p q sp rp x : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (callCode p q)) (hsq : CodeAt s q 0 sqCode)
    (hx : s.rd sp = x) (hfit : c.fits (x * x))
    (hp : 10 ≤ p) (hpq : p + 21 ≤ q) (hqs : q + 20 ≤ sp - 3) (hsr : sp + 2 ≤ rp)
    (hrN : rp ≤ c.N) :
    After (13 + 13) s fun s' =>
      s'.rd 0 = p + 21 ∧ s'.rd 2 = rp ∧ (s'.rd 1 = sp ∧ s'.rd sp = x * x) ∧
      Frame s s' (fun y => callFp sp rp y ∨
        (y = 0 ∨ y = 1 ∨ y = 2 ∨ y = sp - 3 ∨ y = sp - 2 ∨ y = sp - 1 ∨ y = sp)) := by
  refine call_exit_spec s p sp rp q 13
    (fun t => CodeAt t q 0 sqCode ∧ t.rd sp = x)
    (fun t => t.rd 1 = sp ∧ t.rd sp = x * x)
    (fun y => y = 0 ∨ y = 1 ∨ y = 2 ∨ y = sp - 3 ∨ y = sp - 2 ∨ y = sp - 1 ∨ y = sp)
    hip hsp hrp hcode hp (by omega) (by omega) hrN ?_ ?_
  · -- Pre survives CALL's writes: SQ's code and x lie outside CALL's footprint
    intro t ht
    refine ⟨CodeAt.keep ht hsq ?_, ?_⟩
    · intro k hk1 hk2
      have : (sqCode.length : Int) = 20 := rfl
      simp only [callFp, not_or]
      omega
    · rw [ht sp (by simp only [callFp, not_or]; omega)]; exact hx
  · -- SQ meets the callee contract
    intro t ret h0 h1 h2 hret ⟨hcq, htx⟩
    refine After.mono (sq_spec t q sp (rp - 1) x ret h0 h1 h2 hcq htx hret hfit
      (by omega) hqs (by omega) (by omega)) ?_
    intro t' ⟨h'ip, h'sp, h'rp, h'x, h'f⟩
    exact ⟨h'ip, by rw [h'rp]; omega, ⟨h'sp, h'x⟩, h'f⟩

end S1
