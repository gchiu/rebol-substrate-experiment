# Content audit — full card ledger (2026-12-07)

Every authored card in the 12 active lessons. `Jyutping` is read from the real production player after any reveal. `Lexical` is the literal card result: `ok` means the target resolved to a lexicon word; `missing` means the player had to construct a synthetic `w:<surface>` reference. `Required audio` shows the value the player actually renders; `n/a` means that card kind has no audio control by design.

| Lesson | Slide | Kind | Target | Jyutping | Lexical | Required audio | Status |
|---|---:|---|---|---|---|---|---|
| **fsi-01-day-01** | | | | | | | |
| fsi-01-day-01 | 1 | introduce | 你 | nei5 | ok | `word-nei5` → `word-nei5` | PASS: ok |
| fsi-01-day-01 | 2 | introduce | 好 | hou2 | ok | `word-hou2` → `word-hou2` | PASS: ok |
| fsi-01-day-01 | 3 | introduce | 你好 | nei5 hou2 | ok | `fsi-01-01-1` → `fsi-01-01-1` | PASS: ok |
| fsi-01-day-01 | 4 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-01 | 5 | listen | 你好 | nei5 hou2 | ok | `fsi-01-01-1` → `fsi-01-01-1` | PASS: ok |
| fsi-01-day-01 | 6 | recall | 你好 | nei5 hou2 | ok | `word-nei5` → `word-nei5` | FAIL: wrong answer audio: `word-nei5` (“你”) instead of full target |
| fsi-01-day-01 | 7 | introduce | 早晨 | zou2 san4 | ok | `canto-first-greeting-1` → `canto-first-greeting-1` | PASS: ok |
| fsi-01-day-01 | 8 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-01 | 9 | listen | 早晨 | zou2 san4 | ok | `canto-first-greeting-1` → `canto-first-greeting-1` | PASS: ok |
| fsi-01-day-01 | 10 | recall | 早晨 | zou2 san4 | ok | `canto-first-greeting-1` → `canto-first-greeting-1` | PASS: ok |
| fsi-01-day-01 | 11 | introduce | 再見 | zoi3 gin3 | ok | `fsi-01-01-p3` → `fsi-01-01-p3` | PASS: ok |
| fsi-01-day-01 | 12 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-01 | 13 | listen | 再見 | zoi3 gin3 | ok | `fsi-01-01-p3` → `fsi-01-01-p3` | PASS: ok |
| fsi-01-day-01 | 14 | character | 你好 | nei5 hou2 | ok | n/a | PASS: ok |
| fsi-01-day-01 | 15 | character | 早晨 | zou2 san4 | ok | n/a | PASS: ok |
| fsi-01-day-01 | 16 | character | 再見 | zoi3 gin3 | ok | n/a | PASS: ok |
| fsi-01-day-01 | 17 | listen | 早晨 | zou2 san4 | ok | `canto-first-greeting-1` → `canto-first-greeting-1` | PASS: ok |
| fsi-01-day-01 | 18 | recall | 早晨 | zou2 san4 | ok | `canto-first-greeting-1` → `canto-first-greeting-1` | PASS: ok |
| fsi-01-day-01 | 19 | recall | 你好 | nei5 hou2 | ok | `word-nei5` → `word-nei5` | FAIL: wrong answer audio: `word-nei5` (“你”) instead of full target |
| fsi-01-day-01 | 20 | recall | 再見 | zoi3 gin3 | ok | `fsi-01-01-p3` → `fsi-01-01-p3` | PASS: ok |
| fsi-01-day-01 | 21 | explain |  | — | ok | n/a | PASS: ok |
| **fsi-01-day-02** | | | | | | | |
| fsi-01-day-02 | 1 | recall | 你好 | nei5 hou2 | ok | `fsi-01-01-1` → `fsi-01-01-1` | PASS: ok |
| fsi-01-day-02 | 2 | introduce | 我 | ngo5 | ok | `word-ngo5` → `word-ngo5` | PASS: ok |
| fsi-01-day-02 | 3 | listen | 我 | ngo5 | ok | `word-ngo5` → `word-ngo5` | PASS: ok |
| fsi-01-day-02 | 4 | recall | 我 | ngo5 | ok | `word-ngo5` → `word-ngo5` | PASS: ok |
| fsi-01-day-02 | 5 | introduce | 姓 | sing3 | ok | `word-sing3` → `word-sing3` | PASS: ok |
| fsi-01-day-02 | 6 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-02 | 7 | introduce | 陳 | can4 | ok | `word-can4` → `word-can4` | PASS: ok |
| fsi-01-day-02 | 8 | introduce | 黃 | wong4 | ok | `word-wong4` → `word-wong4` | PASS: ok |
| fsi-01-day-02 | 9 | introduce | 趙 | ziu6 | ok | `word-ziu6` → `word-ziu6` | PASS: ok |
| fsi-01-day-02 | 10 | introduce | 我姓陳。 | — | missing | `fsi-01-02-p1` → `fsi-01-02-p1` | FAIL: no Jyutping |
| fsi-01-day-02 | 11 | listen | 我姓陳。 | — | missing | `fsi-01-02-p1` → `fsi-01-02-p1` | FAIL: no Jyutping |
| fsi-01-day-02 | 12 | build | 我姓陳。 | ngo5 sing3 can4 | ok | n/a | PASS: ok |
| fsi-01-day-02 | 13 | recall | 我姓陳。 | — | missing | `word-ngo5` → `word-ngo5` | FAIL: no Jyutping, wrong answer audio: `word-ngo5` (“我”) instead of full target |
| fsi-01-day-02 | 14 | introduce | 我姓黃。 | — | missing | `fsi-01-02-p2` → `fsi-01-02-p2` | FAIL: no Jyutping |
| fsi-01-day-02 | 15 | build | 我姓黃。 | ngo5 sing3 wong4 | ok | n/a | PASS: ok |
| fsi-01-day-02 | 16 | introduce | 我姓趙。 | — | missing | `我姓趙。` → `我姓趙。` | FAIL: no Jyutping |
| fsi-01-day-02 | 17 | build | 我姓趙。 | ngo5 sing3 ziu6 | ok | n/a | PASS: ok |
| fsi-01-day-02 | 18 | character | 我 | ngo5 | ok | n/a | PASS: ok |
| fsi-01-day-02 | 19 | character | 姓 | sing3 | ok | n/a | PASS: ok |
| fsi-01-day-02 | 20 | recall | 我姓黃。 | — | missing | `word-ngo5` → `word-ngo5` | FAIL: no Jyutping, wrong answer audio: `word-ngo5` (“我”) instead of full target |
| fsi-01-day-02 | 21 | recall | 我姓趙 | — | missing | `word-ngo5` → `word-ngo5` | FAIL: no Jyutping, wrong answer audio: `word-ngo5` (“我”) instead of full target |
| fsi-01-day-02 | 22 | recall | 我姓陳。 | — | missing | `word-ngo5` → `word-ngo5` | FAIL: no Jyutping, wrong answer audio: `word-ngo5` (“我”) instead of full target |
| fsi-01-day-02 | 23 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-02 | 24 | recall | 早晨 | zou2 san4 | ok | `canto-first-greeting-1` → `canto-first-greeting-1` | PASS: ok |
| fsi-01-day-02 | 25 | recall | 我姓陳。 | — | missing | `word-ngo5` → `word-ngo5` | FAIL: no Jyutping, wrong answer audio: `word-ngo5` (“我”) instead of full target |
| fsi-01-day-02 | 26 | recall | 再見 | zoi3 gin3 | ok | `fsi-01-01-p3` → `fsi-01-01-p3` | PASS: ok |
| **fsi-01-day-03** | | | | | | | |
| fsi-01-day-03 | 1 | recall | 早晨 | zou2 san4 | ok | `canto-first-greeting-1` → `canto-first-greeting-1` | PASS: ok |
| fsi-01-day-03 | 2 | recall | 我姓陳。 | — | missing | `fsi-01-02-p1` → `fsi-01-02-p1` | FAIL: no Jyutping |
| fsi-01-day-03 | 3 | introduce | 先生 | sin1 saang1 | ok | `先生` → `先生` | PASS: ok |
| fsi-01-day-03 | 4 | listen | 先生 | sin1 saang1 | ok | `先生` → `先生` | PASS: ok |
| fsi-01-day-03 | 5 | introduce | 陳先生 | can4 sin1 saang1 | ok | `陳先生` → `陳先生` | PASS: ok |
| fsi-01-day-03 | 6 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-03 | 7 | recall | 陳先生 | can4 sin1 saang1 | ok | `word-cm-120` → `word-cm-120` | FAIL: wrong answer audio: `word-cm-120` (“先生”) instead of full target |
| fsi-01-day-03 | 8 | introduce | 黃先生 | wong4 sin1 saang1 | ok | `黃先生` → `黃先生` | PASS: ok |
| fsi-01-day-03 | 9 | recall | 黃先生 | wong4 sin1 saang1 | ok | `word-cm-120` → `word-cm-120` | FAIL: wrong answer audio: `word-cm-120` (“先生”) instead of full target |
| fsi-01-day-03 | 10 | introduce | 小姐 | siu2 ze2 | ok | `小姐` → `小姐` | PASS: ok |
| fsi-01-day-03 | 11 | listen | 小姐 | siu2 ze2 | ok | `小姐` → `小姐` | PASS: ok |
| fsi-01-day-03 | 12 | introduce | 陳小姐 | can4 siu2 ze2 | ok | `陳小姐` → `陳小姐` | PASS: ok |
| fsi-01-day-03 | 13 | recall | 陳小姐 | can4 siu2 ze2 | ok | `word-siu2-ze2` → `word-siu2-ze2` | FAIL: wrong answer audio: `word-siu2-ze2` (“小姐”) instead of full target |
| fsi-01-day-03 | 14 | introduce | 太太 | taai3 taai2 | ok | `太太` → `太太` | PASS: ok |
| fsi-01-day-03 | 15 | introduce | 李 | lei5 | ok | `李` → `李` | PASS: ok |
| fsi-01-day-03 | 16 | introduce | 李太 | lei5 taai3 | ok | `李太` → `李太` | PASS: ok |
| fsi-01-day-03 | 17 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-03 | 18 | listen | 李太 | lei5 taai3 | ok | `李太` → `李太` | PASS: ok |
| fsi-01-day-03 | 19 | recall | 李太 | lei5 taai3 | ok | `word-lei5` → `word-lei5` | FAIL: wrong answer audio: `word-lei5` (“李”) instead of full target |
| fsi-01-day-03 | 20 | recall | 陳先生 | can4 sin1 saang1 | ok | `word-cm-120` → `word-cm-120` | FAIL: wrong answer audio: `word-cm-120` (“先生”) instead of full target |
| fsi-01-day-03 | 21 | recall | 陳小姐 | can4 siu2 ze2 | ok | `word-siu2-ze2` → `word-siu2-ze2` | FAIL: wrong answer audio: `word-siu2-ze2` (“小姐”) instead of full target |
| fsi-01-day-03 | 22 | introduce | 陳先生，你好。 | — | missing | `陳先生，你好。` → `陳先生，你好。` | FAIL: no Jyutping |
| fsi-01-day-03 | 23 | listen | 陳先生，你好。 | — | missing | `陳先生，你好。` → `陳先生，你好。` | FAIL: no Jyutping |
| fsi-01-day-03 | 24 | recall | 陳先生，你好。 | — | missing | `word-cm-120` → `word-cm-120` | FAIL: no Jyutping, wrong answer audio: `word-cm-120` (“先生”) instead of full target |
| fsi-01-day-03 | 25 | introduce | 李太，早晨。 | — | missing | `李太，早晨。` → `李太，早晨。` | FAIL: no Jyutping |
| fsi-01-day-03 | 26 | recall | 李太，早晨。 | — | missing | `canto-first-greeting-1` → `canto-first-greeting-1` | FAIL: no Jyutping, wrong answer audio: `canto-first-greeting-1` (“早晨”) instead of full target |
| fsi-01-day-03 | 27 | explain |  | — | ok | n/a | PASS: ok |
| **fsi-01-day-04** | | | | | | | |
| fsi-01-day-04 | 1 | recall | 我姓黃。 | — | missing | `fsi-01-02-p2` → `fsi-01-02-p2` | FAIL: no Jyutping |
| fsi-01-day-04 | 2 | recall | 陳小姐 | can4 siu2 ze2 | ok | `word-can4-siu2-ze2` → `word-can4-siu2-ze2` | PASS: ok |
| fsi-01-day-04 | 3 | introduce | 係 | hai6 | ok | `係` → `係` | PASS: ok |
| fsi-01-day-04 | 4 | listen | 係 | hai6 | ok | `係` → `係` | PASS: ok |
| fsi-01-day-04 | 5 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-04 | 6 | introduce | 我係陳小姐。 | — | missing | `fsi-01-04-p4` → `fsi-01-04-p4` | FAIL: no Jyutping |
| fsi-01-day-04 | 7 | listen | 我係陳小姐。 | — | missing | `fsi-01-04-p4` → `fsi-01-04-p4` | FAIL: no Jyutping |
| fsi-01-day-04 | 8 | build | 我係陳小姐。 | ngo5 hai6 can4 siu2 ze2 | ok | n/a | PASS: ok |
| fsi-01-day-04 | 9 | recall | 我係陳小姐。 | — | missing | `word-can4-siu2-ze2` → `word-can4-siu2-ze2` | FAIL: no Jyutping, wrong answer audio: `word-can4-siu2-ze2` (“陳小姐”) instead of full target |
| fsi-01-day-04 | 10 | introduce | 我係黃先生。 | — | missing | `我係黃先生。` → `我係黃先生。` | FAIL: no Jyutping |
| fsi-01-day-04 | 11 | recall | 我係黃先生。 | — | missing | `word-hai6` → `word-hai6` | FAIL: no Jyutping, wrong answer audio: `word-hai6` (“係”) instead of full target |
| fsi-01-day-04 | 12 | introduce | 唔 | m4 | ok | `唔` → `唔` | PASS: ok |
| fsi-01-day-04 | 13 | listen | 唔 | m4 | ok | `唔` → `唔` | PASS: ok |
| fsi-01-day-04 | 14 | introduce | 唔係 | m4 hai6 | ok | `唔係` → `唔係` | PASS: ok |
| fsi-01-day-04 | 15 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-04 | 16 | introduce | 我唔係李太。 | — | missing | `我唔係李太。` → `我唔係李太。` | FAIL: no Jyutping |
| fsi-01-day-04 | 17 | listen | 我唔係李太。 | — | missing | `我唔係李太。` → `我唔係李太。` | FAIL: no Jyutping |
| fsi-01-day-04 | 18 | build | 我唔係李太。 | ngo5 m4 hai6 lei5 taai3 | ok | n/a | PASS: ok |
| fsi-01-day-04 | 19 | recall | 我唔係李太。 | — | missing | `word-hai6` → `word-hai6` | FAIL: no Jyutping, wrong answer audio: `word-hai6` (“係”) instead of full target |
| fsi-01-day-04 | 20 | introduce | 我唔係陳先生。 | — | missing | `我唔係陳先生。` → `我唔係陳先生。` | FAIL: no Jyutping |
| fsi-01-day-04 | 21 | recall | 我唔係陳先生。 | — | missing | `word-hai6` → `word-hai6` | FAIL: no Jyutping, wrong answer audio: `word-hai6` (“係”) instead of full target |
| fsi-01-day-04 | 22 | introduce | 我唔係李太，我姓陳。 | — | missing | `fsi-01-04-p1` → `fsi-01-04-p1` | FAIL: no Jyutping |
| fsi-01-day-04 | 23 | listen | 我唔係李太，我姓陳。 | — | missing | `fsi-01-04-p1` → `fsi-01-04-p1` | FAIL: no Jyutping |
| fsi-01-day-04 | 24 | recall | 我唔係李太，我姓陳。 | — | missing | `word-hai6` → `word-hai6` | FAIL: no Jyutping, wrong answer audio: `word-hai6` (“係”) instead of full target |
| fsi-01-day-04 | 25 | character | 係 | hai6 | ok | n/a | PASS: ok |
| fsi-01-day-04 | 26 | character | 唔 | m4 | ok | n/a | PASS: ok |
| fsi-01-day-04 | 27 | explain |  | — | ok | n/a | PASS: ok |
| **fsi-01-day-05** | | | | | | | |
| fsi-01-day-05 | 1 | recall | 你好 | nei5 hou2 | ok | `fsi-01-01-1` → `fsi-01-01-1` | PASS: ok |
| fsi-01-day-05 | 2 | recall | 我唔係李太。 | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-01-day-05 | 3 | introduce | 對唔住 | deoi3 m4 zyu6 | ok | `對唔住` → `對唔住` | PASS: ok |
| fsi-01-day-05 | 4 | listen | 對唔住 | deoi3 m4 zyu6 | ok | `對唔住` → `對唔住` | PASS: ok |
| fsi-01-day-05 | 5 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-05 | 6 | recall | 對唔住 | deoi3 m4 zyu6 | ok | `word-deoi3-m4-zyu6` → `word-deoi3-m4-zyu6` | PASS: ok |
| fsi-01-day-05 | 7 | introduce | 唔緊要 | m4 gan2 jiu3 | ok | `唔緊要` → `唔緊要` | PASS: ok |
| fsi-01-day-05 | 8 | listen | 唔緊要 | m4 gan2 jiu3 | ok | `唔緊要` → `唔緊要` | PASS: ok |
| fsi-01-day-05 | 9 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-05 | 10 | recall | 唔緊要 | m4 gan2 jiu3 | ok | `word-m4-gan2-jiu3` → `word-m4-gan2-jiu3` | PASS: ok |
| fsi-01-day-05 | 11 | introduce | 對唔住，我唔係李太。 | — | missing | `fsi-01-05-p3` → `fsi-01-05-p3` | FAIL: no Jyutping |
| fsi-01-day-05 | 12 | listen | 對唔住，我唔係李太。 | — | missing | `fsi-01-05-p3` → `fsi-01-05-p3` | FAIL: no Jyutping |
| fsi-01-day-05 | 13 | recall | 對唔住，我唔係李太。 | — | missing | `word-deoi3-m4-zyu6` → `word-deoi3-m4-zyu6` | FAIL: no Jyutping, wrong answer audio: `word-deoi3-m4-zyu6` (“對唔住”) instead of full target |
| fsi-01-day-05 | 14 | introduce | 對唔住，陳先生。 | — | missing | `對唔住，陳先生。` → `對唔住，陳先生。` | FAIL: no Jyutping |
| fsi-01-day-05 | 15 | recall | 對唔住，陳先生。 | — | missing | `word-deoi3-m4-zyu6` → `word-deoi3-m4-zyu6` | FAIL: no Jyutping, wrong answer audio: `word-deoi3-m4-zyu6` (“對唔住”) instead of full target |
| fsi-01-day-05 | 16 | recall | 唔緊要 | m4 gan2 jiu3 | ok | `word-m4-gan2-jiu3` → `word-m4-gan2-jiu3` | PASS: ok |
| fsi-01-day-05 | 17 | listen | 對唔住 | deoi3 m4 zyu6 | ok | `對唔住` → `對唔住` | PASS: ok |
| fsi-01-day-05 | 18 | listen | 唔緊要 | m4 gan2 jiu3 | ok | `唔緊要` → `唔緊要` | PASS: ok |
| fsi-01-day-05 | 19 | recall | 對唔住 | deoi3 m4 zyu6 | ok | `word-deoi3-m4-zyu6` → `word-deoi3-m4-zyu6` | PASS: ok |
| fsi-01-day-05 | 20 | recall | 唔緊要 | m4 gan2 jiu3 | ok | `word-m4-gan2-jiu3` → `word-m4-gan2-jiu3` | PASS: ok |
| fsi-01-day-05 | 21 | explain |  | — | ok | n/a | PASS: ok |
| **fsi-01-day-06** | | | | | | | |
| fsi-01-day-06 | 1 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-06 | 2 | recall | 早晨 | zou2 san4 | ok | `canto-first-greeting-1` → `canto-first-greeting-1` | PASS: ok |
| fsi-01-day-06 | 3 | recall | 陳先生，你好。 | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-01-day-06 | 4 | recall | 我係黃先生。 | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-01-day-06 | 5 | recall | 我姓陳。 | — | missing | `fsi-01-02-p1` → `fsi-01-02-p1` | FAIL: no Jyutping |
| fsi-01-day-06 | 6 | recall | 陳小姐 | can4 siu2 ze2 | ok | `word-can4-siu2-ze2` → `word-can4-siu2-ze2` | PASS: ok |
| fsi-01-day-06 | 7 | recall | 李太 | lei5 taai3 | ok | `word-lei5-taai3` → `word-lei5-taai3` | PASS: ok |
| fsi-01-day-06 | 8 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-06 | 9 | listen | 李太，早晨。 | — | missing | `李太，早晨。` → `李太，早晨。` | FAIL: no Jyutping |
| fsi-01-day-06 | 10 | recall | 我唔係李太。 | — | missing | `word-lei5-taai3` → `word-lei5-taai3` | FAIL: no Jyutping, wrong answer audio: `word-lei5-taai3` (“李太”) instead of full target |
| fsi-01-day-06 | 11 | recall | 我係陳小姐。 | — | missing | `word-can4-siu2-ze2` → `word-can4-siu2-ze2` | FAIL: no Jyutping, wrong answer audio: `word-can4-siu2-ze2` (“陳小姐”) instead of full target |
| fsi-01-day-06 | 12 | recall | 對唔住 | deoi3 m4 zyu6 | ok | `word-deoi3-m4-zyu6` → `word-deoi3-m4-zyu6` | PASS: ok |
| fsi-01-day-06 | 13 | recall | 唔緊要 | m4 gan2 jiu3 | ok | `word-m4-gan2-jiu3` → `word-m4-gan2-jiu3` | PASS: ok |
| fsi-01-day-06 | 14 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-06 | 15 | listen | 李太，早晨。 | — | missing | `李太，早晨。` → `李太，早晨。` | FAIL: no Jyutping |
| fsi-01-day-06 | 16 | listen | 我唔係李太。 | — | missing | `我唔係李太。` → `我唔係李太。` | FAIL: no Jyutping |
| fsi-01-day-06 | 17 | listen | 我係陳小姐。 | — | missing | `fsi-01-04-p4` → `fsi-01-04-p4` | FAIL: no Jyutping |
| fsi-01-day-06 | 18 | listen | 對唔住 | deoi3 m4 zyu6 | ok | `對唔住` → `對唔住` | PASS: ok |
| fsi-01-day-06 | 19 | listen | 唔緊要 | m4 gan2 jiu3 | ok | `唔緊要` → `唔緊要` | PASS: ok |
| fsi-01-day-06 | 20 | listen | 再見 | zoi3 gin3 | ok | `fsi-01-01-p3` → `fsi-01-01-p3` | PASS: ok |
| fsi-01-day-06 | 21 | explain |  | — | ok | n/a | PASS: ok |
| fsi-01-day-06 | 22 | recall | 早晨 | zou2 san4 | ok | `canto-first-greeting-1` → `canto-first-greeting-1` | PASS: ok |
| fsi-01-day-06 | 23 | recall | 我姓趙。 | — | missing | `fsi-01-02-p3` → `fsi-01-02-p3` | FAIL: no Jyutping |
| fsi-01-day-06 | 24 | recall | 對唔住 | deoi3 m4 zyu6 | ok | `word-deoi3-m4-zyu6` → `word-deoi3-m4-zyu6` | PASS: ok |
| fsi-01-day-06 | 25 | recall | 唔緊要 | m4 gan2 jiu3 | ok | `word-m4-gan2-jiu3` → `word-m4-gan2-jiu3` | PASS: ok |
| fsi-01-day-06 | 26 | recall | 再見 | zoi3 gin3 | ok | `fsi-01-01-p3` → `fsi-01-01-p3` | PASS: ok |
| fsi-01-day-06 | 27 | explain |  | — | ok | n/a | PASS: ok |
| **fsi-02-day-01** | | | | | | | |
| fsi-02-day-01 | 1 | recall | 你好 | nei5 hou2 | ok | `fsi-01-01-1` → `fsi-01-01-1` | PASS: ok |
| fsi-02-day-01 | 2 | recall | 我姓陳。 | — | missing | `fsi-01-02-p1` → `fsi-01-02-p1` | FAIL: no Jyutping |
| fsi-02-day-01 | 3 | recall | 我姓黃。 | — | missing | `fsi-01-02-p2` → `fsi-01-02-p2` | FAIL: no Jyutping |
| fsi-02-day-01 | 4 | introduce | 咩 | me1 | ok | `咩` → `咩` | PASS: ok |
| fsi-02-day-01 | 5 | introduce | 呀 | aa3 | ok | `呀` → `呀` | PASS: ok |
| fsi-02-day-01 | 6 | explain |  | — | ok | n/a | PASS: ok |
| fsi-02-day-01 | 7 | introduce | 你姓咩呀？ | — | missing | `你姓咩呀？` → `你姓咩呀？` | FAIL: no Jyutping |
| fsi-02-day-01 | 8 | listen | 你姓咩呀？ | — | missing | `你姓咩呀？` → `你姓咩呀？` | FAIL: no Jyutping |
| fsi-02-day-01 | 9 | build | 你姓咩呀？ | nei5 sing3 me1 aa3 | ok | n/a | PASS: ok |
| fsi-02-day-01 | 10 | recall | 你姓咩呀？ | — | missing | `word-cm-51` → `word-cm-51` | FAIL: no Jyutping, wrong answer audio: `word-cm-51` (“咩”) instead of full target |
| fsi-02-day-01 | 11 | explain |  | — | ok | n/a | PASS: ok |
| fsi-02-day-01 | 12 | listen | 你姓咩呀？ | — | missing | `你姓咩呀？` → `你姓咩呀？` | FAIL: no Jyutping |
| fsi-02-day-01 | 13 | recall | 我姓趙。 | — | missing | `word-sing3` → `word-sing3` | FAIL: no Jyutping, wrong answer audio: `word-sing3` (“姓”) instead of full target |
| fsi-02-day-01 | 14 | recall | 你姓咩呀？ | — | missing | `word-cm-51` → `word-cm-51` | FAIL: no Jyutping, wrong answer audio: `word-cm-51` (“咩”) instead of full target |
| fsi-02-day-01 | 15 | recall | 我姓陳。 | — | missing | `fsi-01-02-p1` → `fsi-01-02-p1` | FAIL: no Jyutping |
| fsi-02-day-01 | 16 | character | 姓 | sing3 | ok | n/a | PASS: ok |
| fsi-02-day-01 | 17 | recall | 你姓咩呀？ | — | missing | `word-cm-51` → `word-cm-51` | FAIL: no Jyutping, wrong answer audio: `word-cm-51` (“咩”) instead of full target |
| fsi-02-day-01 | 18 | explain |  | — | ok | n/a | PASS: ok |
| **fsi-02-day-02** | | | | | | | |
| fsi-02-day-02 | 1 | recall | 你姓咩呀？ | — | missing | `word-nei5` → `word-nei5` | FAIL: no Jyutping, wrong answer audio: `word-nei5` (“你”) instead of full target |
| fsi-02-day-02 | 2 | introduce | 叫 | giu3 | ok | `叫` → `叫` | PASS: ok |
| fsi-02-day-02 | 3 | listen | 叫 | giu3 | ok | `叫` → `叫` | PASS: ok |
| fsi-02-day-02 | 4 | introduce | 名 | meng2 | ok | `名` → `名` | PASS: ok |
| fsi-02-day-02 | 5 | listen | 名 | meng2 | ok | `名` → `名` | PASS: ok |
| fsi-02-day-02 | 6 | introduce | 咩名 | me1 meng2 | ok | `咩名` → `咩名` | PASS: ok |
| fsi-02-day-02 | 7 | explain |  | — | ok | n/a | PASS: ok |
| fsi-02-day-02 | 8 | introduce | 你叫咩名呀？ | — | missing | `你叫咩名呀？` → `你叫咩名呀？` | FAIL: no Jyutping |
| fsi-02-day-02 | 9 | listen | 你叫咩名呀？ | — | missing | `你叫咩名呀？` → `你叫咩名呀？` | FAIL: no Jyutping |
| fsi-02-day-02 | 10 | build | 你叫咩名呀？ | nei5 giu3 me1 meng2 aa3 | ok | n/a | PASS: ok |
| fsi-02-day-02 | 11 | recall | 你叫咩名呀？ | — | missing | `word-cm-111` → `word-cm-111` | FAIL: no Jyutping, wrong answer audio: `word-cm-111` (“叫”) instead of full target |
| fsi-02-day-02 | 12 | introduce | 小明 | siu2 ming4 | ok | `小明` → `小明` | PASS: ok |
| fsi-02-day-02 | 13 | introduce | 我叫小明。 | — | missing | `我叫小明。` → `我叫小明。` | FAIL: no Jyutping |
| fsi-02-day-02 | 14 | listen | 我叫小明。 | — | missing | `我叫小明。` → `我叫小明。` | FAIL: no Jyutping |
| fsi-02-day-02 | 15 | build | 我叫小明。 | ngo5 giu3 siu2 ming4 | ok | n/a | PASS: ok |
| fsi-02-day-02 | 16 | recall | 我叫小明。 | — | missing | `word-cm-111` → `word-cm-111` | FAIL: no Jyutping, wrong answer audio: `word-cm-111` (“叫”) instead of full target |
| fsi-02-day-02 | 17 | explain |  | — | ok | n/a | PASS: ok |
| fsi-02-day-02 | 18 | recall | 我姓陳。 | — | missing | `word-ngo5` → `word-ngo5` | FAIL: no Jyutping, wrong answer audio: `word-ngo5` (“我”) instead of full target |
| fsi-02-day-02 | 19 | recall | 我叫小明。 | — | missing | `word-cm-111` → `word-cm-111` | FAIL: no Jyutping, wrong answer audio: `word-cm-111` (“叫”) instead of full target |
| fsi-02-day-02 | 20 | recall | 你姓咩呀？ | — | missing | `word-nei5` → `word-nei5` | FAIL: no Jyutping, wrong answer audio: `word-nei5` (“你”) instead of full target |
| fsi-02-day-02 | 21 | recall | 你叫咩名呀？ | — | missing | `word-cm-111` → `word-cm-111` | FAIL: no Jyutping, wrong answer audio: `word-cm-111` (“叫”) instead of full target |
| fsi-02-day-02 | 22 | character | 叫 | giu3 | ok | n/a | PASS: ok |
| fsi-02-day-02 | 23 | character | 名 | meng2 | ok | n/a | PASS: ok |
| fsi-02-day-02 | 24 | explain |  | — | ok | n/a | PASS: ok |
| **fsi-02-day-03** | | | | | | | |
| fsi-02-day-03 | 1 | recall | 你叫咩名呀？ | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-03 | 2 | recall | 我叫小明。 | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-03 | 3 | introduce | 佢 | keoi5 | ok | `佢` → `佢` | PASS: ok |
| fsi-02-day-03 | 4 | listen | 佢 | keoi5 | ok | `佢` → `佢` | PASS: ok |
| fsi-02-day-03 | 5 | explain |  | — | ok | n/a | PASS: ok |
| fsi-02-day-03 | 6 | recall | 佢 | keoi5 | ok | `word-cm-104` → `word-cm-104` | PASS: ok |
| fsi-02-day-03 | 7 | introduce | 佢姓陳。 | — | missing | `佢姓陳。` → `佢姓陳。` | FAIL: no Jyutping |
| fsi-02-day-03 | 8 | listen | 佢姓陳。 | — | missing | `佢姓陳。` → `佢姓陳。` | FAIL: no Jyutping |
| fsi-02-day-03 | 9 | build | 佢姓陳。 | keoi5 sing3 can4 | ok | n/a | PASS: ok |
| fsi-02-day-03 | 10 | recall | 佢姓陳。 | — | missing | `word-cm-104` → `word-cm-104` | FAIL: no Jyutping, wrong answer audio: `word-cm-104` (“佢”) instead of full target |
| fsi-02-day-03 | 11 | introduce | 佢叫小明。 | — | missing | `佢叫小明。` → `佢叫小明。` | FAIL: no Jyutping |
| fsi-02-day-03 | 12 | listen | 佢叫小明。 | — | missing | `佢叫小明。` → `佢叫小明。` | FAIL: no Jyutping |
| fsi-02-day-03 | 13 | recall | 佢叫小明。 | — | missing | `word-cm-104` → `word-cm-104` | FAIL: no Jyutping, wrong answer audio: `word-cm-104` (“佢”) instead of full target |
| fsi-02-day-03 | 14 | introduce | 佢係黃先生。 | — | missing | `佢係黃先生。` → `佢係黃先生。` | FAIL: no Jyutping |
| fsi-02-day-03 | 15 | listen | 佢係黃先生。 | — | missing | `佢係黃先生。` → `佢係黃先生。` | FAIL: no Jyutping |
| fsi-02-day-03 | 16 | recall | 佢係黃先生。 | — | missing | `word-cm-104` → `word-cm-104` | FAIL: no Jyutping, wrong answer audio: `word-cm-104` (“佢”) instead of full target |
| fsi-02-day-03 | 17 | introduce | 佢叫咩名呀？ | — | missing | `佢叫咩名呀？` → `佢叫咩名呀？` | FAIL: no Jyutping |
| fsi-02-day-03 | 18 | recall | 佢叫咩名呀？ | — | missing | `word-cm-104` → `word-cm-104` | FAIL: no Jyutping, wrong answer audio: `word-cm-104` (“佢”) instead of full target |
| fsi-02-day-03 | 19 | explain |  | — | ok | n/a | PASS: ok |
| fsi-02-day-03 | 20 | recall | 我係陳小姐。 | — | missing | `word-can4` → `word-can4` | FAIL: no Jyutping, wrong answer audio: `word-can4` (“陳”) instead of full target |
| fsi-02-day-03 | 21 | recall | 佢係黃先生。 | — | missing | `word-cm-104` → `word-cm-104` | FAIL: no Jyutping, wrong answer audio: `word-cm-104` (“佢”) instead of full target |
| fsi-02-day-03 | 22 | character | 佢 | keoi5 | ok | n/a | PASS: ok |
| fsi-02-day-03 | 23 | explain |  | — | ok | n/a | PASS: ok |
| **fsi-02-day-04** | | | | | | | |
| fsi-02-day-04 | 1 | recall | 你叫咩名呀？ | — | missing | `word-nei5` → `word-nei5` | FAIL: no Jyutping, wrong answer audio: `word-nei5` (“你”) instead of full target |
| fsi-02-day-04 | 2 | introduce | 人 | jan4 | ok | `人` → `人` | PASS: ok |
| fsi-02-day-04 | 3 | listen | 人 | jan4 | ok | `人` → `人` | PASS: ok |
| fsi-02-day-04 | 4 | introduce | 邊度 | bin1 dou6 | ok | `邊度` → `邊度` | PASS: ok |
| fsi-02-day-04 | 5 | listen | 邊度 | bin1 dou6 | ok | `邊度` → `邊度` | PASS: ok |
| fsi-02-day-04 | 6 | introduce | 邊度人 | bin1 dou6 jan4 | ok | `邊度人` → `邊度人` | PASS: ok |
| fsi-02-day-04 | 7 | introduce | 紐西蘭 | nau2 sai1 laan4 | ok | `紐西蘭` → `紐西蘭` | PASS: ok |
| fsi-02-day-04 | 8 | listen | 紐西蘭 | nau2 sai1 laan4 | ok | `紐西蘭` → `紐西蘭` | PASS: ok |
| fsi-02-day-04 | 9 | introduce | 香港 | hoeng1 gong2 | ok | `香港` → `香港` | PASS: ok |
| fsi-02-day-04 | 10 | listen | 香港 | hoeng1 gong2 | ok | `香港` → `香港` | PASS: ok |
| fsi-02-day-04 | 11 | explain |  | — | ok | n/a | PASS: ok |
| fsi-02-day-04 | 12 | introduce | 紐西蘭人 | nau2 sai1 laan4 jan4 | ok | `紐西蘭人` → `紐西蘭人` | PASS: ok |
| fsi-02-day-04 | 13 | introduce | 香港人 | hoeng1 gong2 jan4 | ok | `香港人` → `香港人` | PASS: ok |
| fsi-02-day-04 | 14 | introduce | 你係邊度人呀？ | — | missing | `你係邊度人呀？` → `你係邊度人呀？` | FAIL: no Jyutping |
| fsi-02-day-04 | 15 | listen | 你係邊度人呀？ | — | missing | `你係邊度人呀？` → `你係邊度人呀？` | FAIL: no Jyutping |
| fsi-02-day-04 | 16 | build | 你係邊度人呀？ | nei5 hai6 bin1 dou6 jan4 aa3 | ok | n/a | PASS: ok |
| fsi-02-day-04 | 17 | recall | 你係邊度人呀？ | — | missing | `word-jan4` → `word-jan4` | FAIL: no Jyutping, wrong answer audio: `word-jan4` (“人”) instead of full target |
| fsi-02-day-04 | 18 | introduce | 我係紐西蘭人。 | — | missing | `我係紐西蘭人。` → `我係紐西蘭人。` | FAIL: no Jyutping |
| fsi-02-day-04 | 19 | listen | 我係紐西蘭人。 | — | missing | `我係紐西蘭人。` → `我係紐西蘭人。` | FAIL: no Jyutping |
| fsi-02-day-04 | 20 | build | 我係紐西蘭人。 | ngo5 hai6 nau2 sai1 laan4 jan4 | ok | n/a | PASS: ok |
| fsi-02-day-04 | 21 | recall | 我係紐西蘭人。 | — | missing | `word-jan4` → `word-jan4` | FAIL: no Jyutping, wrong answer audio: `word-jan4` (“人”) instead of full target |
| fsi-02-day-04 | 22 | introduce | 我係香港人。 | — | missing | `我係香港人。` → `我係香港人。` | FAIL: no Jyutping |
| fsi-02-day-04 | 23 | recall | 我係香港人。 | — | missing | `word-jan4` → `word-jan4` | FAIL: no Jyutping, wrong answer audio: `word-jan4` (“人”) instead of full target |
| fsi-02-day-04 | 24 | recall | 你係邊度人呀？ | — | missing | `word-jan4` → `word-jan4` | FAIL: no Jyutping, wrong answer audio: `word-jan4` (“人”) instead of full target |
| fsi-02-day-04 | 25 | character | 人 | jan4 | ok | n/a | PASS: ok |
| fsi-02-day-04 | 26 | explain |  | — | ok | n/a | PASS: ok |
| **fsi-02-day-05** | | | | | | | |
| fsi-02-day-05 | 1 | recall | 你係邊度人呀？ | — | missing | `word-nei5` → `word-nei5` | FAIL: no Jyutping, wrong answer audio: `word-nei5` (“你”) instead of full target |
| fsi-02-day-05 | 2 | recall | 我係紐西蘭人。 | — | missing | `word-ngo5` → `word-ngo5` | FAIL: no Jyutping, wrong answer audio: `word-ngo5` (“我”) instead of full target |
| fsi-02-day-05 | 3 | introduce | 住 | zyu6 | ok | `住` → `住` | PASS: ok |
| fsi-02-day-05 | 4 | listen | 住 | zyu6 | ok | `住` → `住` | PASS: ok |
| fsi-02-day-05 | 5 | introduce | 喺 | hai2 | ok | `喺` → `喺` | PASS: ok |
| fsi-02-day-05 | 6 | listen | 喺 | hai2 | ok | `喺` → `喺` | PASS: ok |
| fsi-02-day-05 | 7 | explain |  | — | ok | n/a | PASS: ok |
| fsi-02-day-05 | 8 | introduce | 住喺 | zyu6 hai2 | ok | `住喺` → `住喺` | PASS: ok |
| fsi-02-day-05 | 9 | introduce | 惠靈頓 | wai6 ling4 deon6 | ok | `惠靈頓` → `惠靈頓` | PASS: ok |
| fsi-02-day-05 | 10 | listen | 惠靈頓 | wai6 ling4 deon6 | ok | `惠靈頓` → `惠靈頓` | PASS: ok |
| fsi-02-day-05 | 11 | introduce | 奧克蘭 | ou3 hak1 laan4 | ok | `奧克蘭` → `奧克蘭` | PASS: ok |
| fsi-02-day-05 | 12 | listen | 奧克蘭 | ou3 hak1 laan4 | ok | `奧克蘭` → `奧克蘭` | PASS: ok |
| fsi-02-day-05 | 13 | introduce | 你住喺邊度呀？ | — | missing | `你住喺邊度呀？` → `你住喺邊度呀？` | FAIL: no Jyutping |
| fsi-02-day-05 | 14 | listen | 你住喺邊度呀？ | — | missing | `你住喺邊度呀？` → `你住喺邊度呀？` | FAIL: no Jyutping |
| fsi-02-day-05 | 15 | build | 你住喺邊度呀？ | nei5 zyu6 hai2 bin1 dou6 aa3 | ok | n/a | PASS: ok |
| fsi-02-day-05 | 16 | recall | 你住喺邊度呀？ | — | missing | `word-zyu6` → `word-zyu6` | FAIL: no Jyutping, wrong answer audio: `word-zyu6` (“住”) instead of full target |
| fsi-02-day-05 | 17 | introduce | 我住喺惠靈頓。 | — | missing | `我住喺惠靈頓。` → `我住喺惠靈頓。` | FAIL: no Jyutping |
| fsi-02-day-05 | 18 | listen | 我住喺惠靈頓。 | — | missing | `我住喺惠靈頓。` → `我住喺惠靈頓。` | FAIL: no Jyutping |
| fsi-02-day-05 | 19 | build | 我住喺惠靈頓。 | ngo5 zyu6 hai2 wai6 ling4 deon6 | ok | n/a | PASS: ok |
| fsi-02-day-05 | 20 | recall | 我住喺惠靈頓。 | — | missing | `word-zyu6` → `word-zyu6` | FAIL: no Jyutping, wrong answer audio: `word-zyu6` (“住”) instead of full target |
| fsi-02-day-05 | 21 | introduce | 我住喺奧克蘭。 | — | missing | `我住喺奧克蘭。` → `我住喺奧克蘭。` | FAIL: no Jyutping |
| fsi-02-day-05 | 22 | recall | 我住喺奧克蘭。 | — | missing | `word-zyu6` → `word-zyu6` | FAIL: no Jyutping, wrong answer audio: `word-zyu6` (“住”) instead of full target |
| fsi-02-day-05 | 23 | recall | 你係邊度人呀？ | — | missing | `word-nei5` → `word-nei5` | FAIL: no Jyutping, wrong answer audio: `word-nei5` (“你”) instead of full target |
| fsi-02-day-05 | 24 | recall | 你住喺邊度呀？ | — | missing | `word-zyu6` → `word-zyu6` | FAIL: no Jyutping, wrong answer audio: `word-zyu6` (“住”) instead of full target |
| fsi-02-day-05 | 25 | character | 住 | zyu6 | ok | n/a | PASS: ok |
| fsi-02-day-05 | 26 | character | 喺 | hai2 | ok | n/a | PASS: ok |
| fsi-02-day-05 | 27 | explain |  | — | ok | n/a | PASS: ok |
| **fsi-02-day-06** | | | | | | | |
| fsi-02-day-06 | 1 | explain |  | — | ok | n/a | PASS: ok |
| fsi-02-day-06 | 2 | recall | 早晨 | zou2 san4 | ok | `canto-first-greeting-1` → `canto-first-greeting-1` | PASS: ok |
| fsi-02-day-06 | 3 | recall | 你姓咩呀？ | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 4 | recall | 我姓陳。 | — | missing | `fsi-01-02-p1` → `fsi-01-02-p1` | FAIL: no Jyutping |
| fsi-02-day-06 | 5 | recall | 你叫咩名呀？ | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 6 | recall | 我叫小明。 | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 7 | recall | 你係邊度人呀？ | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 8 | recall | 我係紐西蘭人。 | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 9 | recall | 你住喺邊度呀？ | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 10 | recall | 我住喺惠靈頓。 | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 11 | explain |  | — | ok | n/a | PASS: ok |
| fsi-02-day-06 | 12 | listen | 你叫咩名呀？ | — | missing | `你叫咩名呀？` → `你叫咩名呀？` | FAIL: no Jyutping |
| fsi-02-day-06 | 13 | listen | 你住喺邊度呀？ | — | missing | `你住喺邊度呀？` → `你住喺邊度呀？` | FAIL: no Jyutping |
| fsi-02-day-06 | 14 | listen | 你姓咩呀？ | — | missing | `你姓咩呀？` → `你姓咩呀？` | FAIL: no Jyutping |
| fsi-02-day-06 | 15 | listen | 你係邊度人呀？ | — | missing | `你係邊度人呀？` → `你係邊度人呀？` | FAIL: no Jyutping |
| fsi-02-day-06 | 16 | explain |  | — | ok | n/a | PASS: ok |
| fsi-02-day-06 | 17 | recall | 佢叫小明。 | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 18 | recall | 佢係黃先生。 | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 19 | recall | 佢姓陳。 | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 20 | explain |  | — | ok | n/a | PASS: ok |
| fsi-02-day-06 | 21 | recall | 對唔住 | deoi3 m4 zyu6 | ok | `word-deoi3-m4-zyu6` → `word-deoi3-m4-zyu6` | PASS: ok |
| fsi-02-day-06 | 22 | recall | 唔緊要 | m4 gan2 jiu3 | ok | `word-m4-gan2-jiu3` → `word-m4-gan2-jiu3` | PASS: ok |
| fsi-02-day-06 | 23 | explain |  | — | ok | n/a | PASS: ok |
| fsi-02-day-06 | 24 | recall | 你姓咩呀？ | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 25 | recall | 你叫咩名呀？ | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 26 | recall | 你係邊度人呀？ | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 27 | recall | 你住喺邊度呀？ | — | missing | `—` → `none` | FAIL: no Jyutping, no answer audio token selected |
| fsi-02-day-06 | 28 | recall | 再見 | zoi3 gin3 | ok | `fsi-01-01-p3` → `fsi-01-01-p3` | PASS: ok |
| fsi-02-day-06 | 29 | explain |  | — | ok | n/a | PASS: ok |

Cards: **296**; cards with at least one failure: **130**.
