/- Instruction-level expansion of MAX: the statement of `max_spec`, proved by
symbolic execution of all 21 or 29 instructions, with no word contracts. -/
import S1
namespace S1
variable {c : Cfg}

set_option maxHeartbeats 2000000 in
theorem max_exp (s : Mem c) (p sp a b : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 (maxCode p))
    (htop : s.rd sp = b) (hsec : s.rd (sp + 1) = a)
    (hp : 10 ≤ p) (hps : p + 43 ≤ sp - 2) (hsN : sp + 2 ≤ c.N) :
    After (if a < b then 29 else 21) s fun s' =>
      s'.rd 0 = p + 43 ∧ s'.rd 1 = sp + 1 ∧ s'.rd (sp + 1) = max a b ∧ Frame s s' (selFp sp) := by
  have hN := c.hN
  simp only [maxCode, selCode, overCode, swapCode, CodeAt, List.cons_append,
    List.nil_append] at hcode
  s1_norm
  have hdt : decide True = true := rfl
  have hdf : decide False = false := rfl
  have hft : (false = true) = False := by simp
  have htt : (true = true) = True := by simp
  unfold selFp
  by_cases h : a < b
  · rw [if_pos h]; s1_run; all_goals s1_post
  · rw [if_neg h]; s1_run; all_goals s1_post

end S1
