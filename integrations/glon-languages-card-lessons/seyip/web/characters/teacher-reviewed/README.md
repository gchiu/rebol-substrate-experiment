# Teacher-reviewed character data

Character exploration only accepts stroke geometry from a verified dataset or a
teacher-reviewed contribution with an explicit provenance/licence. It never
accepts LLM-invented geometry or historical etymology.

To fill a missing character (current gaps: 㗎 佢 冇 咗 哋 啲 喺 嗰 嚟), add a
JSON object matching `web/characters/data/<codepoint>.json` and record:

- `char`, `codepoint`, `strokeData: true`, `strokes`, `medians`;
- `strokeCount`, `radical`;
- `decomposition` and `etymology` only if directly documented by the cited
  source (otherwise omit, do not infer);
- `sources` with dataset URL/version, `license`, and
  `reviewStatus: "teacher-reviewed"`;
- optional `mnemonic` only for a clearly labelled teaching aid, never as
  historical origin.

The teacher should compare the animated sequence with the regional convention
used by the curriculum before approving it. Place the reviewed file under
`web/characters/data/` via the normal content/release review process; do not
edit frozen S1 or generate geometry from an LLM.
