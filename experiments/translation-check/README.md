# Is it intact, and is it current?

Two questions about a file that a translator made, which `aot.py check` asks as one:

- **Intact**: does the hash the file carries fit its text? Only the file is needed.
- **Current**: does making it again from its sources give the same text? The hash is left out of the comparison.

`check.py` answers them apart, for translations (`blocks.h`) and for what `../glon-to-masm` makes. Its first lines say how to ask.

`../s1-aot/translate.py` names a translation by a hash of itself and the code images; the translator in Glon by a hash of the text. So
`aot.py check` calls a file from the Glon translator stale when only the name differs. `check.py` does not, and neither translator nor
`aot.py` was changed.

What it cannot tell: the name `translate.py` gives does not cover the text, so such a file alone is UNCONFIRMED. With its sources, it is settled if it
is current. If it is not, whether it was changed or only made from older sources stays open. A hash guards against accidents, not against
someone who changes the text and the hash together; only making the file again shows that.

`test.py WORK` tries it on files as made, changed, out of date and both. It takes about a minute.
