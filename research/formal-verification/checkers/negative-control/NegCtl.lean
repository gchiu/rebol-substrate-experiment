/- NEGATIVE CONTROL for the proof checkers (not part of the S1 library).
`NegCtl.bogus : False` is added with the kernel check switched off, so the compiled
.olean contains a declaration that was never kernel-checked and is false. A replaying
checker must reject this module. -/
import Lean
open Lean Elab Command

set_option debug.skipKernelTC true in
run_cmd liftCoreM do
  let d : Declaration := .thmDecl
    { name := `NegCtl.bogus, levelParams := [], type := mkConst ``False,
      value := mkConst ``True.intro }
  addDecl d

/-- If this were accepted, everything would follow. -/
theorem NegCtl.anything (p : Prop) : p := False.elim NegCtl.bogus
