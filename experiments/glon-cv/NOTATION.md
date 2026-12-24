# The algorithm notation

This is the definition of the notation the `.method` files are written in and
`tools/methodc.py` compiles to Glon. It is a separate language that targets
Glon, not a part of Intent (decided 24 December 2026; the evidence is in
`EVIDENCE.md`). Intent describes the window; Glon code calls the routines by
name. `.intent` is kept for Intent GUI files. It is still an experiment:
section 7 lists what is unsettled.

It has one purpose: loops over the elements of matrices, in integers, written
once and run either as fast compiled code or as ordinary Glon.

    routine cv/first "first of count pixels equal to value, from pos by step, or -1"
    [ mat [matrix!] pos step count value ] [
        while [count > 0] [
            if mat/:pos = value [ return pos ]
            pos: pos + step
            count: count - 1
        ]
        return -1
    ]

## 1. Grammar

The compiler reads several files as one.

```ebnf
file       = { routine } ;
routine    = "routine" , word , string , "[" , { parameter } , "]" , block ;
parameter  = name , [ "[" , ( "matrix!" | "string!" ) , "]" ] ;
block      = "[" , { statement } , "]" ;

statement  = name , ":" , expression                        (* set a variable *)
           | element , ":" , expression                     (* store an element *)
           | "while" , "[" , expression , "]" , block
           | "if" , expression , block
           | "either" , expression , block , block
           | "return" , expression ;

expression = operand , { operator , operand } ;             (* left to right *)
operator   = "+" | "-" | "*" | "/" | "//"
           | "=" | "<>" | "<" | ">" | "<=" | ">="
           | "and" | "or" ;
operand    = integer | name | element | call | "(" , expression , ")" ;
element    = name , "/:" , ( name | integer | "(" , expression , ")" ) ;
call       = word , { operand } ;                           (* one per parameter *)

integer    = [ "-" ] , digit , { digit } ;
name       = letter , { letter | digit | "?" | "!" | "-" } ;
word       = letter , { letter | digit | "?" | "!" | "-" | "/" } ;
string     = '"' , { any character but '"' } , '"' ;
```

- Tokens are separated by spaces, except around `[ ] ( )`. `a - 1` subtracts;
  `a -1` is an error; `a-1` is a name.
- `;` starts a comment that ends with the line.
- `routine while if either return and or` are reserved.
- An element and the `:` that stores into it are written without a space:
  `m/:i: 0`, `m/:(i + 1): 0`.
- A line break means nothing.
- The source is text for the compiler. It is not a block the Glon reader can
  load: `m/:i` and `m/:(i + 1)` are not Glon words.

## 2. Checked before anything runs

The compiler refuses a file in which:

- a routine or parameter name is used twice, or a type is not known;
- a number is outside Glon's native integer range, -2^59 to 2^59 - 1;
- a matrix or string is used as an integer, set, or passed where the other kind
  or an integer is wanted;
- a string is stored into;
- `and` or `or` is given something that is not a comparison or another `and` or `or`;
- a variable can be read before it is set, on any path (a loop's block may run
  no times, so it does not count as setting anything after it);
- a statement follows a `return` in its block;
- a call names a routine that is not defined earlier in the file. So there is
  no recursion;
- a routine for the plain Glon target has a call beside `//`: that target works
  the left side out twice. Set a variable to it first.

## 3. Values

- Every variable is an integer. Variables belong to one call of one routine,
  need no declaration and are never visible outside. A parameter is a variable
  that starts with the argument; setting it does not affect the caller.
- `matrix!` is a row of n integers. The notation has no width or height: element
  (x, y) is `m/:(y * w + x)`. Elements may be any integer, are read and written
  in place, and are shared with the caller.
- 1,024 cells that hold 0 lie before element 0 and after element n - 1. Reading
  them is allowed and gives 0, so a loop can look one line past the edge of any
  image up to 1,023 wide without testing for it. Writing them is an error.
- `string!` is Glon text. `s/:i` is byte i, 0 to 255, read only.

In Glon a matrix is made by `cv/matrix` in `cv.glon`. It is a STRING! object
whose cells are used as integers. See "Departures" below.

## 4. Meaning

- Operators have no precedence: `h - 1 * w + x` is `((h - 1) * w) + x`, as in
  REBOL.
- `/` divides and drops the fraction, toward zero: `-7 / 2` is -3. `//` is
  the remainder of that, with the sign of the left side: `-7 // 2` is -1. There are
  no fractions.
- A comparison gives 1 or 0. So do `and` and `or`. Both of their sides
  must be free of errors: `(i < n) and (m/:i = 0)` may read `m/:i` even when i is n.
  A target may leave out the right side when the left one decides.
- Operands, arguments and the parts of a store are worked out from left to right.
- `if`, `either` and `while` take any integer; 0 is false and the rest true.
- `while` works out its condition before every round.
- `return` ends the routine, from inside any loop, with that integer. A routine
  that reaches its end answers 0.
- **Errors:** an index outside what section 3 allows, division by 0, and a
  result outside the integer range. A program that does one of these is wrong,
  and what happens then depends on the target (section 5).

`tests/interp.py` executes these rules directly and stops at every error. It is
the reference the compiled code is compared with.

## 5. Two targets

| | masm word | Glon function (`--plain=NAME`) |
|---|---|---|
| speed, per element | 0.05 to 0.11 us | 22 to 61 us |
| code cells | 86 to 306 a routine, permanent | none (46 once, for `matrix/poke`) |
| calls to other routines | refused: a masm word cannot call one | yes |
| variables, with parameters | 13 | 14, or 15 without an early return |
| size | 511 tokens, 64 labels, 128 branches | the loader's |
| needs loaded | nothing | `strings-ext.glon`, `list.glon` (`loop/until`) |
| overflow | wraps | SIN! `math overflow` |
| divide by 0 | stops the process | SIN! `math divide-by-zero` |
| bad index | reads or writes other memory | the same; with `--checked`, SIN! `range` |
| argument of the wrong type | not noticed | not noticed; with `--checked`, SIN! `type` |
| can be interrupted, can yield | no | as any Glon |

For a program without errors the two give the same answers and the same
matrices. The choice is the builder's, one routine at a time; nothing in the
source mentions it.

## 6. How the generated Glon keeps Glon's contracts

| Contract | What the compiler does |
|---|---|
| A set-word assigns an existing global of that name (law 2) | A variable `x` is the local `x~`, made at the top of the function. `~` cannot occur in a name of the notation |
| 16 bindings a context | counted; refused above it |
| masm limits: 511 tokens, 64 labels, 128 references | counted; refused above them |
| Only tagged values on scanned state when memory is allocated | A masm word removes every tag on entry, allocates nothing, calls nothing, and tags its one result last |
| Scratch D and E belong to the runtime | uses A, B, C, F and M1_S0 to M1_S8 only; the M1 task words use those only inside themselves, and no compiled word yields |
| 64 cells of data-stack guard | the depth is counted at compile time; the deepest here is 9 |
| Results are declared | `ARITY 1`, always one integer |
| Checked arithmetic is Glon's; raw masm is unchecked (law 6b) | left as each target has it |
| `s/raw-at` is for validated wrappers only (law 9a) | **departure**: see below |

## 7. Departures

These do not follow Glon's laws and would have to be settled before the
notation could be more than an experiment.

1. **A matrix is a STRING! that is written in place and holds values above
   255.** Law 9a says a string is immutable bytes. No operation of either
   application treats a matrix as text, but nothing prevents one. A real matrix
   type would need its own object kind and code cells.
2. **A masm routine is an ordinary global word that trusts its arguments.** Glon
   code that calls `cv/scan 5 0 10 10 1 10 0 0` reads other memory. The same routine
   as a plain Glon function does too, because `s/raw-at` does not check either. Law 9a allows raw
   workers only behind a wrapper that checks. The applications call them with
   matrices they made themselves and are that wrapper in practice, but it is not enforced.
3. **Division by zero in a masm routine stops the process** instead of raising.
4. **Scratch cells.** The project's masm convention is scratch A, B, C and F and
   bounded return-stack locals. A routine with more than four variables also
   uses M1_S0 to M1_S8, the task library's scratch. That is safe only because
   neither side yields while using them.
5. **The guard is a constant**, so an image wider than 1,023 could be read
   outside it. `pgm.glon` refuses images above 256 x 256.
