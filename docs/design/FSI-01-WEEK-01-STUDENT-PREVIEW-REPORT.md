# FSI Week 1 student preview report

Date: 2026-12-07
Application copy: `/home/graham/glon-languages`
Staging tree: `/var/tmp/glon-fsi-stage`
Content authority: `/home/graham/glon-cantonese-fsi-01-week-01.md`
Status: **student-facing staging preview is live. Production is unchanged.**

---

## 1. Student preview URL

**https://160.30.240.168:9446/student/**

Credentials:

- username: `canto`
- password: `test`

The staging proxy uses Caddy’s internal CA. The browser will show a
certificate warning. Accept it once:

**Advanced → Proceed to 160.30.240.168**

If provider firewall rules block inbound TCP `9446`, use an SSH tunnel:

```sh
ssh -N -L 9446:127.0.0.1:9446 graham@160.30.240.168
```

Then open:

**https://127.0.0.1:9446/student/**

The same credentials apply.

The student app uses local learner profiles. If prompted, create or select a
profile; the FSI chapter then appears as the first beginner chapter.

---

## 2. Why production still shows the old curriculum

Production `/student/` and the production curriculum were deliberately not
modified. The new chapter exists only in the staging tree:

```text
/var/tmp/glon-fsi-stage
```

The staging tree has:

- the six published-preview bundles in `web/bundles/`;
- `web/student/curriculum.json` replaced with the pending curriculum;
- the new chapter first and `defaultUnitId: fsi-01-week-01`;
- the generated audio in `web/audio/`;
- the same student application code as production.

No production Caddy, Glon service, curriculum, lexicon, audio manifest or
learner data was changed.

---

## 3. What is served

The public staging proxy exposes only student material:

```text
/student/*
/bundles/*
/audio/*
/characters/*
/fonts/*
/libs/*
/glon.wasm
/style.css
/host.js
/version.js
/register-sw.js
/sw.js
/preview.html
/lexicon.json
/language-profiles.json
/script-map.json
```

Everything else returns `404`. In particular, the public URL does **not**
expose `/author/`, `/classroom/` or `/api/authoring/`.

Caddy configuration:

```text
/var/tmp/glon-fsi-stage/Caddyfile.public
```

---

## 4. Actual browser verification

Verified with headless Chromium against the public staging URL
`https://160.30.240.168:9446`, using the real student application and the real
lesson player.

### Pathway

- “FSI Week 1 — Greetings & names” is the **first chapter**.
- The next chapters remain “Everyday basics”, “Building sentences”, etc.
- The six FSI sessions are present in order.

### Six sessions opened in the real lesson player

| Lesson | Target shown after Start |
|---|---|
| `fsi-01-01` | 你好 |
| `fsi-01-02` | 我姓陳 |
| `fsi-01-03` | 何先生 |
| `fsi-01-04` | 我唔係李太 |
| `fsi-01-05` | 對唔住 |
| `fsi-01-06` | 我唔係何先生 |

Each lesson presents the actual teaching slides, including the target
sentence, English, Jyutping, audio controls and continuation controls. The
verification clicked the lesson Start control and checked the teaching slide,
not only the authoring JSON.

### Errors

- No browser page errors.
- No failed lesson loads.
- No missing bundles for the six sessions.

Screenshots:

```text
/var/tmp/fsi-week1-student-pathway.png
/var/tmp/fsi-week1-student-lesson1.png
```

Verification log:

```text
/var/tmp/fsi-student-check-public.log
```

---

## 5. Current staging processes

| Port | Process | Purpose |
|---|---|---|
| `9445` | Glon static backend | serves `/var/tmp/glon-fsi-stage/web` |
| `9447` | authoring worker | draft/authoring review only, loopback |
| `9446` | Caddy | public student preview; loopback alias |

The public Caddy listens on all interfaces on `9446`. The Glon backend and
authoring worker remain loopback-only.

Relevant logs:

```text
/var/tmp/glon-fsi-stage/glon.log
/var/tmp/glon-fsi-stage/authoring.log
/var/tmp/glon-fsi-stage/caddy-public.log
/var/tmp/glon-fsi-stage/caddy-public-validate.log
```

To stop the staging preview:

```sh
for p in 9445 9446 9447; do
  pid=$(ss -ltnp 2>/dev/null | awk -v p=":$p" '$4 ~ p {print}' \
    | sed -n 's/.*pid=\([0-9]*\).*/\1/p' | head -1)
  [ -n "$pid" ] && kill "$pid"
done
```

---

## 6. Scope and non-changes

Not changed:

- application code;
- runtime code;
- `tools/authoring/*`;
- `web/author/*`;
- `web/student/*`;
- `web/preview.html`;
- existing production curriculum;
- existing production lexicon;
- production audio manifest;
- learner progress;
- production Caddy or Glon services.

Changed only in staging:

- staging curriculum copy;
- staging bundles;
- staging Caddy configuration for student-only public access;
- staging process state.

The live production site remains on its existing curriculum and services.

---

## 7. Remaining review notes

- The preview is student-facing; teacher authoring and classroom routes are
  intentionally not exposed on the public URL.
- Audio clips are generated but still marked unapproved. Teacher/native-speaker
  verification remains required, especially the six tone examples.
- The chapter is first in the staging curriculum. The production publisher
  appends new chapters, so the first-position reorder remains a publication
  step, documented in
  `data/publishing/review/fsi-01-week-01/curriculum.pending.json`.
- External access to TCP `9446` depends on the provider firewall. The SSH
  tunnel is the fallback.

No production deployment, curriculum publication or learner-progress change
was made.
