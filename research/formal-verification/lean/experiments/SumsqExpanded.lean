/-
EXPERIMENT (not part of the library): SUMSQ proved WITHOUT contracts, by
symbolic execution of all 61 instructions over the full code of SUMSQ, CALL,
SWAP, SQ and EXIT. Used only to compare cost with the compositional proof.

RESULT (2026-12-21, Lean 4.33.1, 5.9 GB machine): did NOT finish. Stopped after
218 s at 4.8 GB resident memory to avoid exhausting memory. The compositional
proof in S1/Compose.lean checks in about 7 s. Not built by `lake build`.
-/
import S1
namespace S1
variable {c : Cfg}
set_option maxHeartbeats 0 in
set_option maxRecDepth 100000 in
theorem sumsq_spec_expanded (s : Mem c) (p q sp rp a b : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (sumsqCode p q)) (hsq : CodeAt s q 0 sqCode)
    (htop : s.rd sp = b) (hsec : s.rd (sp + 1) = a)
    (hfa : c.fits (a * a)) (hfb : c.fits (b * b)) (hfab : c.fits (b * b + a * a))
    -- layout: SUMSQ code < SQ code < data stack < return stack
    (hp : 10 ≤ p) (hpq : p + 56 ≤ q) (hqs : q + 20 ≤ sp - 3) (hsr : sp + 2 ≤ rp - 1)
    (hrN : rp ≤ c.N) :
    After (13 + (13 + (8 + (13 + (13 + 1))))) s fun s' =>
      s'.rd 0 = p + 56 ∧ s'.rd 1 = sp + 1 ∧ s'.rd 2 = rp ∧ s'.rd (sp + 1) = a * a + b * b ∧
      Frame s s' (sumsqFp sp rp) := by
  have hN := c.hN
  simp only [sumsqCode, sqCode, callCode, toRCode, swapCode, exitCode, CodeAt.append,
    List.length_append, List.length_cons, List.length_nil, Nat.reduceAdd, Int.cast_ofNat_Int,
    Int.zero_add, List.cons_append, List.nil_append, CodeAt] at hcode hsq
  s1_norm
  s1_run
  all_goals first
    | s1_post
    | (intro y hy
       simp only [sumsqFp] at hy
       simp (disch := s1_disch) only [Mem.rd_wr_ne])
end S1
