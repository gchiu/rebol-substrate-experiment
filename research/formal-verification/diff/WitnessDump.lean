/- Prints the code of the GL-FV2 Phase 1–2 witnesses, taken from the checked
Lean definitions, for diff/witness_fv2.py. Run with LEAN_PATH set to the
library build: lean diff/WitnessDump.lean -/
import S1
open S1

def cells (l : List Int) : String := " ".intercalate (l.map toString)

#eval IO.println ("max " ++ cells (maxCode 256))
#eval IO.println ("abs " ++ cells (absCode 256))
#eval IO.println ("clamp " ++ cells (clampCode 256))
#eval IO.println ("sum " ++ cells (sumCode 256))
#eval IO.println ("sqloop " ++ cells (sqLoopCode 256 400))
#eval IO.println ("sq " ++ cells sqCode)
#eval IO.println ("cd " ++ cells (cdCode 256))
#eval IO.println ("min " ++ cells (minCode 256))
#eval IO.println ("seleq " ++ cells (selCode 256 6))
#eval IO.println ("sumprint " ++ cells (sumPrintCode 256))
#eval IO.println ("minC " ++ toString c64.minC)
#eval IO.println ("maxC " ++ toString c64.maxC)
