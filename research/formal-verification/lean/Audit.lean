/- Prints the axioms each main theorem depends on. Expected: only Lean's
standard axioms (propext, Classical.choice, Quot.sound); never sorryAx. -/
import S1
open S1
-- GL-FV1
#print axioms swap_spec
#print axioms toR_spec
#print axioms fromR_spec
#print axioms fetchR_spec
#print axioms exit_spec
#print axioms branch_spec
#print axioms lit_spec
#print axioms call_spec
#print axioms sq_spec
#print axioms add_spec
#print axioms sumsq_spec
#print axioms After.seq
#print axioms Mem.rd_wr_ne
-- GL-FV2 Phase 0: determinism
#print axioms step_deterministic
#print axioms exec_deterministic
#print axioms Mem.ext_rd
#print axioms step_congr
#print axioms exec_congr
#print axioms After.and
#print axioms After.unique
#print axioms exec_halted_stable
#print axioms exec_faulted_stable
-- GL-FV2 Phase 0: primitives
#print axioms dup_spec
#print axioms drop_spec
#print axioms fetch_spec
#print axioms store_spec
#print axioms zbranch_taken_spec
#print axioms zbranch_not_taken_spec
#print axioms halt_spec
#print axioms badOpcode_spec
#print axioms hostBin_spec
#print axioms hostAdd_spec
#print axioms hostSub_spec
#print axioms hostMul_spec
#print axioms hostDiv_spec
#print axioms hostMod_spec
#print axioms hostEq_spec
#print axioms hostNe_spec
#print axioms hostLt_spec
#print axioms hostGt_spec
#print axioms hostLe_spec
#print axioms hostGe_spec
#print axioms hostNeg_spec
#print axioms hostAlloc_spec
#print axioms hostPutchar_spec
#print axioms hostPrint_spec
#print axioms hostDump_spec
#print axioms hostDiv_zero
#print axioms hostMod_zero
#print axioms hostAdd_overflow
#print axioms hostBad_spec
-- GL-FV2 Phase 0: laws
#print axioms swap_exact
#print axioms toR_fromR
#print axioms fromR_toR
#print axioms call_exit_spec
#print axioms call_sq_spec
#print axioms Mem.rd_load_out
#print axioms Mem.codeAt_load
#print axioms sumsqWitness_applies
