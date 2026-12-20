/- Prints the axioms each main theorem depends on. Expected: only Lean's
standard axioms (propext, Classical.choice, Quot.sound); never sorryAx. -/
import S1
open S1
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
