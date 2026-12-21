/-
GL-FV2 Phase 0: determinism of the S1 model, stated explicitly.

`step` and `exec` are Lean functions, so the core statements below hold by
construction. They are stated so that the property is on record, and so that
it is clear WHAT is deterministic:

* the outcome of a step depends only on the memory contents: there is no
  hidden state (`step_congr`, using memory extensionality `Mem.ext_rd`);
* every postcondition proved about a run is about one and the same final state
  (`After.and`, `After.unique`);
* once the machine halts or faults, more fuel changes nothing (`exec_halted_stable`,
  `exec_faulted_stable`).

All of this is about the MODEL. Whether the compiled C program is deterministic
(for example, with respect to uninitialised memory or compiler choices on UB) is a
separate, empirical question. The differential tests in diff/ give evidence for
defined programs only.
-/
import S1.Exec

namespace S1
variable {c : Cfg}

/-! ## The step function -/

/-- One state has exactly one outcome. -/
theorem step_deterministic {s : Mem c} {o₁ o₂ : Outcome c}
    (h₁ : step s = o₁) (h₂ : step s = o₂) : o₁ = o₂ := by
  rw [← h₁, ← h₂]

/-- A run of `n` steps from one state has exactly one result (state or fault,
together with its output trace). -/
theorem exec_deterministic {n : Nat} {s : Mem c} {r₁ r₂ : Result c}
    (h₁ : exec n s = r₁) (h₂ : exec n s = r₂) : r₁ = r₂ := by
  rw [← h₁, ← h₂]

/-- Two memories with the same contents are the same memory. -/
theorem Mem.ext_rd {s t : Mem c} (h : ∀ a, s.rd a = t.rd a) : s = t := by
  cases s with
  | mk sa sh =>
  cases t with
  | mk ta th =>
  have hsz : sa.size = ta.size := by rw [sh, th]
  have harr : sa = ta := by
    apply Array.ext hsz
    intro i hi1 hi2
    have hi : (i : Int) < c.N := by rw [sh] at hi1; omega
    have := h i
    simp only [Mem.rd, Int.toNat_natCast] at this
    rw [dif_pos ⟨by omega, hi⟩, dif_pos ⟨by omega, hi⟩] at this
    exact this
  subst harr
  rfl

/-- No hidden state: the outcome of a step is determined by the memory contents. -/
theorem step_congr {s t : Mem c} (h : ∀ a, s.rd a = t.rd a) : step s = step t := by
  rw [Mem.ext_rd h]

theorem exec_congr {n : Nat} {s t : Mem c} (h : ∀ a, s.rd a = t.rd a) : exec n s = exec n t := by
  rw [Mem.ext_rd h]

/-! ## Runs -/

/-- Two contracts about the same run speak about the same final state. -/
theorem After.and {n : Nat} {s : Mem c} {P Q : Mem c → Prop}
    (hP : After n s P) (hQ : After n s Q) : After n s (fun t => P t ∧ Q t) := by
  unfold After at *
  split at hP
  · rename_i t h
    rw [h] at hQ
    exact ⟨hP, hQ⟩
  · exact hP.elim

/-- The state reached after `n` silent steps is unique. -/
theorem After.unique {n : Nat} {s t₁ t₂ : Mem c}
    (h₁ : After n s (fun t => t = t₁)) (h₂ : After n s (fun t => t = t₂)) : t₁ = t₂ := by
  have h := After.and h₁ h₂
  unfold After at h
  split at h
  · exact h.1 ▸ h.2
  · exact h.elim

/-- Once halted, the result no longer depends on the fuel. -/
theorem exec_halted_stable {n m : Nat} {s t : Mem c} {tr : List Event}
    (h : exec n s = .halted t tr) : exec (n + m) s = .halted t tr := by
  rw [exec_add, h]

/-- Once faulted, the result no longer depends on the fuel. -/
theorem exec_faulted_stable {n m : Nat} {s : Mem c} {f : Fault} {tr : List Event}
    (h : exec n s = .faulted f tr) : exec (n + m) s = .faulted f tr := by
  rw [exec_add, h]

end S1
