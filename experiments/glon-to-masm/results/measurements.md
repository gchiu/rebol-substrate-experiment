# Stage 3

`measure.py`, best of 3 rounds, on 4 shared cores (GCC 13, x86-64 Linux). nasch is 200 steps of the traffic simulation.

| program | call | back end | evaluated | compiled | times faster | memory, evaluated | memory, compiled |
|---|---|---|---|---|---|---|---|
| fib | fib 24 | frozen S1 | 1082.1 ms | 16.11 ms | 67 | 2.00 MB | 2.11 MB |
| fib | fib 24 | fast | 653.4 ms | 10.43 ms | 63 | 2.00 MB | 2.11 MB |
| fib | fib 24 | native | 68.4 ms | 1.34 ms | 51 | 2.52 MB | 2.60 MB |
| gcd | sum-gcd 2000 144 | frozen S1 | 204.4 ms | 3.47 ms | 59 | 2.00 MB | 2.11 MB |
| gcd | sum-gcd 2000 144 | fast | 124.2 ms | 2.20 ms | 56 | 2.01 MB | 2.11 MB |
| gcd | sum-gcd 2000 144 | native | 12.1 ms | 0.38 ms | 32 | 2.52 MB | 2.61 MB |
| collatz | longest 300 | frozen S1 | 196.9 ms | 2.23 ms | 88 | 2.01 MB | 2.11 MB |
| collatz | longest 300 | fast | 121.1 ms | 1.43 ms | 85 | 2.02 MB | 2.10 MB |
| collatz | longest 300 | native | 11.8 ms | 0.17 ms | 70 | 2.53 MB | 2.61 MB |
| primes | primes 1500 | frozen S1 | 130.4 ms | 2.21 ms | 59 | 2.00 MB | 2.09 MB |
| primes | primes 1500 | fast | 85.6 ms | 1.43 ms | 60 | 2.02 MB | 2.11 MB |
| primes | primes 1500 | native | 7.8 ms | 0.25 ms | 31 | 2.51 MB | 2.62 MB |
| mandelbrot | mandelbrot 24 16 60 | frozen S1 | 273.3 ms | 5.44 ms | 50 | 1.98 MB | 2.12 MB |
| mandelbrot | mandelbrot 24 16 60 | fast | 169.4 ms | 3.61 ms | 47 | 2.00 MB | 2.12 MB |
| mandelbrot | mandelbrot 24 16 60 | native | 16.7 ms | 0.41 ms | 41 | 2.54 MB | 2.62 MB |
| nasch | nasch-init-seed 1 nasch-init loop/range 'i 0 200 [ nasch-step ] nasch-seed | frozen S1 | 685.8 ms | 16.13 ms | 43 | 2.05 MB | 2.28 MB |
| nasch | nasch-init-seed 1 nasch-init loop/range 'i 0 200 [ nasch-step ] nasch-seed | fast | 455.9 ms | 10.18 ms | 45 | 2.05 MB | 2.25 MB |
| nasch | nasch-init-seed 1 nasch-init loop/range 'i 0 200 [ nasch-step ] nasch-seed | native | 40.7 ms | 1.15 ms | 35 | 2.64 MB | 2.82 MB |

| program | code, cells | source, tokens | source, bytes | compiled file, bytes |
|---|---|---|---|---|
| fib | 123 | 27 | 67 | 1522 |
| gcd | 227 | 69 | 195 | 3162 |
| collatz | 266 | 84 | 360 | 2986 |
| primes | 233 | 65 | 261 | 2715 |
| mandelbrot | 451 | 116 | 580 | 4215 |
| nasch | 2272 | 858 | 10457 | 32476 |

## How much really runs compiled (`coverage.py`)

S1 instructions, by where they are, on frozen S1 with a counter for each cell of code. What loading takes is left out.

| program | functions compiled | S1 instructions, evaluated | compiled | of these in compiled functions | in support.glon | in masm words of the source | in the evaluator and collector | evaluator work left |
|---|---|---|---|---|---|---|---|---|
| fib | 1 of 1 | 574,311,697 | 8,859,871 | 75.4% | 24.6% | 0.0% | 0.0% | 0.00% |
| gcd | 3 of 3 | 103,900,643 | 1,980,830 | 49.8% | 50.1% | 0.0% | 0.1% | 0.00% |
| collatz | 2 of 2 | 103,678,018 | 1,292,753 | 54.8% | 45.1% | 0.0% | 0.1% | 0.00% |
| primes | 2 of 2 | 65,117,070 | 1,307,056 | 42.6% | 57.2% | 0.0% | 0.1% | 0.00% |
| mandelbrot | 2 of 2 | 140,719,337 | 3,077,058 | 30.1% | 69.8% | 0.0% | 0.1% | 0.00% |
| nasch | 24 of 27 | 315,036,360 | 8,405,489 | 29.1% | 60.8% | 6.1% | 4.0% | 0.11% |

The last column is what the evaluator and the collector still do, against what they did before.

## Size, loading, memory, recursion (`density.py`, 3 rounds)

support.glon and link.glon: 2299 cells
| | cells | frozen S1, ms | native, ms | to load, ms | memory, MB |
|---|---|---|---|---|---|
| fib | 123 | 16.43 | 1.287 | 7.1 | 2.09 |
| gcd | 227 | 3.54 | 0.395 | 11.0 | 2.09 |
| collatz | 266 | 2.23 | 0.174 | 10.5 | 2.11 |
| primes | 233 | 2.23 | 0.246 | 9.9 | 2.09 |
| mandelbrot | 451 | 5.79 | 0.411 | 12.0 | 2.11 |
| nasch | 2272 | 15.82 | 1.189 | 47.6 | 2.25 |
| sum | 3572 | | | | |

recursion: 1587 deep

# Stage 2

measure.py, 3 to 5 rounds, on 4 shared cores (GCC 13, x86-64 Linux).  The code of stage 2.

| program | call | back end | evaluated | compiled | times faster | memory, evaluated | memory, compiled |
|---|---|---|---|---|---|---|---|
| fib | fib 24 | frozen S1 | 1274.7 ms | 17.14 ms | 74 | 2.00 MB | 2.09 MB |
| fib | fib 24 | fast | 646.8 ms | 12.99 ms | 50 | 2.00 MB | 2.10 MB |
| fib | fib 24 | native | 68.6 ms | 1.36 ms | 50 | 2.53 MB | 2.58 MB |
| gcd | sum-gcd 2000 144 | frozen S1 | 213.1 ms | 3.51 ms | 61 | 2.02 MB | 2.09 MB |
| gcd | sum-gcd 2000 144 | fast | 126.4 ms | 2.16 ms | 59 | 2.02 MB | 2.09 MB |
| gcd | sum-gcd 2000 144 | native | 12.3 ms | 0.39 ms | 31 | 2.50 MB | 2.60 MB |
| collatz | longest 300 | frozen S1 | 200.7 ms | 2.37 ms | 85 | 2.00 MB | 2.09 MB |
| collatz | longest 300 | fast | 127.9 ms | 1.52 ms | 84 | 2.03 MB | 2.09 MB |
| collatz | longest 300 | native | 11.6 ms | 0.18 ms | 64 | 2.51 MB | 2.61 MB |
| primes | primes 1500 | frozen S1 | 133.2 ms | 2.28 ms | 58 | 2.02 MB | 2.10 MB |
| primes | primes 1500 | fast | 79.9 ms | 1.90 ms | 42 | 2.00 MB | 2.09 MB |
| primes | primes 1500 | native | 7.6 ms | 0.28 ms | 27 | 2.51 MB | 2.59 MB |
| mandelbrot | mandelbrot 24 16 60 | frozen S1 | 273.4 ms | 5.44 ms | 50 | 2.00 MB | 2.11 MB |
| mandelbrot | mandelbrot 24 16 60 | fast | 172.6 ms | 3.33 ms | 52 | 2.02 MB | 2.11 MB |
| mandelbrot | mandelbrot 24 16 60 | native | 16.6 ms | 0.44 ms | 38 | 2.52 MB | 2.61 MB |

| program | code, cells | source, tokens | source, bytes | compiled file, bytes |
|---|---|---|---|---|
| fib | 123 | 27 | 67 | 1485 |
| gcd | 227 | 69 | 195 | 3124 |
| collatz | 266 | 84 | 360 | 2986 |
| primes | 233 | 65 | 261 | 2715 |
| mandelbrot | 451 | 116 | 580 | 4215 |

support.glon and link.glon take 2,006 cells of code once in a program.  Code may use the first 20,224 cells; 14,810 are in use before
them, so 3,408 are left for compiled code.  (Stage 1: 2,301 and 3,113.  Its own report said some 3,400, from a limit 256 too high.)

| to compile, best of 5, whole process | fib | mandelbrot |
|---|---|---|
| in Glon on frozen S1 | 149 ms | 327 ms |
| in Glon on ../s1-fast | 115 ms | 230 ms |
| in Python | 30 ms | 30 ms |

Recursion: `deep: func [n] [ either = n 0 [ 0 ] [ + 1 deep - n 1 ] ]` reaches a depth of 40 evaluated and 1,734 compiled.
A deeper call stops the evaluator; compiled code then stops in the same way, but later.  If a call goes back to the evaluator each time,
because an argument or a global is not what it was compiled for, the depth is 19.

demo/shop/demos/nasch.glon, a traffic simulation: 7 of 27 functions compile, to 384 cells.  200 steps end with the same positions, speeds
and random seed, in 0.58 s and not 0.70 on frozen S1, 0.43 and not 0.53 on ../s1-fast.
