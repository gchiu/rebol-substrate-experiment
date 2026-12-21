/- Instruction-level expansion of CLAMP: the statement of `clamp_spec`, four
paths of 60 to 76 instructions. -/
import S1
namespace S1
variable {c : Cfg}

set_option maxHeartbeats 2000000 in
theorem clamp_exp (s : Mem c) (p sp rp x lo hi : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (clampCode p))
    (hhi : s.rd sp = hi) (hlo : s.rd (sp + 1) = lo) (hx : s.rd (sp + 2) = x)
    (hp : 10 ≤ p) (hps : p + 114 ≤ sp - 2) (hsr : sp + 4 ≤ rp) (hrN : rp ≤ c.N) :
    After (9 + ((if x < lo then 29 else 21) + (9 + (if max x lo > hi then 29 else 21)))) s
      fun s' =>
      s'.rd 0 = p + 114 ∧ s'.rd 1 = sp + 2 ∧ s'.rd 2 = rp ∧
      s'.rd (sp + 2) = min (max x lo) hi ∧ Frame s s' (clampFp sp rp) := by
  have hN := c.hN
  simp only [clampCode, maxCode, minCode, selCode, overCode, swapCode, toRCode, fromRCode,
    CodeAt, List.cons_append, List.nil_append] at hcode
  s1_norm
  have hdt : decide True = true := rfl
  have hdf : decide False = false := rfl
  have hft : (false = true) = False := by simp
  have htt : (true = true) = True := by simp
  unfold clampFp
  by_cases h1 : x < lo
  · have hm : max x lo = lo := by omega
    rw [if_pos h1, hm]
    by_cases h2 : lo > hi
    · rw [if_pos h2]; s1_run; all_goals s1_post
    · rw [if_neg h2]; s1_run; all_goals s1_post
  · have hm : max x lo = x := by omega
    rw [if_neg h1, hm]
    by_cases h2 : x > hi
    · rw [if_pos h2]; s1_run; all_goals s1_post
    · rw [if_neg h2]; s1_run; all_goals s1_post

end S1
