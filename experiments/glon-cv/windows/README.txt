Glon CV for Windows (experimental)
==================================

Two applications from RedCV by Francois Jouen (https://github.com/ldci/redCV),
rewritten in Glon with Intent windows:

  Contour.cmd   an image's shape: bounds, border and Freeman chain code
  Hough.cmd     straight lines in an image, by the Hough transform

Start
  Unzip the whole folder anywhere and double-click one of the two files.
  Nothing is installed and nothing is written outside this folder.
  Windows 10 or 11, 64-bit.  The program is not signed, so Windows may ask
  before it runs it the first time.

Hough is slow
  Its window takes about 30 seconds to appear.  Set Threshold to 100 before
  pressing Get Lines: at 32 it finds 499 lines and takes about a minute.
  Windows may call it "not responding" while it works.

Other images
  Both read ASCII PGM (P2) files of at most 256 x 256, one image row a line.
  Put NAME.pgm and the same picture as NAME.png in
  glon\experiments\glon-cv\images\ and type
  experiments/glon-cv/images/NAME.pgm in the File field.

What is here
  bin\        the program, glon_demo_4m.exe, and the libraries it needs
  glon\       the Glon sources it loads.  glon\experiments\glon-cv\ is the
              experiment itself: applications, algorithms (*.method), their
              compiler, tests and documents
  licenses\   the libraries' licences and where their sources are
  BUILD.md    how to build this package again
  SHA256SUMS.txt

Known faults
  Letters such as g and p are cut off in text fields.  Both windows have the
  title "Glon/View GV-1 demonstration".  They look slightly blurred when the
  screen scale is not 100 %.

Sources, https://github.com/gchiu/rebol-substrate-experiment
  the program    commit @HOST@ (unmodified)
  applications   commit @APPS@

RedCV's algorithms are under the Boost Software License 1.0
(licenses\REDCV-BSL-License.txt).  The Glon repository has no licence file.
