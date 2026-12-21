/-
GL-FV2-R: further non-vacuity witnesses (DeepSeek review finding F4, question 10), and a
kernel-checked regression for the badOpcode state (finding F1).

Each theorem applies a contract to a concrete image of the frozen 64-bit build (`c64`), so its
hypotheses are shown to hold together in a real state:
* `min_spec`; the generic selector `sel_spec` with EQ, a comparison MAX and MIN do not use;
* `sumPrint_spec`;
* the exact fault theorems `sum_overflow_exact` (n = maxC), `sum_neg_exact` (n = minC),
  `sumsqs_overflow_exact` (n = 2^32) and `sumsqs_neg_exact` (n = minC);
* `badOpcode_spec` on opcode 99 at 256, with C's final state stated concretely (IP = 257).

* one small image per single-instruction or stack contract that no word witness reaches
  (fetch, store, halt, the HOST operations MUL..GE, ALLOC, PUTCHAR, DUMP, the DIV/MOD-by-zero
  and bad-host faults, R@, SWAP's exact form, and both >R/R> inverse laws);
* the older existential fault theorems `sum_overflow` and `sum_neg` (Loop.lean).

The same SUM/SUMSQS fault inputs are run on the executable model and the frozen C in
diff/witness_fv2.sh. Which contracts are covered, directly or through the proofs of witnessed
contracts, is computed from the proof terms by lean/Coverage.lean (evidence/fv2-r/).
-/
import S1.Witness2
import S1.FaultsExact

namespace S1

/-! ## MIN: a = 3, b = 7 -/

def minBase : Mem c64 := (((emptyMem64.wr 0 256).wr 1 16382).wr 16382 7).wr 16383 3
@[irreducible] def minWitness : Mem c64 := minBase.load 256 (minCode 256)

theorem minWitness_applies :
    After (if (3 : Int) > 7 then 29 else 21) minWitness fun s' =>
      s'.rd 0 = 256 + 43 ∧ s'.rd 1 = 16382 + 1 ∧ s'.rd (16382 + 1) = min 3 7 ∧
      Frame minWitness s' (selFp 16382) := by
  have hlen : ((minCode 256).length : Int) = 43 := rfl
  have rd_out : ∀ x, (x < 256 ∨ 256 + 43 ≤ x) → minWitness.rd x = minBase.rd x := by
    intro x hx; unfold minWitness; rw [Mem.rd_load_out _ _ _ _ (by rw [hlen]; omega)]
  apply min_spec minWitness 256 16382 3 7
  · rw [rd_out 0 (by omega)]; unfold minBase; wrd
  · rw [rd_out 1 (by omega)]; unfold minBase; wrd
  · unfold minWitness; exact Mem.codeAt_load _ _ _ (by omega) (by rw [hlen]; wside)
  · rw [rd_out 16382 (by omega)]; unfold minBase; wrd
  · rw [rd_out (16382 + 1) (by omega)]; unfold minBase; wrd
  all_goals wside

/-! ## The generic selector with EQ (HOST 6): a = 5, b = 5 -/

def selBase : Mem c64 := (((emptyMem64.wr 0 256).wr 1 16382).wr 16382 5).wr 16383 5
@[irreducible] def selWitness : Mem c64 := selBase.load 256 (selCode 256 6)

theorem selWitness_applies :
    After (if flag ((5 : Int) == 5) = 0 then 21 else 29) selWitness fun s' =>
      s'.rd 0 = 256 + 43 ∧ s'.rd 1 = 16382 + 1 ∧
      s'.rd (16382 + 1) = (if flag ((5 : Int) == 5) = 0 then 5 else 5) ∧
      Frame selWitness s' (selFp 16382) := by
  have hlen : ((selCode 256 6).length : Int) = 43 := rfl
  have rd_out : ∀ x, (x < 256 ∨ 256 + 43 ≤ x) → selWitness.rd x = selBase.rd x := by
    intro x hx; unfold selWitness; rw [Mem.rd_load_out _ _ _ _ (by rw [hlen]; omega)]
  apply sel_spec selWitness 256 16382 5 5 (flag ((5 : Int) == 5)) 6 _ host_eq rfl
  · rw [rd_out 0 (by omega)]; unfold selBase; wrd
  · rw [rd_out 1 (by omega)]; unfold selBase; wrd
  · unfold selWitness; exact Mem.codeAt_load _ _ _ (by omega) (by rw [hlen]; wside)
  · rw [rd_out 16382 (by omega)]; unfold selBase; wrd
  · rw [rd_out (16382 + 1) (by omega)]; unfold selBase; wrd
  all_goals wside

/-! ## SUM then PRINT: n = 4 -/

def spBase : Mem c64 := (((emptyMem64.wr 0 256).wr 1 16383).wr 2 24576).wr 16383 4
@[irreducible] def sumPrintWitness : Mem c64 := spBase.load 256 (sumPrintCode 256)

theorem sumPrintWitness_applies :
    Runs (((1 + 8) + (27 * 4 + 3)) + 1) sumPrintWitness [.print (tri 4)] fun s' =>
      s'.rd 0 = 256 + 60 ∧ s'.rd 1 = 16383 + 1 ∧
      Frame sumPrintWitness s' (fun y => sumFp 16383 24576 y ∨ y = 0 ∨ y = 1) := by
  have hlen : ((sumPrintCode 256).length : Int) = 60 := rfl
  have rd_out : ∀ x, (x < 256 ∨ 256 + 60 ≤ x) → sumPrintWitness.rd x = spBase.rd x := by
    intro x hx; unfold sumPrintWitness; rw [Mem.rd_load_out _ _ _ _ (by rw [hlen]; omega)]
  apply sumPrint_spec sumPrintWitness 256 16383 24576 4
  · rw [rd_out 0 (by omega)]; unfold spBase; wrd
  · rw [rd_out 1 (by omega)]; unfold spBase; wrd
  · rw [rd_out 2 (by omega)]; unfold spBase; wrd
  · unfold sumPrintWitness; exact Mem.codeAt_load _ _ _ (by omega) (by rw [hlen]; wside)
  · rw [rd_out 16383 (by omega)]; unfold spBase; wrd
  · rw [show tri 4 = 10 from rfl]; wside
  all_goals wside

/-! ## SUM faults: n = maxC (ADD overflow), n = minC (n < 0) -/

def sumImg (n : Int) : Mem c64 :=
  ((((emptyMem64.wr 0 256).wr 1 16383).wr 2 24576).wr 16383 n).load 256 (sumCode 256)

theorem sumImg_rd (n x : Int) (hx : x < 256 ∨ 256 + 58 ≤ x) :
    (sumImg n).rd x = ((((emptyMem64.wr 0 256).wr 1 16383).wr 2 24576).wr 16383 n).rd x := by
  unfold sumImg; rw [Mem.rd_load_out _ _ _ _ (by simp [sumCode_length]; omega)]

theorem sumImg_code (n : Int) : CodeAt (sumImg n) 256 0 (sumCode 256) := by
  unfold sumImg
  exact Mem.codeAt_load _ _ _ (by omega) (by rw [show ((sumCode 256).length : Int) = 58 from rfl]; wside)

/-- The total 1 + … + maxC does not fit (its double is maxC·(maxC+1)). -/
theorem tri_maxC_not_fits : ¬ c64.fits (tri 9223372036854775807) := by
  intro h
  have h2 := tri_closed 9223372036854775807
  generalize tri 9223372036854775807 = t at h h2
  have hmax : c64.maxC = 9223372036854775807 := rfl
  unfold Cfg.fits at h
  rw [hmax] at h
  rw [show (((9223372036854775807 : Nat) : Int)) = 9223372036854775807 from rfl] at h2
  omega

theorem sumOverflowWitness :
    ∃ j : Nat, j < 9223372036854775807 ∧
      (∀ i, i ≤ j → c64.fits (sumAcc 0 (9223372036854775807 : Nat) i)) ∧
      ¬ c64.fits (sumAcc 0 (9223372036854775807 : Nat) (j + 1)) ∧
      FaultsExactlyAt ((1 + 8) + (27 * j + 12)) (sumImg 9223372036854775807) (256 + 32)
        .overflow := by
  apply sum_overflow_exact (sumImg 9223372036854775807) 256 16383 24576 9223372036854775807
  · rw [sumImg_rd _ 0 (by omega)]; wrd
  · rw [sumImg_rd _ 1 (by omega)]; wrd
  · rw [sumImg_rd _ 2 (by omega)]; wrd
  · exact sumImg_code _
  · rw [sumImg_rd _ 16383 (by omega)]; wrd
  · exact tri_maxC_not_fits
  all_goals wside

theorem sumNegWitness :
    ∃ j : Nat, (j : Int) ≤ -c64.minC ∧ (∀ i, i < j → SumIterOk c64 0 c64.minC i) ∧
      ((¬ c64.fits (sumAcc 0 c64.minC (j + 1)) ∧
          FaultsExactlyAt ((1 + 8) + (27 * j + 12)) (sumImg c64.minC) (256 + 32) .overflow) ∨
       (c64.fits (sumAcc 0 c64.minC (j + 1)) ∧ ¬ c64.fits (c64.minC - j - 1) ∧
          FaultsExactlyAt ((1 + 8) + (27 * j + 23)) (sumImg c64.minC) (256 + 50) .overflow)) := by
  apply sum_neg_exact (sumImg c64.minC) 256 16383 24576 c64.minC
  · rw [sumImg_rd _ 0 (by omega)]; wrd
  · rw [sumImg_rd _ 1 (by omega)]; wrd
  · rw [sumImg_rd _ 2 (by omega)]; wrd
  · exact sumImg_code _
  · rw [sumImg_rd _ 16383 (by omega)]; wrd
  · exact c64.minC_neg
  all_goals wside

/-! ## SUMSQS faults: n = 2^32 (the square does not fit), n = minC -/

def sqsImg (n : Int) : Mem c64 :=
  (((((emptyMem64.wr 0 256).wr 1 16383).wr 2 24576).wr 16383 n).load 256
    (sqLoopCode 256 400)).load 400 sqCode

theorem sqsImg_rd (n x : Int) (hx : x < 256 ∨ 400 + 20 ≤ x) :
    (sqsImg n).rd x = ((((emptyMem64.wr 0 256).wr 1 16383).wr 2 24576).wr 16383 n).rd x := by
  unfold sqsImg
  rw [Mem.rd_load_out _ _ _ _ (by rw [show (sqCode.length : Int) = 20 from rfl]; omega),
    Mem.rd_load_out _ _ _ _ (by rw [show ((sqLoopCode 256 400).length : Int) = 91 from rfl]; omega)]

theorem sqsImg_code (n : Int) :
    CodeAt (sqsImg n) 256 0 (sqLoopCode 256 400) ∧ CodeAt (sqsImg n) 400 0 sqCode := by
  have hlen1 : ((sqLoopCode 256 400).length : Int) = 91 := rfl
  have hlen2 : (sqCode.length : Int) = 20 := rfl
  unfold sqsImg
  refine ⟨?_, Mem.codeAt_load _ _ _ (by omega) (by rw [hlen2]; wside)⟩
  exact CodeAt.frame (fp := fun y => 400 ≤ y ∧ y < 420)
    (fun x hx => Mem.rd_load_out _ _ _ _ (by rw [hlen2]; simp only [not_and] at hx; omega))
    (Mem.codeAt_load _ _ _ (by omega) (by rw [hlen1]; wside))
    (by intro k hk1 hk2; rw [hlen1] at hk2; omega)

/-- 1² + … + n² does not fit for n = 2^32 (it exceeds n², which already does not). -/
theorem sqsum_2pow32_not_fits : ¬ c64.fits (sqsum 4294967296) := by
  intro h
  have h2 := sqsum_closed 4294967296
  generalize sqsum 4294967296 = t at h h2
  have hmax : c64.maxC = 9223372036854775807 := rfl
  unfold Cfg.fits at h
  rw [hmax] at h
  rw [show (((4294967296 : Nat) : Int)) = 4294967296 from rfl] at h2
  omega

theorem sumsqsOverflowWitness :
    ∃ j : Nat, j < 4294967296 ∧ (∀ i, i < j → SqIterOk c64 0 (4294967296 : Nat) i) ∧
      ((¬ c64.fits (((4294967296 : Nat) - j) * ((4294967296 : Nat) - j)) ∧
          FaultsExactlyAt ((1 + 8) + (61 * j + 17)) (sqsImg 4294967296) (400 + 1) .overflow) ∨
       (c64.fits (((4294967296 : Nat) - j) * ((4294967296 : Nat) - j)) ∧
          ¬ c64.fits (sqAcc 0 (4294967296 : Nat) (j + 1)) ∧
          FaultsExactlyAt ((1 + 8) + (61 * j + 46)) (sqsImg 4294967296) (256 + 65)
            .overflow)) := by
  apply sumsqs_overflow_exact (sqsImg 4294967296) 256 400 16383 24576 4294967296
  · rw [sqsImg_rd _ 0 (by omega)]; wrd
  · rw [sqsImg_rd _ 1 (by omega)]; wrd
  · rw [sqsImg_rd _ 2 (by omega)]; wrd
  · exact (sqsImg_code _).1
  · exact (sqsImg_code _).2
  · rw [sqsImg_rd _ 16383 (by omega)]; wrd
  · exact sqsum_2pow32_not_fits
  all_goals wside

theorem sumsqsNegWitness :
    ∃ j : Nat, (j : Int) ≤ c64.maxC ∧ (∀ i, i < j → SqIterOk c64 0 c64.minC i) ∧
      ((¬ c64.fits ((c64.minC - j) * (c64.minC - j)) ∧
          FaultsExactlyAt ((1 + 8) + (61 * j + 17)) (sqsImg c64.minC) (400 + 1) .overflow) ∨
       (c64.fits ((c64.minC - j) * (c64.minC - j)) ∧ ¬ c64.fits (sqAcc 0 c64.minC (j + 1)) ∧
          FaultsExactlyAt ((1 + 8) + (61 * j + 46)) (sqsImg c64.minC) (256 + 65) .overflow) ∨
       (c64.fits ((c64.minC - j) * (c64.minC - j)) ∧ c64.fits (sqAcc 0 c64.minC (j + 1)) ∧
          ¬ c64.fits (c64.minC - j - 1) ∧
          FaultsExactlyAt ((1 + 8) + (61 * j + 57)) (sqsImg c64.minC) (256 + 83)
            .overflow)) := by
  apply sumsqs_neg_exact (sqsImg c64.minC) 256 400 16383 24576 c64.minC
  · rw [sqsImg_rd _ 0 (by omega)]; wrd
  · rw [sqsImg_rd _ 1 (by omega)]; wrd
  · rw [sqsImg_rd _ 2 (by omega)]; wrd
  · exact (sqsImg_code _).1
  · exact (sqsImg_code _).2
  · rw [sqsImg_rd _ 16383 (by omega)]; wrd
  · exact c64.minC_neg
  all_goals wside

/-! ## badOpcode: C's final state (F1 regression, kernel-checked) -/

def badopImg : Mem c64 := ((emptyMem64.wr 0 256).wr 1 16384).wr 256 99

/-- Opcode 99 at 256: the model stops with `badOpcode 99`, and the state it keeps is C's
state when `s1_run` returns: IP = 257 (past the opcode), every other cell unchanged. -/
theorem badopWitness :
    ∃ s', step badopImg = .fault (.badOpcode 99) (some s') ∧ s'.rd 0 = 257 ∧
      ∀ y, y ≠ 0 → s'.rd y = badopImg.rd y := by
  refine ⟨badopImg.wr 0 (256 + 1), ?_, ?_, ?_⟩
  · apply badOpcode_spec badopImg 256 99
    · unfold badopImg; wrd
    · unfold badopImg; wrd
    · decide
    · omega
    · wside
  · wrd
  · intro y hy; simp (disch := first | decide | omega) [Mem.rd_wr_ne]

/-! ## The single-instruction and stack contracts not covered by the word witnesses

One small image per contract: code at 256, SP 16382 with `top` at 16382 and `sec` at 16383,
RP 24576, HP 32768. (tools: `Coverage.lean` lists what remains uncovered.) -/

theorem emptyMem64_rd (x : Int) : emptyMem64.rd x = 0 := by
  unfold emptyMem64 Mem.rd
  split <;> simp

def pbase (top sec : Int) : Mem c64 :=
  (((((emptyMem64.wr 0 256).wr 1 16382).wr 2 24576).wr 3 32768).wr 16382 top).wr 16383 sec
@[irreducible] def pimg (code : List Int) (top sec : Int) : Mem c64 := (pbase top sec).load 256 code

theorem pimg_rd (code : List Int) (top sec x : Int) (h : x < 256 ∨ 256 + code.length ≤ x) :
    (pimg code top sec).rd x = (pbase top sec).rd x := by
  unfold pimg; rw [Mem.rd_load_out _ _ _ _ h]

theorem pimg_code (code : List Int) (top sec : Int) (h : code.length ≤ 100) :
    CodeAt (pimg code top sec) 256 0 code := by
  unfold pimg; exact Mem.codeAt_load _ _ _ (by omega) (by simp only [c64]; omega)

/-- Discharges the hypotheses of a contract applied to a `pimg` image. -/
macro "pw" : tactic => `(tactic| first
  | (exact pimg_code _ _ _ (by decide))
  | (rw [pimg_rd _ _ _ _ (by first | (left; omega) | (right; simp [fetchRCode, swapCode, toRCode, fromRCode]))]; unfold pbase; simp (disch := decide) [Mem.rd_wr_ne, Mem.rd_wr_eq, emptyMem64_rd])
  | wside
  | (intro h; simp only [Cfg.minC, c64] at h; omega)
  | omega)

/-- `witness n := t`: a theorem named `n` whose statement is the type of the proof term `t`
(the contract's conclusion, instantiated at the image). -/
macro "witness " n:ident " := " t:term : command => `(theorem $n : type_of% $t := $t)

witness fetchWitness := fetch_spec (pimg [3] 100 0) 256 16382 100 (by pw) (by pw) (by pw) (by pw)
  (by pw) (by pw) (by pw) (by pw) (by pw)
witness storeWitness := store_spec (pimg [4] 100 5) 256 16382 100 5 (by pw) (by pw) (by pw)
  (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness haltWitness := halt_spec (pimg [7] 0 0) 256 (by pw) (by pw) (by pw) (by pw)
witness hostMulWitness := hostMul_spec (s := pimg [6, 2] 7 6) (p := 256) (sp := 16382) (a := 6)
  (b := 7) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness hostDivWitness := hostDiv_spec (s := pimg [6, 3] 2 7) (p := 256) (sp := 16382) (a := 7)
  (b := 2) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
  (by rw [show Int.tdiv 7 2 = 3 from rfl]; wside)
witness hostModWitness := hostMod_spec (s := pimg [6, 4] 2 7) (p := 256) (sp := 16382) (a := 7)
  (b := 2) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness hostEqWitness := hostEq_spec (s := pimg [6, 6] 2 7) (p := 256) (sp := 16382) (a := 7)
  (b := 2) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness hostNeWitness := hostNe_spec (s := pimg [6, 7] 2 7) (p := 256) (sp := 16382) (a := 7)
  (b := 2) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness hostGtWitness := hostGt_spec (s := pimg [6, 9] 2 7) (p := 256) (sp := 16382) (a := 7)
  (b := 2) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness hostLeWitness := hostLe_spec (s := pimg [6, 10] 2 7) (p := 256) (sp := 16382) (a := 7)
  (b := 2) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness hostGeWitness := hostGe_spec (s := pimg [6, 11] 2 7) (p := 256) (sp := 16382) (a := 7)
  (b := 2) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness hostAllocWitness := hostAlloc_spec (pimg [6, 12] 10 0) 256 16382 10 32768 (by pw)
  (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness hostPutcharWitness := hostPutchar_spec (pimg [6, 13] 65 0) 256 16382 65 (by pw) (by pw)
  (by pw) (by pw) (by pw) (by pw) (by pw)
witness hostDumpWitness := hostDump_spec (pimg [6, 15] 0 0) 256 16382 (by pw) (by pw) (by pw)
  (by pw) (by pw) (by pw)
witness hostDivZeroWitness := hostDiv_zero (pimg [6, 3] 0 7) 256 16382 7 (by pw) (by pw)
  (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness hostModZeroWitness := hostMod_zero (pimg [6, 4] 0 7) 256 16382 7 (by pw) (by pw)
  (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness hostBadWitness := hostBad_spec (pimg [6, 99] 0 0) 256 16382 99 (by pw) (by pw) (by pw)
  (by pw) (by pw) (by pw) (by pw)
witness fetchRWitness := fetchR_spec (pimg fetchRCode 0 0) 256 16382 24576 0 (by pw) (by pw)
  (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness swapExactWitness := swap_exact (pimg swapCode 2 7) 256 16382 7 2 (by pw) (by pw)
  (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness toRFromRWitness := toR_fromR (pimg (toRCode ++ fromRCode) 5 0) 256 16382 24576 5
  (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness fromRToRWitness := fromR_toR (pimg (fromRCode ++ toRCode) 0 0) 256 16382 24576 0
  (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)

witness hostDivMinWitness := hostDiv_minNeg1 (pimg [6, 3] (-1) c64.minC) 256 16382 (by pw)
  (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness hostModMinWitness := hostMod_minNeg1 (pimg [6, 4] (-1) c64.minC) 256 16382 (by pw)
  (by pw) (by pw) (by pw) (by pw) (by pw) (by pw) (by pw)
witness hostAllocOverflowWitness := hostAlloc_overflow (pimg [6, 12] c64.maxC 0) 256 16382
  c64.maxC 32768 (by pw) (by pw) (by pw) (by pw) (by pw)
  (by have hmax : c64.maxC = 9223372036854775807 := rfl
      unfold Cfg.fits; rw [hmax]; omega)
  (by pw) (by pw) (by pw)

/-! ## The earlier existential fault theorems (Loop.lean) on the same images -/

theorem sumOverflowOldWitness : ∃ m, FaultsAt m (sumImg 9223372036854775807) .overflow := by
  apply sum_overflow (sumImg 9223372036854775807) 256 16383 24576 9223372036854775807
  · rw [sumImg_rd _ 0 (by omega)]; wrd
  · rw [sumImg_rd _ 1 (by omega)]; wrd
  · rw [sumImg_rd _ 2 (by omega)]; wrd
  · exact sumImg_code _
  · rw [sumImg_rd _ 16383 (by omega)]; wrd
  · exact tri_maxC_not_fits
  all_goals wside

theorem sumNegOldWitness : ∃ m, FaultsAt m (sumImg c64.minC) .overflow := by
  apply sum_neg (sumImg c64.minC) 256 16383 24576 c64.minC
  · rw [sumImg_rd _ 0 (by omega)]; wrd
  · rw [sumImg_rd _ 1 (by omega)]; wrd
  · rw [sumImg_rd _ 2 (by omega)]; wrd
  · exact sumImg_code _
  · rw [sumImg_rd _ 16383 (by omega)]; wrd
  · exact c64.minC_neg
  all_goals wside

end S1
