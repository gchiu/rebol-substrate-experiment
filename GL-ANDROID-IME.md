# GL-ANDROID-IME: the system's keyboard in Glon's own text fields

Experimental, on `experiment/intent-android`. S1 is unchanged.

## Why Gboard failed

The host treated a keyboard as something that presses keys:

1. The field said it was a visible password without suggestions, so Gboard
   turned off suggestions, correction and swiping.
2. Asked for the text around the cursor, it answered with the unfinished word
   only, and with nothing after the cursor.
3. It never told the keyboard where the cursor or selection was
   (`updateSelection`), and refused `setComposingRegion`. A keyboard could not
   correct a word that was already there.
4. A correction became a number of Backspaces and new letters at Glon's caret.

Two older faults were found with it. Right and Delete in `edit_core.glon` took a
whole run of Chinese or emoji for one character (fixed, for the desktop too).
And each typed character went into a legacy buffer that sent everything typed so
far to Glon again and was full after 128 KB; edits of a keyboard do not use it.

## The choice

`BaseInputConnection` on an `Editable`, not a hidden `EditText`. Android's class
already does the editing (composing, correcting, deleting around the cursor). A
hidden `EditText` would do the same work but hold the focus, and need the same
two-way copying, its own look hidden, and care that two widgets never disagree.

```
keyboard -> TextInput (Android's Editable) -> one edit: START..END becomes TEXT, caret, anchor
         <- updateSelection, restartInput  <- the field as Glon shows it, after every event
```

- Glon's text is the real one. The copy is corrected from it as soon as no edit
  is on its way. Edits carry the text they were made on; if the application
  changed it meanwhile, new text goes to the caret instead of a wrong place.
- After a tap or a cursor key, the next edit waits for its result, 0.3 s at most.
- Offsets are UTF-16 in Java, bytes in Glon, always between characters.
  Backspace takes a character as people see it (a family of emoji at once).
- A password gives the keyboard only bullets.
- An application needs no Java and no change: it hears `on-change` as before.

`view/glon/input.glon` is Glon's side, `gv_glon_host_input` and `_input_edit`
the host's, `TextInput.java` Android's. Another system's keyboard can use the
first two.

## Tests

| What | How |
|---|---|
| `test_gui_p2 input` | the edits themselves, on a desktop |
| `accept_ime.py` (52) | a test keyboard makes a real keyboard's calls, on an emulator |
| Gboard 17.2, English and Pinyin | its keys pressed on an emulator (Android 17), results read from the saved notes |

`accept_ime.py` shows that the calls work, not that Gboard does. Pressed in the
real Gboard: typing, deletion, `teh` corrected to `the`, a suggestion for a word in
the middle, swiping `hello world`, `你好，世界` from Pinyin candidates, an emoji
from its picker, and the space bar moving the cursor.

On a real phone (Android 13, Gboard 18.8.4, 29 December 2026) Graham Chiu tried
Glon Notes 1.1 by hand and reported that all of it works: suggestions, swiping,
`你好，世界` from Pinyin, voice dictation, Backspace and fast typing, and a note
reopened. Not tested: other Android versions before 17, other keyboards.

## Keys and text in order (kit 0.1.0)

A keyboard can press *keys* (Backspace, arrows, Enter) as well as edit text.
Android sends a pressed key round by the window's queue, so text committed right
after it arrived first: with nothing between the two, the order was wrong nearly
every time in a test keyboard, though it was never seen with Gboard. Now
`TextInput.sendKeyEvent` handles the key in its turn, on the way the text comes.
The next edit waits up to 2 seconds, not 0.3, for Glon to finish with a key or
tap, so a slow application delays typing and does not misplace it. Enter in an
`area` is an edit like any other. `accept_ime.py order`: 60 sequences, all right.
Graham Chiu then tried Notes from kit 0.1.0 on a phone (Android 13, Gboard) on
29 December 2026 and reported that it works.

## Limits

No selection handles, undo, or "next field" key. At most 3,900 bytes in a field.
Long lines of an area do not wrap. The keyboard is not told where on the screen
the caret is, so a floating candidate window cannot follow it.
