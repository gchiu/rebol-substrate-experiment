/-
A string that is written out in a function is a new one each time in the evaluator.  Compiled code has one for all.  This is a model of why that is the
same where the string is only read, and an example of why it is not where it is changed.

The language: whole numbers, a function's number and its string, variables of the program, the string's length and its bytes, choices, and calls that give a
string: the caller's own, or one that is written out.  `Only read` is not a condition: this language cannot say anything else about a string.  That the
compiler lets nothing else through is tested (fuzz.py, cases/written.glon), not proved.
-/
namespace Glon.Constant

inductive E
  | int (n : Int)
  | num                                   -- the number that the function was given
  | get (v : Nat)
  | set (v : Nat) (e : E)
  | len                                   -- of the string that it was given
  | byte (i : E)
  | op (f : Int → Int → Int) (a b : E)
  | seq (a b : E)
  | ite (c a b : E)
  | pass (g : Nat) (a : E)                -- calls g with the same string
  | give (g : Nat) (k : Nat) (a : E)      -- calls g with the string number k of the source

structure S where
  heap : Nat → List Int
  next : Nat
  var : Nat → Int

variable (T : Nat → List Int) (N : Nat) (F : Nat → E)

/-- `one`: every string that is written out is there once, at place k.  Otherwise it is made each time, at a new place -/
def given (one : Bool) (k : Nat) (s : S) : Nat × S :=
  if one then (k, s) else (s.next, { s with heap := fun a => if a = s.next then T k else s.heap a, next := s.next + 1 })

/-- `n` limits how deep it goes; none: it was not enough, or a byte that is not there -/
def eval (one : Bool) : Nat → E → Nat → Int → S → Option (Int × S)
  | 0, _, _, _, _ => none
  | n + 1, e, p, x, s => match e with
    | .int i => some (i, s)
    | .num => some (x, s)
    | .get v => some (s.var v, s)
    | .set v e => (eval one n e p x s).map fun (c, s) => (c, { s with var := fun w => if w = v then c else s.var w })
    | .len => some ((s.heap p).length, s)
    | .byte i => (eval one n i p x s).bind fun (c, s) => ((s.heap p)[c.toNat]?).map (·, s)
    | .op f a b => (eval one n a p x s).bind fun (c, s) => (eval one n b p x s).map fun (d, s) => (f c d, s)
    | .seq a b => (eval one n a p x s).bind fun (_, s) => eval one n b p x s
    | .ite c a b => (eval one n c p x s).bind fun (d, s) => if d = 0 then eval one n b p x s else eval one n a p x s
    | .pass g a => (eval one n a p x s).bind fun (c, s) => eval one n (F g) p c s
    | .give g k a => (eval one n a p x s).bind fun (c, s) => let (q, s) := given T one k s; eval one n (F g) q c s

/-- the two runs agree: the same variables; what was there stays as it is; the strings of the source are there -/
structure Like (s t : S) (p q : Nat) : Prop where
  var : s.var = t.var
  text : s.heap p = t.heap q
  old : p < s.next
  fixed : ∀ k, k < N → t.heap k = T k

/-- both gave the same number and agree again, or both gave none -/
def Same (s t : S) (p q : Nat) : Option (Int × S) → Option (Int × S) → Prop
  | none, none => True
  | some (c, s'), some (d, t') => c = d ∧ Like T N s' t' p q ∧ s.next ≤ s'.next ∧ (∀ a, a < s.next → s'.heap a = s.heap a) ∧ t'.heap = t.heap
  | _, _ => False

/-- every string that is given is one of the source's -/
def E.fits : E → Bool
  | .set _ e | .byte e | .pass _ e => e.fits
  | .op _ a b | .seq a b => a.fits && b.fits
  | .ite c a b => c.fits && a.fits && b.fits
  | .give _ k a => decide (k < N) && a.fits
  | _ => true

variable {T N F}

theorem Same.bind {s t : S} {p q : Nat} {a b : Option (Int × S)} {f g : Int × S → Option (Int × S)} (h : Same T N s t p q a b)
    (r : ∀ c s' t', Like T N s' t' p q → Same T N s' t' p q (f (c, s')) (g (c, t'))) : Same T N s t p q (a.bind f) (b.bind g) := by
  match a, b, h with
  | none, none, _ => trivial
  | some (c, s'), some (d, t'), ⟨e, l, n, o, u⟩ =>
    subst e; have z := r c s' t' l; simp only [Option.bind_some]
    match h1 : f (c, s'), h2 : g (c, t') with
    | none, none => trivial
    | none, some _ => rw [h1, h2] at z; exact z
    | some _, none => rw [h1, h2] at z; exact z
    | some (c', s2), some (d', t2) =>
      rw [h1, h2] at z; obtain ⟨e', l', n', o', u'⟩ := z
      exact ⟨e', l', Nat.le_trans n n', fun a ha => (o' a (Nat.lt_of_lt_of_le ha n)).trans (o a ha), u'.trans u⟩

theorem Same.here {s t : S} {p q : Nat} (l : Like T N s t p q) (c : Int) : Same T N s t p q (some (c, s)) (some (c, t)) :=
  ⟨rfl, l, Nat.le_refl _, fun _ _ => rfl, rfl⟩

/-- one string for all gives what a new one each time gives: the same numbers, the same variables, and the same end -/
theorem one_for_all (hF : ∀ g, (F g).fits N = true) (n : Nat) : ∀ (e : E) (p q : Nat) (x : Int) (s t : S), e.fits N = true → Like T N s t p q →
    Same T N s t p q (eval T F false n e p x s) (eval T F true n e q x t) := by
  induction n with
  | zero => intros; trivial
  | succ n ih =>
    intro e p q x s t w l
    cases e with
    | int i => exact .here l _
    | num => exact .here l _
    | get v => simp only [eval, l.var]; exact .here l _
    | len => simp only [eval, l.text]; exact .here l _
    | set v e =>
      simp only [eval, Option.map_eq_bind]
      exact (ih e p q x s t w l).bind fun c s' t' l' => ⟨rfl, ⟨by simp [l'.var], l'.text, l'.old, l'.fixed⟩, Nat.le_refl _, fun _ _ => rfl, rfl⟩
    | byte i =>
      simp only [eval]; refine (ih i p q x s t w l).bind fun c s' t' l' => ?_
      simp only [l'.text]; cases (t'.heap q)[c.toNat]? with
      | none => trivial
      | some b => exact .here l' _
    | op f a b =>
      simp only [E.fits, Bool.and_eq_true] at w; simp only [eval, Option.map_eq_bind]
      exact (ih a p q x s t w.1 l).bind fun c s' t' l' => (ih b p q x s' t' w.2 l').bind fun d s2 t2 l2 => .here l2 _
    | seq a b =>
      simp only [E.fits, Bool.and_eq_true] at w; simp only [eval]
      exact (ih a p q x s t w.1 l).bind fun c s' t' l' => ih b p q x s' t' w.2 l'
    | ite c a b =>
      simp only [E.fits, Bool.and_eq_true] at w; simp only [eval]
      refine (ih c p q x s t w.1.1 l).bind fun d s' t' l' => ?_
      by_cases h : d = 0
      · simp only [h, if_true]; exact ih b p q x s' t' w.2 l'
      · simp only [h, if_false]; exact ih a p q x s' t' w.1.2 l'
    | pass g a =>
      simp only [eval]; exact (ih a p q x s t w l).bind fun c s' t' l' => ih (F g) p q c s' t' (hF g) l'
    | give g k a =>
      simp only [E.fits, Bool.and_eq_true, decide_eq_true_eq] at w; simp only [eval]
      refine (ih a p q x s t w.2 l).bind fun c s' t' l' => ?_
      simp only [given, if_true, Bool.false_eq_true, if_false]
      generalize hm : ({ s' with heap := fun a => if a = s'.next then T k else s'.heap a, next := s'.next + 1 } : S) = m
      have hn : m.next = s'.next + 1 := by rw [← hm]
      have hh : ∀ a, a < s'.next → m.heap a = s'.heap a := fun a ha => by rw [← hm]; simp [Nat.ne_of_lt ha]
      have l1 : Like T N m t' s'.next k := ⟨by rw [← hm]; exact l'.var, by rw [← hm]; simp [l'.fixed k w.1], by omega, l'.fixed⟩
      have z := ih (F g) s'.next k c m t' (hF g) l1
      match h1 : eval T F false n (F g) s'.next c m, h2 : eval T F true n (F g) k c t' with
      | none, none => trivial
      | none, some _ => rw [h1, h2] at z; exact z
      | some _, none => rw [h1, h2] at z; exact z
      | some (c', s2), some (d', t2) =>
        rw [h1, h2] at z; obtain ⟨e', l2, n2, o2, u2⟩ := z
        have keep : ∀ a, a < s'.next → s2.heap a = s'.heap a := fun a ha => (o2 a (by omega)).trans (hh a ha)
        exact ⟨e', ⟨l2.var, by rw [keep p l'.old, l'.text, u2], by have := l'.old; omega, l2.fixed⟩, by omega, keep, u2⟩

/-- compiled code makes none: the heap is as it was -/
theorem nothing_made (hF : ∀ g, (F g).fits N = true) {n : Nat} {e : E} {p q : Nat} {x c : Int} {s t t' : S} (w : e.fits N = true) (l : Like T N s t p q)
    (h : eval T F true n e q x t = some (c, t')) : t'.heap = t.heap := by
  have z := one_for_all hF n e p q x s t w l; rw [h] at z
  match h1 : eval T F false n e p x s with
  | none => rw [h1] at z; exact z.elim
  | some (_, _) => rw [h1] at z; exact z.2.2.2.2

/-- Why it must only be read.  A function that answers the first byte of its string and then puts 9 there, called twice with "7": new strings give 7 and 7,
one for all gives 7 and 9 -/
def firstThenNine (s : List Int) : Int × List Int := (s.headD 0, 9 :: s.tail)
example : ((firstThenNine [7]).1, (firstThenNine [7]).1) = (7, 7) ∧ ((firstThenNine [7]).1, (firstThenNine (firstThenNine [7]).2).1) = (7, 9) := by decide

end Glon.Constant
#print axioms Glon.Constant.one_for_all
#print axioms Glon.Constant.nothing_made
