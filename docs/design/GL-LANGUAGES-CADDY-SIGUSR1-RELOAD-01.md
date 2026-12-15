# GL-LANGUAGES-CADDY-SIGUSR1-RELOAD-01 — live domain acceptance, SIGUSR1 reload and credential rotation

Date: 2026-12-15
Branch: `vocabulary-01`
Build: `20261214-preview-path-01` (preview experiment)
Root Caddy: v2.11.9, `glon-languages-caddy.service`, `admin off`, MainPID
`1181096` preserved, `NRestarts=0`.

## 1. Root Caddy graceful reload standard

Root Caddy was activated with `SIGUSR1`; the process preserved its PID and
`admin off`. The unit's previous `ExecReload=/home/graham/.local/bin/caddy reload
...` failed with exit status 1 because the admin API is disabled. The standing
policy (`docs/GLON-LANGUAGES-RELEASE-POLICY.md` §10.8) now defines:

```sh
sudo kill -USR1 "$(systemctl show glon-languages-caddy.service -p MainPID --value)"
```

as the standard graceful reload procedure, followed by checking active state,
unchanged `MainPID` and unchanged `NRestarts`. Caddy must not be restarted when
SIGUSR1 reload suffices.

Proposed operator-approved unit correction:
`integrations/glon-languages-card-lessons/vocabulary/evaluation/glon-languages-caddy.service.sigusr1`
changes only `ExecReload` to `/bin/kill -USR1 $MAINPID`. It has not been
installed; install/approval commands are in the activation runbook.

## 2. Live domain acceptance (trusted HTTPS, no `-k`)

`https://preview.canto.tungjung.nz/experimental/vocabulary-01/...`:

- Certificate: Let's Encrypt `CN=YE1`, subject `preview.canto.tungjung.nz`,
  valid Dec 9 2026 -> Mar 9 2027; `curl ssl_verify_result=0`.
- `/` redirects (301) to `/evaluation/`.
- Unauthenticated evaluation / review / record / recording API: **401**.
- `canto:test` (preview student credential):
  - `/evaluation/` **200**, normal (61 cards) **200**, fast (53 cards) **200**,
    `/pronunciation-review/` **200**, `/pronunciation-review/api/state` **200**,
    `/audio/manifest.json` **200**, `/lexicon.json` **200**, `/version.js` **200**,
    `/student/curriculum.json` **200**;
  - teacher-only `/pronunciation-review/record.html` and
    `/pronunciation-review/api/recording/state`: **401**.
- Rotated teacher credential (pre-rotation acceptance used the temporary
  teacher credential):
  - `/pronunciation-review/record.html` **200**,
    `/pronunciation-review/api/recording/state` **200**,
    `/evaluation/` **200**, `/pronunciation-review/` **200**.
- Delivered evaluation/review/record pages contain no raw IP or high-port URLs.
- Live recording API through the trusted domain: `LIVE_RECORDING_API_OK` —
  save synthetic draft 200 (queue 8->7 drafts 1), draft fetch `RIFF` 200,
  discard 200 (queue 8, drafts 0, approved 0). Queue remains clean:
  scope 22, missing 8 (勤力, 讀書, 畢唔到業, 結咗婚, 好多, 怕, 每晚, 三年).
- Live trusted-HTTPS microphone check (Playwright Chromium, no
  `ignoreHTTPSErrors`, mobile viewport, fake device): `LIVE_TRUSTED_MIC_OK` —
  secure context true, `getUserMedia` available, security note reports
  `Secure HTTPS context detected`, Record/Stop produces `Recording ready`,
  mobile overflow 0, console errors 0, no draft saved.
- Live browser regressions against the domain path:
  - `EVAL_UI_OK` (normal/fast direct links and in-lesson track switch)
  - `PRONUNCIATION_REVIEW_UI_OK` (64 groups, 209/281 stats, relative audio)
  - `SLIDE39_OK`, `CONSTRUCTED_ANSWERS_OK`, `VOCAB_ACCEPT_OK`
  - Note: cold first-load of the 2.5 MB lexicon/audio manifest can exceed
    short fixed test waits; warm/repeated live runs passed.

## 3. Shared preview and production regression checks

- Existing shared preview domain (`https://preview.canto.tungjung.nz`):
  - `/` -> 301 `https://preview.canto.tungjung.nz/student/`;
  - `/student/` and `/version.js` unauthenticated -> **401** (existing shared
    preview auth boundary preserved; the operator-held shared preview
    credential was not available to the agent, so authenticated domain shared
    preview verification remains with the operator).
  - Internal shared preview loopback `https://127.0.0.1:9466` with
    `canto:test`: build `20261210-player-ux-02`, 70 lessons, browser smoke
    rendered LEARN shell and unit list with 0 console errors.
- Production classroom (`https://learn.tungjung.nz`):
  - `/` **200**, `/student/` **200**, `/version.js` **200**, TLS verify **0**;
  - build `20261214-srs9-pilot-10`, 12 units / 70 lessons;
  - Playwright smoke (no certificate bypass): title `Glon Languages — Learn`,
    secure context true, signed-out cloud-account shell displayed with no
    console/page errors. No production writes were performed.
  - Legacy `https://canto.tungjung.nz/` remains 301 to `/student/`.

## 4. Teacher credential rotation

- Generated a random preview teacher secret out of band and stored it only in
  mode-0600 `/home/graham/glon-languages/private/.preview-teacher-password`
  (outside Git, not printed in reports/OpenViking/chat).
- Updated bcrypt hash in the committed root snippet, the loopback backend
  Caddyfile and `/var/tmp/glon-fsi-vocab-01-preview/Caddyfile`.
- Reloaded the isolated loopback preview Caddy with `SIGUSR1` (PID `3214692`
  preserved): retired `teacher:test` -> **401**, new teacher credential -> **200**
  on loopback record/state; `canto:test` still **200** for evaluation/review.
- **Remaining operator action before inviting the teacher:** the root
  `/etc/caddy/Caddyfile` is mode 0600 root-owned and still contains the retired
  temporary `teacher` bcrypt hash. The runbook section “Root teacher credential
  hash activation (rotation)” gives exact candidate-patch, validation,
  validate-and-install and SIGUSR1 commands (no restart). Until that root hash
  update is applied, the old temporary credential is rejected by the loopback
  backend and the new credential is not yet accepted by the root auth gate.
  Do not invite the teacher until the root hash rotation is applied and the new
  credential returns 200 on the domain record page/state and 401 for the old
  credential.

## 5. Systemd ExecReload correction (prepared for operator approval)

Candidate:
`integrations/glon-languages-card-lessons/vocabulary/evaluation/glon-languages-caddy.service.sigusr1`

Only change:

```diff
-ExecReload=/home/graham/.local/bin/caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile
+ExecReload=/bin/kill -USR1 $MAINPID
```

Operator approval/install commands are in
`docs/design/GL-LANGUAGES-PREVIEW-CADDY-ACTIVATION-01.md` (no restart of
Caddy; only `daemon-reload` and then a test `systemctl reload` which sends
SIGUSR1 and must preserve `MainPID`).
