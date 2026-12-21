/- Watchdog self-test: allocates memory until stopped. -/
def grow (n : Nat) (acc : Array Nat) : Array Nat := if n = 0 then acc else grow (n - 1) (acc.push n)
#eval (grow 400000000 #[]).size
