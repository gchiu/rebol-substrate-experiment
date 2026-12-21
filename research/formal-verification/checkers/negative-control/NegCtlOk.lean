/- VALID CONTROL, matched to NegCtl.lean (not part of the S1 library).
Built in exactly the same way, with the kernel check switched off, but the
declaration `NegCtlOk.fine : True := True.intro` is TRUE. A replaying checker must
ACCEPT this module, which shows that a rejection of NegCtl is caused by the false
declaration and not by the way the module was built. -/
import Lean
open Lean Elab Command

set_option debug.skipKernelTC true in
run_cmd liftCoreM do
  let d : Declaration := .thmDecl
    { name := `NegCtlOk.fine, levelParams := [], type := mkConst ``True,
      value := mkConst ``True.intro }
  addDecl d

theorem NegCtlOk.same : True := NegCtlOk.fine
