/-
Flow.lean - variables, calls, loops and returns: the code that glon-to-masm puts around other code does what it should, whatever the
other code is, if that does what it should.  Then: leaving out what does nothing (`shorter` in reference.py, settle.glon) changes nothing.

`Goes P L pc s pc' s'` (Templates.lean) says that the program P goes from the place pc with stack and cells s to pc' with s'.
-/
import Templates
open S1 Aot
namespace Glon
set_option linter.unusedSimpArgs false
set_option linter.unusedVariables false
open I R

variable {P : Nat → Option I} {L : String → Nat}

/-! ## A shared routine is called -/

/-- support.glon's words are where the labels say. -/
def Placed (P : Nat → Option I) (L : String → Nat) : Prop := ∀ l c, prog l = some c → At P (L l) c

theorem runs_backs (hp : Placed P L) {n pc g : Nat} {c : List I} {s t : S} (h : At P pc c) (r : runs prog n c s = .backs g t) : Goes P L pc s g t := by
  induction n generalizing pc c s with
  | zero => simp [runs] at r
  | succ n ih =>
    simp only [runs] at r; split at r
    · split at r
      · exact .trans (.goes h (by assumption)) (ih (hp _ _ (by assumption)) r)
      · simp at r
    · exact .backs h r
theorem runs_goes (hp : Placed P L) {n pc : Nat} {l : String} {c : List I} {s t : S} (h : At P pc c) (r : runs prog n c s = .goes l t) : Goes P L pc s (L l) t := by
  induction n generalizing pc c s with
  | zero => simp [runs] at r
  | succ n ih =>
    simp only [runs] at r; split at r
    · split at r
      · exact .trans (.goes h (by assumption)) (ih (hp _ _ (by assumption)) r)
      · cases r; exact .goes h (by assumption)
    · exact .goes h r

/-- JSR to a word that `Gives` a value: the code goes on after it with the value in the place of the arguments, and no cell of a function's
own has changed.  If it gives an error, it is at g2m/raise with the error's number and first argument. -/
theorem routine_correct (hp : Placed P L) {n pc : Nat} {l : String} {c : List I} {args st : List Int} {m : M} {first : Int} {rule : Rule}
    (h : At P pc [jsr l]) (hc : At P (L l) c) (g : Gives (runs prog n c ⟨((pc + 1 : Nat) : Int) :: args, m⟩) ((pc + 1 : Nat) : Int) st m first rule) :
    match rule with
    | .value x => ∃ m', Goes P L pc ⟨args, m⟩ (pc + 1) ⟨x :: st, m'⟩ ∧ Same m m'
    | .error e => ∃ st' m', Goes P L pc ⟨args, m⟩ (L "raise") ⟨e :: st', m'⟩ ∧ m' .A = first := by
  cases rule with
  | value x => obtain ⟨m', h1, h2⟩ := g; exact ⟨m', (Goes.jsr h).trans (runs_backs hp hc h1), h2⟩
  | error e => obtain ⟨st', m', h1, h2⟩ := g; exact ⟨st', m', (Goes.jsr h).trans (runs_goes hp hc h1), h2⟩

/-! ## Variables -/

def load (i : Nat) : List I := [get (v i)]
def loadUnsure (i : Nat) (l : String) : List I := [get (v i), dup, lit (-2), op 7, zb l]
def assign (i : Nat) : List I := [dup, set (v i)]

theorem load_correct (i : Nat) (st : List Int) (m : M) : run (load i) ⟨st, m⟩ = .done ⟨m (v i) :: st, m⟩ := rfl
/-- -2 is the cell of a variable without a value. -/
theorem loadUnsure_correct (i : Nat) (l : String) (st : List Int) (m : M) :
    run (loadUnsure i l) ⟨st, m⟩ = if m (v i) = -2 then .goes l ⟨m (v i) :: st, m⟩ else .done ⟨m (v i) :: st, m⟩ := by
  by_cases h : m (v i) = -2 <;> simp [loadUnsure, run, arith, flag_eq, h]
theorem assign_correct (i : Nat) (x : Int) (st : List Int) (m : M) :
    run (assign i) ⟨x :: st, m⟩ = .done ⟨x :: st, m.put (v i) x⟩ ∧ m.put (v i) x (v i) = x ∧ ∀ r, r ≠ v i → m.put (v i) x r = m r :=
  ⟨rfl, by simp [M.put], fun r h => by simp [M.put, h]⟩

/-! ## A function: its beginning, its end, and `return` -/

def puts (m : M) (rs : List R) (vals : R → Int) : M := fun r => if r ∈ rs then vals r else m r
theorem run_sets (rs : List R) (vals : R → Int) (c : List I) (st : List Int) (m : M) :
    run (rs.map set ++ c) ⟨rs.map vals ++ st, m⟩ = run c ⟨st, puts m rs vals⟩ := by
  induction rs generalizing m with
  | nil => have : puts m [] vals = m := by funext q; simp [puts]
           simp [this]
  | cons r rs ih =>
    simp only [List.map_cons, List.cons_append, run, ih]; congr 2; funext q
    by_cases h : q = r <;> by_cases h' : q ∈ rs <;> simp [puts, M.put, h, h'] <;> simp_all
theorem run_gets (rs : List R) (c : List I) (st : List Int) (m : M) :
    run (rs.map get ++ c) ⟨st, m⟩ = run c ⟨(rs.map m).reverse ++ st, m⟩ := by
  induction rs generalizing st with
  | nil => simp
  | cons r rs ih => simp [run, ih]

def params (n : Nat) : List R := (List.range n).map v
def enter (n : Nat) : List I := set ret :: room :: (params n).reverse.map set
def leave : List I := [get ret, back]

theorem params_vals (args : List Int) (vals : R → Int) (h : ∀ i (_ : i < args.length), vals (v i) = args[i]) : (params args.length).map vals = args := by
  apply List.ext_getElem <;> simp [params]
  intro i _ hi; exact h i hi

/-- It keeps where to go back to, and its parameters are its arguments. -/
theorem enter_correct (args st : List Int) (g : Int) (m : M) : ∃ m', run (enter args.length) ⟨g :: args.reverse ++ st, m⟩ = .done ⟨st, m'⟩ ∧
    m' ret = g ∧ (∀ i (_ : i < args.length), m' (v i) = args[i]) ∧ ∀ r, r ≠ ret → r ∉ params args.length → m' r = m r := by
  let vals : R → Int := fun r => match r with | v i => args.getD i 0 | _ => 0
  have e := params_vals args vals (fun i hi => by simp [vals, hi])
  have r := run_sets (params args.length).reverse vals [] st (m.put ret g)
  rw [List.map_reverse, List.map_reverse, e] at r
  refine ⟨puts (m.put ret g) (params args.length).reverse vals, ?_, ?_, ?_, ?_⟩
  · simpa [enter, run] using r
  · simp [puts, params, M.put]
  · intro i hi; simp [puts, params, hi, vals]
  · intro r h h'; simp [puts, h', M.put, h]

/-- A function whose body leaves its value goes back with it, and takes its arguments and nothing else from the stack. -/
theorem function_correct {f : String} {body : List I} {args st : List Int} {g : Nat} {m : M} {x : Int} {m2 : M}
    (h : At P (L f) (enter args.length ++ body ++ leave))
    (hb : ∀ m1 : M, m1 ret = g → (∀ i (_ : i < args.length), m1 (v i) = args[i]) → (∀ r, r ≠ ret → r ∉ params args.length → m1 r = m r) →
      Goes P L (L f + (enter args.length).length) ⟨st, m1⟩ (L f + (enter args.length ++ body).length) ⟨x :: st, m2⟩ ∧ m2 ret = g) :
    Goes P L (L f) ⟨(g : Int) :: args.reverse ++ st, m⟩ g ⟨x :: st, m2⟩ := by
  obtain ⟨m1, r, h1, h2, h3⟩ := enter_correct args st g m
  obtain ⟨b, hg⟩ := hb m1 h1 h2 h3
  rw [At.append, At.append] at h
  exact ((Goes.done h.1.1 r).trans b).trans (.backs h.2 (by simp [leave, run, hg]))

def drops (k : Nat) : List I := if k ≤ 10 then List.replicate k drop else [lower k]
def under (k : Nat) : List I := if k = 0 then [] else [set A] ++ drops k ++ [get A]

theorem run_drops (k : Nat) (junk st : List Int) (h : junk.length = k) (c : List I) (m : M) : run (drops k ++ c) ⟨junk ++ st, m⟩ = run c ⟨st, m⟩ := by
  unfold drops; split
  · rename_i small; clear small; induction junk generalizing k with
    | nil => subst h; simp
    | cons j junk ih => subst h; simpa [List.replicate_succ, run] using ih _ rfl
  · subst h; simp [run]

/-- `return` from inside an expression: k values lie under the one returned. -/
theorem under_correct (k : Nat) (x : Int) (junk st : List Int) (h : junk.length = k) (m : M) :
    ∃ m', run (under k) ⟨x :: junk ++ st, m⟩ = .done ⟨x :: st, m'⟩ ∧ ∀ r, r ≠ A → m' r = m r := by
  unfold under; split
  · rename_i h0; subst h0; rw [List.length_eq_zero_iff] at h; subst h; exact ⟨m, rfl, fun _ _ => rfl⟩
  · refine ⟨m.put A x, ?_, fun r hr => by simp [M.put, hr]⟩
    simp only [List.append_assoc, List.cons_append, List.nil_append, run]
    rw [run_drops k junk st h]; simp [run, M.put]

/-- What `return` does before its value is worked out, and after: it goes on only if RV_SITE is still this function's (what it does if
not is g2m/astray, which is not proved). -/
def stray (site : Int) : List I := [get R.site, lit site, op 6, zb "astray"]
theorem stray_correct (n : Int) (st : List Int) (m : M) : run (stray n) ⟨st, m⟩ = if m R.site = n then .done ⟨st, m⟩ else .goes "astray" ⟨st, m⟩ := by
  by_cases h : m R.site = n <;> simp [stray, run, arith, flag_eq, h]

/-! ## A call -/

/-- `rs` is what the function still wants after the call, if the call may come back to it. -/
def restore (rs : List R) (k : Nat) : List I := if rs = [] then [] else [set A] ++ rs.reverse.map set ++ List.replicate k drop ++ [get A]
def callCode (rs : List R) (args : List I) (f : String) : List I := rs.map get ++ args ++ [jsr f] ++ restore rs 0

theorem restore_correct (rs : List R) (x : Int) (junk st : List Int) (vals : R → Int) (m : M) (hA : A ∉ rs) (hj : rs = [] → junk = []) :
    ∃ m', run (restore rs junk.length) ⟨x :: (rs.map vals).reverse ++ junk ++ st, m⟩ = .done ⟨x :: st, m'⟩ ∧ (∀ r ∈ rs, m' r = vals r) ∧
      ∀ r, r ∉ rs → r ≠ A → m' r = m r := by
  unfold restore; split
  · rename_i h; subst h; exact ⟨m, by simp [run, hj], by simp, fun _ _ _ => rfl⟩
  · have r := run_sets rs.reverse vals (List.replicate junk.length drop ++ [get A]) (junk ++ st) (m.put A x)
    refine ⟨puts (m.put A x) rs.reverse vals, ?_, fun r h => by simp [puts, h], fun r h h' => by simp [puts, h, M.put, h']⟩
    simp only [List.append_assoc, List.cons_append, List.nil_append, run]
    rw [← List.map_reverse, r]
    have d : ∀ (j : List Int) (m : M), run (List.replicate j.length drop ++ [get A]) ⟨j ++ st, m⟩ = .done ⟨m A :: st, m⟩ := by
      intro j; induction j with
      | nil => intro m; simp [run]
      | cons a j ih => intro m; simpa [List.replicate_succ, run] using ih m
    rw [d]; simp [puts, hA, M.put]

/-- A call: the arguments' code leaves them on the stack and does not change what is wanted; the function goes back with its value x in their
place, and may have changed every cell, as a function that comes back to this one does.  After it, the value is on the stack, and each
wanted cell is as it was. -/
theorem call_correct {pc : Nat} {rs : List R} {argsCode : List I} {f : String} {args st : List Int} {m m1 m2 : M} {x : Int}
    (h : At P pc (callCode rs argsCode f)) (hA : A ∉ rs)
    (ha : Goes P L (pc + rs.length) ⟨(rs.map m).reverse ++ st, m⟩ (pc + rs.length + argsCode.length) ⟨args.reverse ++ ((rs.map m).reverse ++ st), m1⟩)
    (hw : ∀ r ∈ rs, m1 r = m r)
    (hf : ∀ g : Nat, Goes P L (L f) ⟨(g : Int) :: args.reverse ++ ((rs.map m).reverse ++ st), m1⟩ g ⟨x :: ((rs.map m).reverse ++ st), m2⟩) :
    ∃ m3, Goes P L pc ⟨st, m⟩ (pc + (callCode rs argsCode f).length) ⟨x :: st, m3⟩ ∧ (∀ r ∈ rs, m3 r = m1 r) ∧ ∀ r, r ∉ rs → r ≠ A → m3 r = m2 r := by
  unfold callCode at h ⊢; rw [At.append, At.append, At.append] at h
  obtain ⟨⟨⟨h1, h2⟩, h3⟩, h4⟩ := h
  have s1 := Goes.done (L := L) (s := ⟨st, m⟩) h1 (by have := run_gets rs [] st m; simpa [run] using this)
  have s3 := (Goes.jsr (L := L) (s := ⟨args.reverse ++ ((rs.map m).reverse ++ st), m1⟩) h3).trans (hf _)
  obtain ⟨m3, r, k1, k2⟩ := restore_correct rs x [] st m m2 hA (fun _ => rfl)
  simp only [List.append_nil, List.length_nil] at r
  have s4 := Goes.done (L := L) h4 r
  refine ⟨m3, ?_, fun r hr => by rw [k1 r hr, hw r hr], k2⟩
  simp only [List.length_append, List.length_map, List.length_cons, List.length_nil, Nat.zero_add, ← Nat.add_assoc] at s1 s3 s4 ⊢
  exact ((s1.trans ha).trans s3).trans s4

/-- The same where an argument gives a variable a value: what is wanted is kept after the arguments, and they are said again above it. -/
def again (rs : List R) (n : Nat) : List I := if rs = [] then [] else List.replicate n (pick (rs.length + n - 1))
def callLate (rs : List R) (args : List I) (n : Nat) (f : String) : List I := args ++ rs.map get ++ again rs n ++ [jsr f] ++ restore rs n

theorem run_picks (kept args st : List Int) (c : List I) (m : M) (n : Nat) (done : List Int) (hn : n + done.length = args.length)
    (hd : done = (args.take done.length).reverse) :
    run (List.replicate n (pick (kept.length + args.length - 1)) ++ c) ⟨done ++ kept ++ args.reverse ++ st, m⟩ = run c ⟨args.reverse ++ kept ++ args.reverse ++ st, m⟩ := by
  induction n generalizing done with
  | zero =>
    have : done.length = args.length := by omega
    rw [this, List.take_length] at hd; simp [hd]
  | succ n ih =>
    have l : done.length < args.length := by omega
    have g : (done ++ kept ++ args.reverse ++ st)[kept.length + args.length - 1]? = some args[done.length] := by
      rw [List.append_assoc, List.append_assoc, List.getElem?_append_right (by omega), List.getElem?_append_right (by omega),
        List.getElem?_append_left (by simp; omega), List.getElem?_reverse (by omega)]
      rw [show args.length - 1 - (kept.length + args.length - 1 - done.length - kept.length) = done.length by omega]
      exact List.getElem?_eq_getElem l
    simp only [List.replicate_succ, List.cons_append, run, g]
    have := ih (args[done.length] :: done) (by simp; omega) (by
      rw [List.length_cons, List.take_succ_eq_append_getElem l, List.reverse_append, ← hd]; rfl)
    simpa using this

theorem callLate_correct {pc : Nat} {rs : List R} {argsCode : List I} {f : String} {args st : List Int} {m m1 m2 : M} {x : Int}
    (h : At P pc (callLate rs argsCode args.length f)) (hA : A ∉ rs) (h0 : rs ≠ [])
    (ha : Goes P L pc ⟨st, m⟩ (pc + argsCode.length) ⟨args.reverse ++ st, m1⟩)
    (hf : ∀ g : Nat, Goes P L (L f) ⟨(g : Int) :: args.reverse ++ ((rs.map m1).reverse ++ args.reverse ++ st), m1⟩ g ⟨x :: ((rs.map m1).reverse ++ args.reverse ++ st), m2⟩) :
    ∃ m3, Goes P L pc ⟨st, m⟩ (pc + (callLate rs argsCode args.length f).length) ⟨x :: st, m3⟩ ∧ (∀ r ∈ rs, m3 r = m1 r) ∧ ∀ r, r ∉ rs → r ≠ A → m3 r = m2 r := by
  unfold callLate at h ⊢; rw [List.append_assoc argsCode, At.append, At.append, At.append] at h
  obtain ⟨⟨⟨h1, h2⟩, h3⟩, h4⟩ := h
  have p := run_picks (rs.map m1).reverse args st [] m1 args.length [] (by simp) (by simp)
  have s2 := Goes.done (L := L) (s := ⟨args.reverse ++ st, m1⟩) (t := ⟨args.reverse ++ ((rs.map m1).reverse ++ args.reverse ++ st), m1⟩) h2 (by
    rw [run_gets]; unfold again; rw [if_neg h0]; simpa [run] using p)
  have s3 := (Goes.jsr (L := L) (s := ⟨args.reverse ++ ((rs.map m1).reverse ++ args.reverse ++ st), m1⟩) h3).trans (hf _)
  obtain ⟨m3, r, k1, k2⟩ := restore_correct rs x args.reverse st m1 m2 hA (fun h => absurd h h0)
  rw [List.length_reverse] at r
  have s4 := Goes.done (L := L) h4 r
  refine ⟨m3, ?_, k1, k2⟩
  simp only [List.length_append, List.length_map, List.length_cons, List.length_nil, Nat.zero_add, ← Nat.add_assoc] at s2 s3 s4 ⊢
  exact ((ha.trans s2).trans s3).trans s4

/-! ## Branches and loops -/

/-- either: the value on the stack is 0, or not. -/
theorem either_correct {pc : Nat} {yes no : List I} {other fin : String} {st : List Int} {m : M} {t : Int} {s : S}
    (h : At P pc ([zb other] ++ yes ++ [go fin] ++ no)) (ho : L other = pc + (1 + yes.length + 1)) (he : L fin = pc + (1 + yes.length + 1 + no.length))
    (hy : t ≠ 0 → Goes P L (pc + 1) ⟨st, m⟩ (pc + (1 + yes.length)) s) (hn : t = 0 → Goes P L (L other) ⟨st, m⟩ (L other + no.length) s) :
    Goes P L pc ⟨t :: st, m⟩ (L fin) s := by
  rw [At.append, At.append, At.append] at h; obtain ⟨⟨⟨h1, h2⟩, h3⟩, h4⟩ := h
  by_cases z : t = 0
  · have := hn z; rw [show L other + no.length = L fin by omega] at this
    exact (Goes.goes h1 (by simp [run, z])).trans this
  · refine (Goes.done h1 (t := ⟨st, m⟩) (by simp [run, z])).trans ((hy z).trans ?_)
    simp only [List.length_append, List.length_cons, List.length_nil, Nat.zero_add] at h3
    exact Goes.goes h3 rfl

/-- The part of a loop from `top` on: the test, the body, whose value is dropped, and back. -/
def rounds (test body : List I) (top : String) : List I := test ++ body ++ [drop, go top]

/-- j rounds: `Inv j` holds when j are left.  The test goes on while some are, and changes only what `Inv` does not see. -/
theorem rounds_correct {top out : String} {test body : List I} {st : List Int} (Inv In : Nat → M → Prop)
    (h : At P (L top) (rounds test body top))
    (ht : ∀ j m, Inv (j + 1) m → ∃ m', Goes P L (L top) ⟨st, m⟩ (L top + test.length) ⟨st, m'⟩ ∧ In j m')
    (h0 : ∀ m, Inv 0 m → ∃ m', Goes P L (L top) ⟨st, m⟩ (L out) ⟨st, m'⟩ ∧ Inv 0 m')
    (hb : ∀ j m, In j m → ∃ m' x, Goes P L (L top + test.length) ⟨st, m⟩ (L top + test.length + body.length) ⟨x :: st, m'⟩ ∧ Inv j m')
    (k : Nat) (m : M) (hk : Inv k m) : ∃ m', Goes P L (L top) ⟨st, m⟩ (L out) ⟨st, m'⟩ ∧ Inv 0 m' := by
  induction k generalizing m with
  | zero => obtain ⟨m', g, i⟩ := h0 m hk; exact ⟨m', g, i⟩
  | succ k ih =>
    obtain ⟨m1, g1, i1⟩ := ht k m hk
    obtain ⟨m2, x, g2, i2⟩ := hb k m1 i1
    obtain ⟨m3, g3, i3⟩ := ih m2 i2
    unfold rounds at h; rw [At.append] at h
    have e := Goes.goes (L := L) (s := ⟨x :: st, m2⟩) (t := ⟨st, m2⟩) (l := top) h.2 (by simp [run])
    rw [List.length_append, ← Nat.add_assoc] at e
    exact ⟨m3, ((g1.trans g2).trans e).trans g3, i3⟩

/-- loop/repeat: n is the cell of its counter. -/
def repeatTest (n : Nat) (out : String) : List I := [get (v n), lit 0, op 9, zb out, get (v n), lit 16, op 1, set (v n)]
theorem repeat_correct {top out : String} {body : List I} {st : List Int} {n : Nat} (Inv : Nat → M → Prop)
    (h : At P (L top) (rounds (repeatTest n out) body top)) (hi : ∀ j m x, Inv j m → Inv j (m.put (v n) x))
    (hb : ∀ j m, Inv (j + 1) m → ∃ m' x, Goes P L (L top + 8) ⟨st, m⟩ (L top + 8 + body.length) ⟨x :: st, m'⟩ ∧ m' (v n) = m (v n) ∧ Inv j m')
    (count : Int) (hc : Ok count) (m : M) (hm : m (v n) = 16 * count) (hk : Inv count.toNat m) :
    ∃ m', Goes P L (L top) ⟨st, m⟩ (L out) ⟨st, m'⟩ ∧ Inv 0 m' := by
  have t : At P (L top) (repeatTest n out) := by unfold rounds at h; rw [At.append, At.append] at h; exact h.1.1
  obtain ⟨m', g, _, i⟩ := rounds_correct (st := st) (L := L) (out := out)
    (fun j m => ∃ c : Int, Ok c ∧ c.toNat = j ∧ m (v n) = 16 * c ∧ Inv j m)
    (fun j m => ∃ c : Int, Ok c ∧ 0 ≤ c ∧ c.toNat = j ∧ m (v n) = 16 * c ∧ Inv (j + 1) m) h
    (fun j m ⟨c, o, e, z, i⟩ => ⟨m.put (v n) (16 * (c - 1)), Goes.done t (by
        have w : wrap c64 (16 * c - 16) = 16 * (c - 1) := by rw [wrap_eq (by omega)]; omega
        have p : 0 < 16 * c := by omega
        simp [repeatTest, run, arith, flag_eq, z, w, p]), c - 1, by omega, by omega, by omega, by simp [M.put], hi _ _ _ i⟩)
    (fun m ⟨c, o, e, z, i⟩ => ⟨m, Goes.goes t (by
        have p : ¬ 0 < 16 * c := by omega
        simp [repeatTest, run, arith, flag_eq, z, p]), c, o, e, z, i⟩)
    (fun j m ⟨c, o, p, e, z, i⟩ => by obtain ⟨m', x, g, z', i'⟩ := hb j m i; exact ⟨m', x, g, c, o, e, by rw [z', z], i'⟩)
    count.toNat m ⟨count, hc, rfl, hm, hk⟩
  exact ⟨m', g, i.2.2.2⟩

/-- loop/range: n and e are the cells of the next number and of the end, w the variable it gives them to. -/
def rangeTest (n e w : Nat) (out : String) : List I := [get (v n), get (v e), op 8, zb out, get (v n), set (v w), get (v n), lit 16, op 0, set (v n)]
theorem range_correct {top out : String} {body : List I} {st : List Int} {n e w : Nat} (hne : n ≠ e) (hnw : n ≠ w) (hew : e ≠ w) (Inv : Int → M → Prop)
    (h : At P (L top) (rounds (rangeTest n e w out) body top))
    (last : Int) (hl : Ok last) (hi : ∀ j m x y, Inv j m → Inv j ((m.put (v w) x).put (v n) y))
    (hb : ∀ j m, Ok j → j < last → m (v w) = 16 * j → Inv j m →
      ∃ m' x, Goes P L (L top + 10) ⟨st, m⟩ (L top + 10 + body.length) ⟨x :: st, m'⟩ ∧ m' (v n) = m (v n) ∧ m' (v e) = m (v e) ∧ Inv (j + 1) m')
    (first : Int) (hf : Ok first) (m : M) (hm : m (v n) = 16 * first) (he : m (v e) = 16 * last) (hk : Inv first m) :
    ∃ m', Goes P L (L top) ⟨st, m⟩ (L out) ⟨st, m'⟩ ∧ Inv (max first last) m' := by
  have t : At P (L top) (rangeTest n e w out) := by unfold rounds at h; rw [At.append, At.append] at h; exact h.1.1
  obtain ⟨m', g, c, o, e1, b, b', _, _, i⟩ := rounds_correct (st := st) (L := L) (out := out)
    (fun j m => ∃ c : Int, Ok c ∧ (last - c).toNat = j ∧ c ≤ max first last ∧ first ≤ c ∧ m (v n) = 16 * c ∧ m (v e) = 16 * last ∧ Inv c m)
    (fun j m => ∃ c : Int, Ok c ∧ (last - c).toNat = j + 1 ∧ first ≤ c ∧ m (v w) = 16 * c ∧ m (v n) = 16 * (c + 1) ∧ m (v e) = 16 * last ∧ Inv c m) h
    (fun j m ⟨c, o, e1, b, b', z, z', i⟩ => ⟨(m.put (v w) (16 * c)).put (v n) (16 * (c + 1)), Goes.done t (by
        have q : wrap c64 (16 * c + 16) = 16 * (c + 1) := by rw [wrap_eq (by omega)]; omega
        have p : c < last := by omega
        simp [rangeTest, run, arith, flag_eq, z, z', q, p, M.put, hnw]), c, o, e1, b', by simp [M.put, Ne.symm hnw], by simp [M.put],
          by simp [M.put, Ne.symm hne, hew, z'], hi _ _ _ _ i⟩)
    (fun m ⟨c, o, e1, b, b', z, z', i⟩ => ⟨m, Goes.goes t (by
        have p : ¬ c < last := by omega
        simp [rangeTest, run, arith, flag_eq, z, z', p]), c, o, e1, b, b', z, z', i⟩)
    (fun j m ⟨c, o, e1, b, x1, x2, x3, i⟩ => by
      obtain ⟨m', x, g, y1, y2, i'⟩ := hb c m o (by omega) x1 i
      exact ⟨m', x, g, c + 1, by omega, by omega, by omega, by omega, by rw [y1, x2], by rw [y2, x3], i'⟩)
    (last - first).toNat m ⟨first, hf, rfl, by omega, by omega, hm, he, hk⟩
  have : c = max first last := by omega
  exact ⟨m', g, this ▸ i⟩

/-- loop/while, for as many rounds as it takes: the condition's code leaves 0 or not on the stack. -/
theorem while_correct {top out : String} {cond body : List I} {st : List Int} (Inv In : Nat → M → Prop)
    (h : At P (L top) (rounds (cond ++ [zb out]) body top))
    (hc : ∀ j m, Inv j m → ∃ m' t, Goes P L (L top) ⟨st, m⟩ (L top + cond.length) ⟨t :: st, m'⟩ ∧ (t = 0 ↔ j = 0) ∧ (j = 0 → Inv 0 m') ∧ (∀ i, j = i + 1 → In i m'))
    (hb : ∀ j m, In j m → ∃ m' x, Goes P L (L top + (cond.length + 1)) ⟨st, m⟩ (L top + (cond.length + 1) + body.length) ⟨x :: st, m'⟩ ∧ Inv j m')
    (k : Nat) (m : M) (hk : Inv k m) : ∃ m', Goes P L (L top) ⟨st, m⟩ (L out) ⟨st, m'⟩ ∧ Inv 0 m' := by
  have t : At P (L top + cond.length) [zb out] := by unfold rounds at h; rw [At.append, At.append, At.append] at h; exact h.1.1.2
  refine rounds_correct Inv In h (fun j m i => ?_) (fun m i => ?_) (by simpa using hb) k m hk
  · obtain ⟨m', x, g, z, _, i'⟩ := hc _ _ i
    refine ⟨m', ?_, i' j rfl⟩
    have nz : x ≠ 0 := fun h => absurd (z.mp h) (by omega)
    have := Goes.done (L := L) (s := ⟨x :: st, m'⟩) (t := ⟨st, m'⟩) t (by simp [run, nz])
    simpa [Nat.add_assoc] using g.trans this
  · obtain ⟨m', x, g, z, i', _⟩ := hc _ _ i
    exact ⟨m', g.trans (Goes.goes t (by simp [run, z.mpr rfl])), i' rfl⟩

/-! ## What is left out does nothing

Each rule of `shorter`: whatever comes after (c) and whatever is there, the machine does the same with the one as with the other. -/

theorem drop_int (n : Int) (c : List I) (s : S) : run (int n :: drop :: c) s = run c s := rfl
theorem drop_lit (n : Int) (c : List I) (s : S) : run (lit n :: drop :: c) s = run c s := rfl
theorem drop_none (c : List I) (s : S) : run (I.none :: drop :: c) s = run c s := rfl
theorem drop_dup (c : List I) (x : Int) (st : List Int) (m : M) : run (dup :: drop :: c) ⟨x :: st, m⟩ = run c ⟨x :: st, m⟩ := rfl
theorem drop_get (r : R) (c : List I) (s : S) : run (get r :: drop :: c) s = run c s := rfl
theorem drop_kept (r : R) (c : List I) (s : S) : run (dup :: set r :: drop :: c) s = run (set r :: c) s := by obtain ⟨_ | _, _⟩ := s <;> rfl
theorem drop_kept_site (n : Int) (r : R) (c : List I) (s : S) :
    run (dup :: lit n :: set site :: set r :: drop :: c) s = run (lit n :: set site :: set r :: c) s := by obtain ⟨_ | _, _⟩ := s <;> rfl
theorem set_get (r : R) (c : List I) (s : S) : run (set r :: get r :: c) s = run (dup :: set r :: c) s := by
  obtain ⟨_ | _, _⟩ := s <;> simp [run, M.put]
theorem get_get (r : R) (c : List I) (s : S) : run (get r :: get r :: c) s = run (get r :: dup :: c) s := rfl
theorem get_set (r : R) (c : List I) (s : S) : run (get r :: set r :: c) s = run c s := by
  have : s.m.put r (s.m r) = s.m := by funext q; simp only [M.put]; split <;> simp_all
  simp [run, this]
/-- Before ZBRANCH, 16 times a truth, or any number that a value can be, is 0 when it is. -/
theorem times_zb (l : String) (c : List I) (x : Int) (h : Ok x) (st : List Int) (m : M) : run (lit 16 :: op 2 :: zb l :: c) ⟨x :: st, m⟩ = run (zb l :: c) ⟨x :: st, m⟩ := by
  have w : wrap c64 (x * 16) = x * 16 := wrap_eq (by omega)
  have e : x * 16 = 0 ↔ x = 0 := by omega
  simp [run, arith, w, e]
theorem after_go (l : String) (c : List I) (s : S) : run (go l :: c) s = run [go l] s := rfl
theorem after_back (c : List I) (s : S) : run (back :: c) s = run [back] s := by obtain ⟨_ | _, _⟩ := s <;> rfl
/-- BRANCH to what comes next. -/
theorem go_next {pc : Nat} {l : String} (h : L l = pc + 1) (hp : At P pc [go l]) (s : S) : Goes P L pc s (pc + 1) s := h ▸ Goes.goes hp rfl

end Glon
