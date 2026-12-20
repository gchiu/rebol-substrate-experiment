/-
Composition: words proved from the CONTRACTS of the words they use, without
re-expanding those words' code.

  SQ    ( x -- x*x )         DUP  HOST MUL  EXIT              (a callable word)
  SUMSQ ( a b -- a*a+b*b )   CALL SQ  SWAP  CALL SQ  HOST ADD

The SUMSQ proof uses: call_spec (twice), sq_spec (twice), swap_spec, and one
symbolic step for HOST ADD. It never unfolds the code of CALL, SQ, SWAP or
EXIT; it only transports facts across their footprints (`Frame`).
-/
import S1.Derived

namespace S1
variable {c : Cfg}

/-- SQ, assembled at q: DUP HOST MUL EXIT -/
def sqCode : List Int := [1, 6, 2] ++ exitCode

/-- SUMSQ, assembled at p, calling SQ at q -/
def sumsqCode (p q : Int) : List Int :=
  callCode p q ++ swapCode ++ callCode (p + 33) q ++ [6, 0]

theorem CodeAt.rebase {s : Mem c} {p i : Int} {xs : List Int} (h : CodeAt s p i xs) :
    CodeAt s (p + i) 0 xs :=
  (CodeAt.shift (i := i) (j := 0)).mp (by simpa using h)

theorem CodeAt.keep {s s' : Mem c} {fp : Int → Prop} {p : Int} {xs : List Int}
    (hf : Frame s s' fp) (hc : CodeAt s p 0 xs)
    (hd : ∀ k : Int, 0 ≤ k → k < (xs.length : Int) → ¬ fp (p + k)) : CodeAt s' p 0 xs :=
  CodeAt.frame hf hc (fun k h1 h2 => hd k h1 (by omega))

/-! ## SQ ( x -- x*x ), returning to the address on the return stack -/

theorem sq_spec (s : Mem c) (q sp rp x ret : Int)
    (hip : s.rd 0 = q) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp) (hcode : CodeAt s q 0 sqCode)
    (hx : s.rd sp = x) (hret : s.rd rp = ret) (hfit : c.fits (x * x))
    (hq : 10 ≤ q) (hqs : q + 20 ≤ sp - 3) (hsr : sp + 1 ≤ rp) (hrN : rp + 1 ≤ c.N) :
    After (2 + 11) s fun s' =>
      s'.rd 0 = ret ∧ s'.rd 1 = sp ∧ s'.rd 2 = rp + 1 ∧ s'.rd sp = x * x ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = 2 ∨ y = sp - 3 ∨ y = sp - 2 ∨ y = sp - 1 ∨
                           y = sp) := by
  have hc := hcode
  simp only [sqCode, CodeAt.append, List.length_cons, List.length_nil, Nat.reduceAdd,
    Int.cast_ofNat_Int, Int.zero_add] at hc
  obtain ⟨hmul, hexit⟩ := hc
  -- DUP, HOST MUL: two symbolic steps
  have h2 : After 2 s fun s1 =>
      s1.rd 0 = q + 3 ∧ s1.rd 1 = sp ∧ s1.rd 2 = rp ∧ s1.rd sp = x * x ∧
      Frame s s1 (fun y => y = 0 ∨ y = 1 ∨ y = sp - 1 ∨ y = sp) := by
    have hN := c.hN
    have hm := hmul
    simp only [CodeAt] at hm
    s1_norm
    s1_run
    all_goals s1_post
  refine After.seq h2 ?_
  intro s1 ⟨h1ip, h1sp, h1rp, h1x, h1f⟩
  -- EXIT, by its contract
  have hex1 : CodeAt s1 (q + 3) 0 exitCode :=
    CodeAt.keep h1f hexit.rebase (by intro k _ _; simp only [not_or, exitCode, List.length_cons,
      List.length_nil, Nat.reduceAdd, Int.cast_ofNat_Int] at *; omega)
  have h1ret : s1.rd rp = ret := by rw [h1f rp (by omega)]; exact hret
  refine After.mono (exit_spec s1 (q + 3) sp rp ret h1ip h1sp h1rp hex1 h1ret
    (by omega) (by omega) (by omega) hrN) ?_
  intro s2 ⟨h2ip, h2sp, h2rp, h2f⟩
  refine ⟨h2ip, h2sp, h2rp, ?_, ?_⟩
  · rw [h2f sp (by omega)]; exact h1x
  · exact (h1f.trans h2f).mono (by intro y hy; omega)

/-! ## HOST ADD ( x y -- x+y ), y on top: the primitive, as a contract -/

theorem add_spec (s : Mem c) (p sp x y : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 0])
    (hy : s.rd sp = y) (hx : s.rd (sp + 1) = x) (hfit : c.fits (x + y))
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 2 ≤ c.N) :
    After 1 s fun s' =>
      s'.rd 0 = p + 2 ∧ s'.rd 1 = sp + 1 ∧ s'.rd (sp + 1) = x + y ∧
      Frame s s' (fun z => z = 0 ∨ z = 1 ∨ z = sp + 1) := by
  have hN := c.hN
  simp only [CodeAt] at hcode
  s1_norm
  s1_run
  all_goals s1_post

/-! ## SUMSQ ( a b -- a*a + b*b ), b on top -/

/-- Everything SUMSQ, SQ, SWAP and CALL may write: registers and scratch, the
four data-stack cells below the arguments and the two argument cells, and one
return-stack cell. -/
def sumsqFp (sp rp : Int) (y : Int) : Prop :=
  y ≤ 9 ∨ (sp - 3 ≤ y ∧ y ≤ sp + 1) ∨ y = rp - 1

theorem sumsq_spec (s : Mem c) (p q sp rp a b : Int)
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
  -- the four pieces of SUMSQ's code, at p, p+21, p+33, p+54
  have hc := hcode
  simp only [sumsqCode, CodeAt.append, List.length_append, callCode_length, swapCode_length,
    Nat.reduceAdd, Int.cast_ofNat_Int, Int.zero_add] at hc
  obtain ⟨⟨⟨hcall1', hswap⟩, hcall2⟩, hadd⟩ := hc
  have hswap' : CodeAt s (p + 21) 0 swapCode := hswap.rebase
  have hcall2' : CodeAt s (p + 33) 0 (callCode (p + 33) q) := hcall2.rebase
  have hadd' : CodeAt s (p + 54) 0 [6, 0] := hadd.rebase
  -- region facts used to keep code intact across every footprint below
  have keep : ∀ {s' : Mem c} {r : Int} {xs : List Int}, Frame s s' (sumsqFp sp rp) →
      CodeAt s r 0 xs → 10 ≤ r → r + xs.length ≤ sp - 3 → CodeAt s' r 0 xs := by
    intro s' r xs hf hc h1 h2
    exact CodeAt.keep hf hc (by intro k hk1 hk2; simp only [sumsqFp]; omega)
  have hsqlen : (sqCode.length : Int) = 20 := rfl
  have hswlen : (swapCode.length : Int) = 12 := rfl
  have hcllen : ∀ r, ((callCode r q).length : Int) = 21 := fun _ => rfl
  -- 1. CALL SQ
  refine After.seq (call_spec s p sp rp q hip hsp hrp hcall1' hp (by omega) (by omega) hrN) ?_
  intro s1 ⟨h1ip, h1sp, h1rp, h1ret, h1f⟩
  have g1 : Frame s s1 (sumsqFp sp rp) := h1f.mono (by intro y hy; simp only [sumsqFp]; omega)
  -- 2. SQ on b
  have h1b : s1.rd sp = b := by rw [h1f sp (by omega)]; exact htop
  refine After.seq (sq_spec s1 q sp (rp - 1) b (p + 21) h1ip h1sp h1rp
    (keep g1 hsq (by omega) (by omega)) h1b h1ret hfb (by omega) hqs (by omega) (by omega)) ?_
  intro s2 ⟨h2ip, h2sp, h2rp, h2bb, h2f⟩
  have g2 : Frame s s2 (sumsqFp sp rp) :=
    (g1.trans h2f).mono (by intro y hy; simp only [sumsqFp] at *; omega)
  have h2a : s2.rd (sp + 1) = a := by rw [h2f _ (by omega), h1f _ (by omega)]; exact hsec
  -- 3. SWAP
  have h2rp' : s2.rd 2 = rp := by rw [h2rp]; omega
  refine After.seq (swap_spec s2 (p + 21) sp a (b * b) h2ip h2sp
    (keep g2 hswap' (by omega) (by omega)) h2bb h2a (by omega) (by omega) (by omega)) ?_
  intro s3 ⟨h3ip, h3sp, h3a, h3bb, h3f⟩
  have g3 : Frame s s3 (sumsqFp sp rp) :=
    (g2.trans h3f).mono (by intro y hy; simp only [sumsqFp] at *; omega)
  have h3rp : s3.rd 2 = rp := by rw [h3f 2 (by omega)]; exact h2rp'
  -- 4. CALL SQ again
  have h3ip' : s3.rd 0 = p + 33 := by rw [h3ip]; omega
  refine After.seq (call_spec s3 (p + 33) sp rp q h3ip' h3sp h3rp
    (keep g3 hcall2' (by omega) (by rw [hcllen]; omega)) (by omega) (by omega) (by omega) hrN) ?_
  intro s4 ⟨h4ip, h4sp, h4rp, h4ret, h4f⟩
  have g4 : Frame s s4 (sumsqFp sp rp) :=
    (g3.trans h4f).mono (by intro y hy; simp only [sumsqFp] at *; omega)
  have h4a : s4.rd sp = a := by rw [h4f sp (by omega)]; exact h3a
  have h4bb : s4.rd (sp + 1) = b * b := by rw [h4f _ (by omega)]; exact h3bb
  -- 5. SQ on a
  refine After.seq (sq_spec s4 q sp (rp - 1) a (p + 33 + 21) h4ip h4sp h4rp
    (keep g4 hsq (by omega) (by omega)) h4a h4ret hfa (by omega) hqs (by omega) (by omega)) ?_
  intro s5 ⟨h5ip, h5sp, h5rp, h5aa, h5f⟩
  have g5 : Frame s s5 (sumsqFp sp rp) :=
    (g4.trans h5f).mono (by intro y hy; simp only [sumsqFp] at *; omega)
  have h5bb : s5.rd (sp + 1) = b * b := by rw [h5f _ (by omega)]; exact h4bb
  -- 6. HOST ADD, by its contract
  have h5ip' : s5.rd 0 = p + 54 := by rw [h5ip]; omega
  have h5rp' : s5.rd 2 = rp := by rw [h5rp]; omega
  refine After.mono (add_spec s5 (p + 54) sp (b * b) (a * a) h5ip' h5sp
    (keep g5 hadd' (by omega) (by simp; omega)) h5aa h5bb hfab (by omega) (by omega) (by omega)) ?_
  intro s6 ⟨h6ip, h6sp, h6v, h6f⟩
  refine ⟨by rw [h6ip]; omega, h6sp, ?_, ?_, ?_⟩
  · rw [h6f 2 (by omega)]; exact h5rp'
  · rw [h6v]; omega
  · exact (g5.trans h6f).mono (by intro y hy; simp only [sumsqFp] at *; omega)

end S1
