# Narration pilot — What are you drinking?

This directory preserves the complete spoken-teaching pilot for
GL-CANTONESE-SPOKEN-NARRATION-03. It remains preview-only.

```text
Chapter        Narration pilot — spoken teaching
Main unit      Upper-Intermediate Cantonese (main-2)
Unit id        unit-narration-pilot
Lesson id      narration-pilot-01
Cards          30
Narration      data/narration-pilot-01.json
```

The lesson teaches:

1. 我飲緊咖啡。 as a complete sentence.
2. Its components: 我, 飲, 緊, 咖啡.
3. Component repetition and reconstruction.
4. 茶 and 水.
5. Substitution within 我飲緊 ___.
6. 你飲緊咩呀？ and the meaning of 你, 咩 and 呀.
7. The statement/question contrast.
8. English-to-Cantonese recall.
9. Cantonese-to-Cantonese responses.
10. Oral substitution and transformation.
11. A short exchange using 都.
12. Role-play both sides of the exchange.
13. An open-ended personal answer.

Every new word is presented before a recall card tests it. Chinese examples on explanation cards carry Jyutping. English narration contains no Han characters; every spoken Chinese expression is a separate `yue:` segment. The validator rejects Han characters in `en:` segments. The sidecar supplies
audio-only cues, exact/model answer labels and explicit goals. English
narration uses `en-NZ-MollyNeural`; Cantonese uses `zh-HK-WanLungNeural`.

The sidecar includes a `bundleHash`; the runtime ignores it after a lesson
edit rather than playing mismatched narration.
