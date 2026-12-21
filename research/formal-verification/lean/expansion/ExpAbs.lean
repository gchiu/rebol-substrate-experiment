/- Instruction-level expansion of ABS: the statement of `abs_spec`. -/
import S1
namespace S1
variable {c : Cfg}

set_option maxHeartbeats 2000000 in
theorem abs_exp (s : Mem c) (p sp x : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 (absCode p))
    (hx : s.rd sp = x) (hfit : c.fits (-x))
    (hp : 10 ≤ p) (hps : p + 9 ≤ sp - 2) (hsN : sp + 2 ≤ c.N) :
    After (if x < 0 then 5 else 4) s fun s' =>
      s'.rd 0 = p + 9 ∧ s'.rd 1 = sp ∧ s'.rd sp = (x.natAbs : Int) ∧ Frame s s' (absFp sp) := by
  have hN := c.hN
  have hfB := Cfg.fitsB_iff.mpr hfit
  simp only [absCode, CodeAt, List.cons_append, List.nil_append] at hcode
  s1_norm
  have hdt : decide True = true := rfl
  have hdf : decide False = false := rfl
  have hft : (false = true) = False := by simp
  have htt : (true = true) = True := by simp
  unfold absFp
  by_cases h : x < 0
  · rw [if_pos h]; s1_run; all_goals s1_post
  · rw [if_neg h]; s1_run; all_goals s1_post

end S1
