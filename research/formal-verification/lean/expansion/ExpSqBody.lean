/- Instruction-level expansion of one SUMSQS iteration (61 instructions, SQ's included):
the statement of `sq_body`, proved by symbolic execution of every instruction, with no
word contracts; then the same code-preservation step as the library proof. -/
import S1
namespace S1
variable {c : Cfg}

set_option maxHeartbeats 2000000 in
theorem sq_body_exp (s : Mem c) (p q lsp rp acc n : Int) (hL : SqLayout c p q lsp rp)
    (hh : SqHead p q lsp rp s acc n) (hn : n ≠ 0) (hfit : c.fits (n * n))
    (hfa : c.fits (acc + n * n)) (hfn : c.fits (n - 1)) :
    After 61 s fun s' => SqHead p q lsp rp s' (acc + n * n) (n - 1) ∧
      Frame s s' (sqBodyFp lsp rp) := by
  have hN := c.hN
  have hL' := hL
  obtain ⟨hp, hpq, hqs, hsr, hrN⟩ := hL'
  obtain ⟨hip, hsp, hrp, hn', hacc, hcode, hsq⟩ := hh
  have hc := hcode
  have hs := hsq
  have hmB := Cfg.fitsB_iff.mpr hfit
  have hfaB := Cfg.fitsB_iff.mpr hfa
  have hfnB := Cfg.fitsB_iff.mpr hfn
  simp only [sqLoopCode, callCode, tailCode, branchCode, swapCode, toRCode, fromRCode, CodeAt,
    List.cons_append, List.nil_append] at hc
  simp only [sqCode, exitCode, CodeAt, List.cons_append, List.nil_append] at hs
  s1_norm
  have hdt : decide True = true := rfl
  have hdf : decide False = false := rfl
  have hft : (false = true) = False := by simp
  have htt : (true = true) = True := by simp
  have h : After 61 s fun s' => s'.rd 0 = p + 14 ∧ s'.rd 1 = lsp ∧ s'.rd 2 = rp ∧
      s'.rd lsp = n - 1 ∧ s'.rd (lsp + 1) = acc + n * n ∧ Frame s s' (sqBodyFp lsp rp) := by
    unfold sqBodyFp
    s1_run
    all_goals s1_post
  have hsql : (sqCode.length : Int) = 20 := rfl
  refine After.mono h ?_
  intro s' ⟨h1, h2, h3, h4, h5, f⟩
  exact ⟨⟨h1, h2, h3, h4, h5, sq_keep hL f hcode (by omega) (by rw [sqLoopCode_length]; omega),
    sq_keep hL f hsq (by omega) (by rw [hsql]; omega)⟩, f⟩

end S1
