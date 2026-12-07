# Glon Languages lesson player — frozen baseline

Date: 2026-12-07
Build: **`20261207-presentation3`**
Repository commit: **`e708b6a`** (`fix(fsi-01): correct settings width and
character-panel scrolling`)

Status: accepted as the frozen lesson-player baseline after independent
verification of the staged student interface at 1280×800 and 390×844.

This baseline includes:

- the ordered-card interpreter (`card-engine.glon`) and the existing
  `emit-min.glon` / `progressive-engine.glon` libraries;
- all presentation corrections from the first, second and third passes;
- the repaired CantoFont subset and annotated/natural sizing;
- the clean curriculum. At the player freeze it contained only **Hello and
  goodbye** (`fsi-01-day-01`); content update GL-CANTONESE-CONTENT-02 adds
  `fsi-01-day-02` “My surname” immediately after it; content update
  GL-CANTONESE-CONTENT-03 adds `fsi-01-day-03` through `fsi-01-day-06`. The
  player baseline is unchanged by these content-only updates;
- cloud accounts and SRS integration as deployed to production.

## Authoring contract

A future lesson is installed by supplying data only:

1. a `.glon` file containing `lesson-title`, `lesson-objective` and a
   `cards: reduce [ ... ]` block using the seven instructions;
2. a curriculum entry pointing at the bundle;
3. lexicon entries for any new words/characters;
4. audio resources and manifest entries for every explicitly referenced
   audio ID.

No application, interpreter or presentation code changes are required. The
complete instruction reference is
`integrations/glon-languages-card-lessons/AUTHORING.md`.

## Preserved baseline files

```text
integrations/glon-languages-card-lessons/AUTHORING.md
integrations/glon-languages-card-lessons/card-engine.glon
integrations/glon-languages-card-lessons/lessons/fsi-01-day-01.glon
integrations/glon-languages-card-lessons/curriculum/clean-curriculum.json
integrations/glon-languages-card-lessons/patches/presentation-*.patch
integrations/glon-languages-card-lessons/patches/fix2-*.patch
integrations/glon-languages-card-lessons/patches/fix3-*.patch
integrations/glon-languages-card-lessons/tools/subset-canto-font.py
```

The clean curriculum is byte-identical to the staged
`web/student/curriculum.json`. After GL-CANTONESE-CONTENT-02 it contains:
`unit-greetings` → `fsi-01-day-01` “Hello and goodbye”, followed by
`fsi-01-day-02` “My surname” through `fsi-01-day-06` “Your first conversation”
after GL-CANTONESE-CONTENT-03.
