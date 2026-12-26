# Is it intact, and is it current?

Two questions about a file that a translator made, which `aot.py check` asks as one:

- **Intact**: does the hash the file carries fit its text? Only the file is needed.
- **Current**: does making it again from its sources give the same text? The hash is left out of the comparison.

`check.py` answers them apart, for translations (`blocks.h`) and for what `../glon-to-masm` makes. Its first lines say how to ask.

Both translators, `../s1-aot/translate.py` and `../s1-aot-glon`, name a translation by a hash of its text, so the question whether it is intact has
the same answer for both. A file that `translate.py` made before December 2026 carries another hash and is not intact here: make it again.

A hash guards against accidents, not against someone who changes the text and the hash together; only making the file again shows that.

`test.py WORK` tries it on files as made, changed, out of date and both. It takes about a minute.
