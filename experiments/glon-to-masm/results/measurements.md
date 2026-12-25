measure.py BUILD WORK 3, a program at a time, two at once, on 4 shared cores (GCC 13, x86-64 Linux).

| program | call | back end | evaluated | compiled | times faster | memory, evaluated | memory, compiled |
|---|---|---|---|---|---|---|---|
| fib | fib 24 | frozen S1 | 1271.5 ms | 29.84 ms | 43 | 2.04 MB | 2.05 MB |
| fib | fib 24 | fast | 843.0 ms | 18.87 ms | 45 | 2.01 MB | 2.06 MB |
| fib | fib 24 | native | 70.5 ms | 1.37 ms | 51 | 2.53 MB | 2.64 MB |
| gcd | sum-gcd 2000 144 | frozen S1 | 225.6 ms | 5.35 ms | 42 | 2.02 MB | 2.06 MB |
| gcd | sum-gcd 2000 144 | fast | 130.0 ms | 4.36 ms | 30 | 2.00 MB | 2.09 MB |
| gcd | sum-gcd 2000 144 | native | 12.8 ms | 0.58 ms | 22 | 2.55 MB | 2.62 MB |
| collatz | longest 300 | frozen S1 | 201.4 ms | 4.10 ms | 49 | 2.02 MB | 2.09 MB |
| collatz | longest 300 | fast | 151.7 ms | 2.23 ms | 68 | 2.00 MB | 2.10 MB |
| collatz | longest 300 | native | 11.7 ms | 0.22 ms | 54 | 2.55 MB | 2.61 MB |
| primes | primes 1500 | frozen S1 | 128.1 ms | 3.31 ms | 39 | 1.98 MB | 2.14 MB |
| primes | primes 1500 | fast | 90.5 ms | 2.48 ms | 36 | 2.00 MB | 2.07 MB |
| primes | primes 1500 | native | 8.1 ms | 0.20 ms | 41 | 2.54 MB | 2.61 MB |
| mandelbrot | mandelbrot 24 16 60 | frozen S1 | 273.9 ms | 6.31 ms | 43 | 1.99 MB | 2.10 MB |
| mandelbrot | mandelbrot 24 16 60 | fast | 175.2 ms | 4.21 ms | 42 | 2.01 MB | 2.10 MB |
| mandelbrot | mandelbrot 24 16 60 | native | 16.4 ms | 0.41 ms | 40 | 2.57 MB | 2.65 MB |

| program | code, cells | source, tokens | source, bytes | compiled file, bytes |
|---|---|---|---|---|
| fib | 412 | 27 | 67 | 1877 |
| gcd | 1275 | 69 | 195 | 5173 |
| collatz | 1057 | 84 | 360 | 5113 |
| primes | 1131 | 65 | 261 | 5092 |
| mandelbrot | 2115 | 116 | 580 | 9882 |

support.glon and link.glon take 2,301 cells of code once in a program.  Before them 14,810 of the 20,480 cells are in use, so
some 3,400 are left for compiled code.  The reader refuses more: "masm code space exhausted".  The layout allows no larger CODE_CAP.

| best of 5, whole process | fib | mandelbrot |
|---|---|---|
| start with the source alone, frozen S1 | 1.6 ms | 1.5 ms |
| and with support, link and the compiled file | 4.6 ms | 6.8 ms |
| the same two, native | 1.6, 2.3 ms | 1.7, 2.6 ms |
| to compile: in Glon on frozen S1 | 133 ms | 408 ms |
| in Glon on ../s1-fast | 99 ms | 285 ms |
| in Python | 27 ms | 28 ms |

Recursion: `deep: func [n] [ either = n 0 [ 0 ] [ + 1 deep - n 1 ] ]` reaches a depth of 40 evaluated and 968 compiled.
A deeper call stops the evaluator; compiled code then stops in the same way, but later.

demo/shop/demos/nasch.glon, a traffic simulation: 10 of 27 functions compile, to 3,609 cells, and that does not fit.  Its
inner loops are among the other 17, which use block-at.
