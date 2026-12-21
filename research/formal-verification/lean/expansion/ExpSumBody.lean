/- Instruction-level expansion of one SUM iteration (27 instructions): the
memory effect of `sum_body`, then the same code-preservation step. -/
import S1
namespace S1
variable {c : Cfg}

set_option maxHeartbeats 2000000 in
theorem sum_body_exp (s : Mem c) (p lsp rp acc n : Int) (hL : SumLayout c p lsp rp)
    (hh : SumHead p lsp rp s acc n) (hn : n ≠ 0)
    (hfa : c.fits (acc + n)) (hfn : c.fits (n - 1)) :
    After 27 s fun s' => SumHead p lsp rp s' (acc + n) (n - 1) ∧ Frame s s' (bodyFp lsp rp) := by
  have hN := c.hN
  have hL' := hL
  obtain ⟨hp, hps, hsr, hrN⟩ := hL'
  obtain ⟨hip, hsp, hrp, hn', hacc, hcode⟩ := hh
  have hc := hcode
  have hfaB := Cfg.fitsB_iff.mpr hfa
  have hfnB := Cfg.fitsB_iff.mpr hfn
  simp only [sumCode, tailCode, branchCode, swapCode, toRCode, fromRCode, CodeAt,
    List.cons_append, List.nil_append] at hc
  s1_norm
  have hdt : decide True = true := rfl
  have hdf : decide False = false := rfl
  have hft : (false = true) = False := by simp
  have htt : (true = true) = True := by simp
  have h : After 27 s fun s' => s'.rd 0 = p + 14 ∧ s'.rd 1 = lsp ∧ s'.rd 2 = rp ∧
      s'.rd lsp = n - 1 ∧ s'.rd (lsp + 1) = acc + n ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = 2 ∨ (lsp - 3 ≤ y ∧ y ≤ lsp + 1) ∨ y = rp - 1) := by
    s1_run
    all_goals s1_post
  refine After.mono h ?_
  intro s' ⟨h1, h2, h3, h4, h5, f⟩
  exact ⟨⟨h1, h2, h3, h4, h5, sum_keep hL f hcode (by omega) (by rw [sumCode_length]; omega)⟩, f⟩

end S1
