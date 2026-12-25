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
