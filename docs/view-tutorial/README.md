# Glon View tutorial: building a GUI with Intent

This tutorial shows how to write desktop GUI applications with the **existing**
Glon View, using **Intent**, its declarative dialect. Every widget has a small,
complete example program in `examples/`. Each program was run with the real
View launcher, and the screenshot beside it is its first frame
(`run-examples.sh` regenerates them).

It describes Glon View as it is today on the `ci/glon-core-ci-3` branch
(commit `f2916791`): Linux, SDL2 + Cairo + Pango. Windows and macOS builds are
planned but not yet available.

## Contents

1. [How it fits together](#1-how-it-fits-together)
2. [Running an example](#2-running-an-example)
3. [The shape of a program](#3-the-shape-of-a-program)
4. [Layout](#4-layout)
5. [Text and labels](#5-text-and-labels)
6. [Text input: field, password, read-only, area](#6-text-input)
7. [Buttons](#7-buttons)
8. [Check and choice](#8-check-and-choice)
9. [Drop-down and list](#9-drop-down-and-list)
10. [Table](#10-table)
11. [Tabs](#11-tabs)
12. [Images, icons, styles and themes](#12-images-icons-styles-and-themes)
13. [Forms and validation](#13-forms-and-validation)
14. [Custom drawing: box and vid](#14-custom-drawing-box-and-vid)
15. [More windows](#15-more-windows)
16. [Hosted components](#16-hosted-components)
17. [Reference: events, face/ and form/ words](#17-reference)
18. [Rules the dialect enforces, and known limits](#18-rules-and-known-limits)

---

## 1. How it fits together

| Layer | What it is | You write |
|---|---|---|
| **View** (C) | the retained scene: nodes, layout boxes, drawing, hit testing, windows | nothing |
| **VID** (Glon) | machine widget constructors: `vid/field`, `vid/checkbox`, … | rarely (the `vid` escape) |
| **Intent** (Glon) | the human-readable dialect: `layout [ label "Name:" name: field 20 ]` | **this** |

An Intent layout is a block of **data**. Words like `field`, `across` and
`on-click` are read by Intent, not evaluated, so they need no definitions.
Behaviour lives in ordinary Glon functions that the layout names.

## 2. Running an example

Get the source (View is on the `ci/glon-core-ci-3` branch, not `main`). You need a
C compiler, make, pkg-config and the SDL2, Cairo, Pango and libjpeg development
packages (on Debian/Ubuntu: `libsdl2-dev libcairo2-dev libpango1.0-dev
libjpeg-dev`).

```sh
git clone https://github.com/gchiu/rebol-substrate-experiment.git
cd rebol-substrate-experiment
git checkout ci/glon-core-ci-3
cd view
make build/glon_demo_1m                      # once
./build/glon_demo_1m --root .. --vocab-vid --app /path/to/examples/06-table.glon
```

- `--vocab-vid` loads the Intent stack (VID, Intent, the list and string libraries).
- `--width W --height H` sets the window size.
- `--windows` loads the optional window words (section 15).
- `--screenshot file.png` renders the first frame to a PNG instead of opening a window. Combine it with `SDL_VIDEODRIVER=dummy` to run with no display at all. That is how this tutorial's screenshots were made: `GLON_REPO=<checkout> bash run-examples.sh`.
- Use `glon_demo_4m` (a 4M-cell memory profile) for big applications.
- Image and icon paths in a layout are relative to `--root` (the repository root).

## 3. The shape of a program

[`examples/01-hello.glon`](examples/01-hello.glon)

```glon
[
hello/greet: func [self event] [
    face/set-text form/field form/current 'status "Hello from Glon!"
]

hello/form: layout [
    heading "Hello, Glon View"
    text "Intent describes the window; Glon decides what it does."
    across
    button "Say hello" on-click hello/greet
    status: label 30 "Press the button."
]
view hello/form
]
```

![01-hello](shots/01-hello.png)

- `layout [ ... ]` makes a layout. `view` shows it in the main window.
- `status:` **names** a widget. Handlers find it with `form/field form/current 'status`, which gives a *face handle*.
- A **handler** is a function of `self event`: `self` is the widget's handle and `event` the event record. `on-click hello/greet` names it. It is looked up when the event arrives, so it may be defined later or redefined.
- Prefixed names such as `hello/greet` are a convention that keeps an application's globals apart.

## 4. Layout

[`examples/02-layout.glon`](examples/02-layout.glon)

```glon
lay/form: layout [
    margin 16
    space 8
    heading "Layout"
    text "Widgets go down the window; 'across' starts a row, 'return' ends it."
    rows: panel [
        across
        label 10 "Name:" right     name: field 24
        return
        label 10 "Village:" right  village: field 16
        return
        label 10 "Phone:" right    phone: field 12 fixed
        return
        compact: panel [ margin 4  space 2   label 12 "Compact" center  button 10 "One"  button 10 "Two" ]
        roomy:   panel [ margin 14 space 12  label 12 "Roomy" center    button 10 "One"  button 10 "Two" ]
        return
        button "OK"
        pad 24
        button 14 "Wide button"
    ]
    notes: area 40 3 "This area takes the window's spare height." fill-height
]
```

![02-layout](shots/02-layout.png)

| Word | Meaning |
|---|---|
| `down` (default) / `across` | place the next widgets in a column / a row |
| `return` | start a new row (across) or column (down) |
| `margin N` | inner margin of the window or panel, in pixels |
| `space N` | gap between widgets (default 8) |
| `pad N` | extra gap before the next widget |
| `panel [ ... ]` | a nested container with its own cursor, margin and spacing |
| `left` `center` `right`, `top` `middle` `bottom` | alignment of the widget just added |
| `stretch` / `fixed` | let the widget grow with the window / keep its size |
| `fill-height` | take the spare height (only in a **down** run) |
| `hidden`, `disabled` | start hidden / greyed out (section 13) |

Sizes are in **character units** (`field 24` holds about 24 characters). Fields
are flexible by default; labels and buttons are fixed.

## 5. Text and labels

`heading "…"` is a title. `label N "…"` is a fixed-width text in a field-high row,
which lines up with fields beside it. `text "…"` is text with no width argument.
Text does **not** wrap: keep lines short or split them. Styles (section 12) give
larger, bold or monospace text.

## 6. Text input

[`examples/03-text-input.glon`](examples/03-text-input.glon)

```glon
txt/changed: func [self event] [ txt/say s/+ "Typing: " face/value self ]
txt/entered: func [self event] [ txt/say s/+ "Enter pressed in: " face/name self ]

txt/form: layout [
    heading "Text input"
    across
    label 10 "Name"      name: field 24 "Ann Lee" on-change txt/changed on-enter txt/entered
    return
    label 10 "Email"     email: field 24 on-focus txt/focused on-blur txt/left
    return
    label 10 "Password"  pin: field 24 password
    return
    label 10 "Member ID" id: field 12 "M00042" read-only
    return
    label 10 "Notes"     notes: area 24 4 "Enter starts a new line here."
    return
    status: label 40 "Type in a field."
]
```

![03-text-input](shots/03-text-input.png)

- `field N "default"` is single-line text. `face/value` reads it and `face/set-value` / `face/set-text` change it.
- `password` shows bullets and refuses copying. `read-only` allows caret, selection and copy, but no edits.
- `area COLS ROWS "text"` is multi-line: Enter adds a line, and Up/Down move by line.
- **Keys:**
  - arrows, Home and End move the caret;
  - Shift+arrows select;
  - Ctrl+A, C, X and V select all, copy, cut and paste;
  - Tab and Shift+Tab move between widgets.
- **Events:** `on-change` (every edit), `on-enter` (Enter in a field), `on-focus`, `on-blur`.

## 7. Buttons

`button "Caption" on-click HANDLER`. An optional width comes first: `button 14 "Wide"`.
`button "Save" icon "view/images/save.png"` adds an icon, and `disabled` greys it out.
A block can stand in for a named handler: `button "Clear" [ form/clear form/current ]`,
where the block is the body of `func [self event]`. Coloured and rounded buttons are
**styles** (section 12).

## 8. Check and choice

[`examples/04-check-choice.glon`](examples/04-check-choice.glon)

```glon
cc/form: layout [
    heading "Checks and choices"
    across
    news: check "Send me the newsletter"
    label "value:"  label 4 "0" follow news value
    return
    label 12 "Member kind"  kind: choice [ "Individual" "I"  "Household" "H"  "Business" "B" ]
    return
    label 12 "Selected"     label 14 "" follow kind text
    label "code:"           label 4 "" follow kind value
    return
    check "Disabled check" disabled
]
```

![04-check-choice](shots/04-check-choice.png)

- `check "Label"`: its value is 1 or 0 (Space toggles it).
- `choice [ "Label" "VALUE" … ]`: one of several, shown as radio buttons. `face/value` is the VALUE, `face/text` the label and `face/index` its position (1-based, 0 = none).
- `follow SOURCE value|text`: this label always shows the source widget's value or text, with no handler needed.

## 9. Drop-down and list

[`examples/05-dropdown-list.glon`](examples/05-dropdown-list.glon)

```glon
dl/villages: reduce [
    reduce [ "APW" "Apia" ]  reduce [ "SLL" "Salelologa" ]
    reduce [ "FGI" "Faleolo" ]  reduce [ "ASU" "Asau" ]
]
dl/changed: func [self event] [
    face/set-rows form/field form/current 'members dl/find face/value self 0
]
dl/form: layout [
    heading "Drop-down and list"
    across
    label 9 "Village"  village: drop-down 20 6 key 1 display 2 rows dl/villages on-change dl/changed
    return
    label 9 "Code"     label 8 "" follow village value
    return
    label 9 "Members"  members: list 24 4 display 2
]
```

![05-dropdown-list](shots/05-dropdown-list.png)

- Rows are a block of blocks: `[ [ "APW" "Apia" ] … ]`.
- `drop-down WIDTH VISIBLE-ROWS key K display D rows R`:
  - column K is the stored **value** and column D the label shown;
  - Space or Enter opens it, Up/Down/Home/End move, Escape closes.
- `list WIDTH ROWS display D` is a one-column scrolling list.
- `face/set-rows h rows` replaces the rows, `face/add-rows` appends and `face/row-count` counts.
- Both start empty here: pick a village and the members list fills.

## 10. Table

[`examples/06-table.glon`](examples/06-table.glon)

```glon
tb/rows: reduce [
    reduce [ "M00001" "Kwok Alice"  "Lower Hutt"  "Active" ]
    reduce [ "M00002" "Fong Susan"  "Porirua"     "Active" ]
    ...
]
tb/form: layout [
    heading "Table"
    members: table [ "ID" 8 "Name" 14 "Village" 12 "Status" 9 ] 5 key 1 rows tb/rows
    across
    label "Selected member:"  label 10 "(none)" follow members value
]
```

![06-table](shots/06-table.png)

- `table [ "Title" WIDTH … ] VISIBLE-ROWS key K rows R`: a virtualised table (it handles many rows).
- **Selection** (by click, or Up/Down/Page Up/Page Down/Home/End) fires `on-change`.
- **Values:**
  - `face/index` is the selected position;
  - `face/value` is the selected row's key (column K); `face/set-value` selects by key and `face/set-index` by position;
  - a table without `key` has an index but no value.
- **Columns** resize when you drag the header dividers.
- Sorting and filtering are done by the application: rebuild the rows and call `face/set-rows`.

## 11. Tabs

[`examples/07-tabs.glon`](examples/07-tabs.glon)

```glon
tab/form: layout [
    heading "Tabs"
    pages: tabs [
        "Member"  [ across  label 8 "Name" name: field 24 "Ann Lee"  return  label 8 "" agree: check "I agree to the rules" ]
        "Address" [ across  label 8 "Street" street: field 24  return  label 8 "Town" town: field 16 ]
        "Notes"   [ notes: area 30 4 "Anything else?" ]
    ] stretch
]
```

![07-tabs](shots/07-tabs.png)

Each page is a layout of its own. Values survive switching, and a hidden page is
out of the Tab order. Click a tab, or focus the strip and use Left/Right.

## 12. Images, icons, styles and themes

[`examples/08-buttons-styles.glon`](examples/08-buttons-styles.glon)

```glon
st/form: layout [
    theme light
    style big  button look [ font 18 height 44 ]
    style pill button look [ radius 15 ]
    style go   button look [ background 30 120 60 color 255 255 255 radius 6 border-width 0 ]
    style stop button look [ background 180 40 40 color 255 255 255 radius 6 border-width 0 ]
    style lead label  look [ font 20 bold ]
    style code label  look [ monospace ]
    lead "Buttons and styles"
    across
    button "Plain"  big "Big"  pill "Rounded"  go "Save"  stop "Delete"
    return
    button "Open" icon "view/images/open.png"   button "Save" icon "view/images/save.png"
    button "Disabled" disabled   code "mono 0123"
    return
    image "view/images/landscape.jpg" 220 120
    ...
]
```

![08-buttons-styles](shots/08-buttons-styles.png)

- **Styles:** `style NAME BASE look [ facets ]` defines a new widget word. The facets are:
  - `font N`, `bold`, `monospace`, `height N`, `radius N`;
  - `background R G B`, `color R G B`, `border-width N`.
- **Themes:**
  - `theme light` or `theme dark` (the default) colours a layout or a `form [ ... ]`;
  - it must be the layout's **first** item;
  - styles that set no colour follow the theme.
- **Images:**
  - `image "file" W H` shows a PNG or JPEG scaled into W×H, keeping its aspect ratio;
  - a missing file shows a placeholder saying why;
  - `icon "file"` puts a picture on a button.

## 13. Forms and validation

[`examples/09-forms.glon`](examples/09-forms.glon)

```glon
fm/named?:  func [self v] [ either > s/length v 0 [ none ] [ "Please enter a name." ] ]
fm/agreed?: func [self v] [ either = v 1 [ none ] [ "Please accept the rules." ] ]
fm/save: func [self event] [
    r: form/validate form/current
    either form/valid? r [ fm/saved: form/collect form/current  fm/say "Saved." ] [ fm/say form/first-message r ]
]
fm/postal: func [self event] [
    on: face/value self
    face/set-visible form/field form/current 'po-label on
    face/set-visible form/field form/current 'po-box on
]
fm/form: layout [
    heading "A validated form"
    across
    label 10 "Name"   name: field 24 validate fm/named?
    return
    label 10 ""       postal?: check "Postal address" on-change fm/postal
    return
    po-label: label 10 "PO Box" hidden   po-box: field 10 hidden
    return
    label 10 ""       agree: check "I accept the rules" validate fm/agreed?
    return
    button "Save" on-click fm/save   button "Load" on-click fm/load   button "Clear" on-click fm/clear
    return
    status: label 40 "Fill in the form and press Save."
]
```

![09-forms](shots/09-forms.png)

- **Validators:** `validate FN` names a function of `self value` that answers `none` (valid) or a message string.
- **Checking the form:** `form/validate form` runs every validator. `form/valid? r` and `form/first-message r` read the result.
- **Moving data in and out:** `form/collect` gives all named values as a record, `form/load form record` puts them back and `form/clear` empties the form.
- **Nesting:** `name: form [ ... ]` nests a sub-form whose data is collected under that name; `form/sub` gives its handle.
- **Visibility:** `hidden` widgets keep their place (the gap in the screenshot) until `face/set-visible h 1`. `face/set-enabled h 0|1` greys a widget out or enables it.

## 14. Custom drawing: box and vid

[`examples/10-drawing.glon`](examples/10-drawing.glon)

```glon
dr/form: layout [
    heading "Custom drawing"
    across
    chart: box 260 120 [
        view/draw-rect node 0 0 w h 245 247 250 255
        view/draw-rect node 20 70 40 40 64 125 230 255
        view/draw-rect node 80 40 40 70 30 150 90 255
        view/draw-text node 20 4 13 40 40 40 255 "Members per village"
    ]
    return
    opt: vid 200 24 [ vid/checkbox theme parent x y "A machine VID checkbox" 0 ]
]
```

![10-drawing](shots/10-drawing.png)

- `box W H [ code ]`: `code` is the body of `func [node w h]` and draws with View commands, clipped to the box. It runs again when the box is resized.
  - `view/draw-rect node x y w h r g b a`
  - `view/draw-text node x y size r g b a "text"`
- `vid W H [ code ]` places a machine VID widget directly. `code` is the body of `func [theme parent x y w h]` and answers the widget's state block.

## 15. More windows

[`examples/11-windows.glon`](examples/11-windows.glon) (run with `--windows`)

```glon
win/detail: [
    heading "Member details"
    across
    label 8 "Name"  field 24 "Kwok Alice"
    return
    label 8 "Town"  field 16 "Lower Hutt"
]
win/open: func [self event] [
    intent/open-window-at win/detail 420 160 "Member"
    face/set-text form/field intent/primary 'status "Opened a window."
]
```

![11-windows](shots/11-windows.png)

- `intent/open-window spec` or `intent/open-window-at spec W H "Title"` shows a layout in a new native window. There can be up to 15 extra windows.
- `intent/primary` is the main window's instance and `intent/current` the one an event came from.
- The window words live in an optional library loaded by `--windows`.
- The screenshot shows only the main window. Opening windows on a real desktop has not been verified.

## 16. Hosted components

[`examples/12-component.glon`](examples/12-component.glon)

```glon
hc/form: layout [
    heading "Hosted components"
    across
    label 10 "Mock:"     demo: host "mock" 300 40 "hello" stretch
    return
    label 10 "Missing:"  gone: host "no-such-kind" 300 40 "" stretch
    return
    label 10 "After:"    after: field 20 "still works"
]
```

![12-component](shots/12-component.png)

- `host "KIND" W H "props"` embeds a component that draws its own surface.
  - `mock` is the built-in stand-in on every platform.
  - `x11-edit` and `webkit-view` exist only on Linux X11 builds.
- A missing kind first shows "KIND ..." and then "unavailable: …" once the host reports the failure. The rest of the window keeps working.
- `on-event HANDLER` receives the component's own events (`event/name`, `event/detail`).
- `command TARGET "cmd" ARG` (as an option) or `face/command h "cmd" "arg"` sends it commands.

## 17. Reference

**Handler options** (after a widget): `on-click`, `on-change`, `on-enter`,
`on-focus`, `on-blur`, `on-event`, `validate`, `follow SOURCE value|text`,
`command TARGET CMD [ARG]`.

**face/ words** take a handle from `form/field form 'name`, or `self` in a handler:

| Word | Does |
|---|---|
| `face/value h`, `face/set-value h v` | the value: field text, check 0/1, choice/list/table key |
| `face/text h`, `face/set-text h s` | the shown text, or a choice's label |
| `face/index h`, `face/set-index h n` | position in a choice, list, drop-down or table (1-based) |
| `face/set-rows h rows`, `face/add-rows h rows`, `face/row-count h` | list, drop-down and table rows |
| `face/set-visible h 0/1`, `face/visible h` | show or hide |
| `face/set-enabled h 0/1`, `face/enabled h` | enable or grey out |
| `face/focus h` | move the keyboard focus |
| `face/name h`, `face/form h`, `face/layout h`, `face/alive h` | where the widget lives |
| `face/command h cmd arg` | send a hosted component a command |
| `face/clear h` | empty it |

**form/ words:**

| Word | Does |
|---|---|
| `form/current` | the form being shown |
| `form/field form 'name` | a widget's handle |
| `form/sub form 'name` | a nested form's handle |
| `form/validate form` → `form/valid? r`, `form/first-message r`, `form/messages r` | run the validators |
| `form/collect form`, `form/load form rec`, `form/clear form` | all values as a record, and back |
| `form/names form`, `form/has form 'name`, `form/name form` | inspect a form |

**Your own event loop** (optional, advanced): define
`do-event: [ intent/event current-event current-value  ...  widget/flush ]` to see
every event (`view-build` once the window exists, keys, resizes) before or after
Intent. The appearance gallery (`view/glon/intent_gallery_demo.glon`) uses it to
select rows and focus a field after the first build.

## 18. Rules and known limits

**Rules Intent enforces.** Each breach is a SIN! with a clear id, and the app does
not start:
- `fill-height` only in a down run: `intent/fill-height-needs-a-down-run`.
- `theme` must be the layout's first item: `intent/theme-must-come-first`.
- `choice` needs `[ "Label" "VALUE" … ]` pairs, `host` needs a kind and a size, a table without `key` has no value, and so on.

The launcher prints the id, for example
`sin=intent/theme-must-come-first/31`; the number is the position in the layout.

**Known limits of the current View:**
- No menus, menu bar or keyboard shortcuts. Only Ctrl+A, C, X and V reach the application.
- No modal dialogs. Prompts are panels you show and hide (see `view/glon/membership_app.glon`).
- Text does not wrap. A narrow window cuts content off instead of reflowing it, and a thin scroll bar may appear when content is a few pixels too wide (visible in some screenshots here).
- Validation messages are yours to show (a status label); fields are not marked.
- Field text loses the bottom pixels of descenders (g, y) at 14 pt and above.
- Tables do not grow to fill the window. Hidden widgets leave a gap.
- The clipboard ignores text copied in other applications after View has copied once.
- Linux only for now. Screenshots are from the SDL dummy driver.

**Larger examples in the repository:**
- `view/glon/membership_app.glon`: a complete data application with search, a table, a form, validation, prompts and file save.
- `view/glon/intent_gallery_demo.glon`: every widget in the light and dark themes.
- `view/glon/intent_forms_demo.glon`, `intent_select_demo.glon`, `intent_layout_demo.glon`, `intent4_demo.glon` and `intent_windows_demo.glon`.

Run them with `make -C view members-app`, `gallery-demo`, `forms-demo`,
`select-demo`, `layout-demo`, `intent4-demo` or `windows-demo`.

---

Download: the example programs are in [`examples/`](examples/) (right-click a link to save it) and the screenshot runner is [`run-examples.sh`](run-examples.sh).
