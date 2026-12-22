# SafePay Guardian handoff

For whoever picks this up next, whether Himani or a fresh AI session: what exists, how to run and check it, what to watch out for, and what comes next. **Update this file at the end of every phase.** The plan itself (phases, decisions, design rules) is in [BUILD_PLAN.md](BUILD_PLAN.md).

**Dec 21, 2026: the hackathon is over and a portfolio phase has started.** Current work: **a hosted demo with six scenarios, needing no keys** (about 11 h). Everything else is roadmap. **Status Dec 22:** built and tested (public-demo mode with a workspace per visitor, six scenarios with stored replies, scenario page and guides, hardening, Docker image played in a browser; see `test-runs/LOG.md`). **Live since Dec 22 at https://safepay-guardian-demo.onrender.com/** (Render free plan, Blueprint from `render.yaml`, should redeploy on each push to `main`; 24 browser checks passed there). Nothing is left in the hosted-demo phase; optional next steps are trying it on a real phone and the roadmap items. The plan, and what the first-place entry did better, are in [PORTFOLIO_PLAN.md](PORTFOLIO_PLAN.md). Confirm its decisions and scenario list before coding.

Last updated: Nov 10, 2026. Upgrades 1-6 and the animated Home page done (trademark-free demo, activity case log, screenshot reading, 69-case held-out evaluation, "Ask your activity", AG Charts on Insights); next is polish (BUILD_PLAN.md item 7), then shipping on Wed.

## Where things stand

| Area | State |
|---|---|
| Backend (FastAPI) | Complete: payments, state machine, sweeper, recovery, audit log, hybrid risk engine, `/assess`, `/stats`, `/health` |
| PayPal | Real sandbox works end to end (authorize, capture, void), cross-checked on PayPal by `scripts/api_smoke.py` |
| AI | `gemini-3.1-flash-lite`, structured JSON, grounding, rules-only fallback |
| Evaluation | Frozen: hybrid 16/16, rules only 12/16, AI only 15/16; scams 9/9; 0/4 legit held; consistent over 3 runs ([eval/results.md](../eval/results.md)). **Held-out (69 cases, never tuned on):** hybrid 68/69, scams held 44/46 and all warned, 0/17 legit held ([eval/results_heldout.md](../eval/results_heldout.md)) |
| Tests | 199 pytest tests and 63 Vitest unit tests, all passing, all offline |
| Frontend | Both sides done. Sender: send, sent, warning, on hold, declined, messages. Guardian: queue, review (evidence with rule/AI labels, pattern, payee history, hold timer, approve with confirm step, decline with note, retry, ask the payer, audit log), Activity (AG Grid, lazy-loaded), Insights (stat tiles; AG Charts: payments over time, top categories, flagged recipients; each with a table view; lazy-loaded) |
| Demo | `demo/README.md` runbook, `demo/scenarios.json`, stored AI replies in `demo/ai-cache/`, `scripts/reset_demo.py` (voids open holds, seeds history), `scripts/demo_rehearsal.py` (plays all three scenarios and checks PayPal). Rehearsed 3x on the real sandbox, all passed. Replay mode lets judges run it with no keys |
| Not built yet | Fresh-clone test, final README pass, video, Devpost submission (Phase 7). Optional: screenshot analysis (stretch), trusted-payee management UI (Medium) |

## Run and check

All commands from the repo root in Git Bash on Windows (use `.venv/bin/python` on macOS/Linux).

```bash
# Tests (offline, about 5 s)
cd backend && ../.venv/Scripts/python -m pytest -q -p no:warnings && cd ..

# Backend (reads .env; PAYPAL_MODE=sandbox and AI_PROVIDER=gemini are set in Himani's .env)
cd backend && ../.venv/Scripts/python -m uvicorn app.main:create_app --factory --port 8000

# Raw PayPal sandbox check
.venv/Scripts/python scripts/sandbox_gate.py

# End-to-end through the API, then cross-check on PayPal (start the backend with a short hold first)
cd backend && HOLD_TIMEOUT_SECONDS=20 SWEEPER_INTERVAL_SECONDS=2 DATABASE_PATH=data/smoke.db \
  ../.venv/Scripts/python -m uvicorn app.main:create_app --factory --port 8000
.venv/Scripts/python scripts/api_smoke.py

# Frontend (second terminal; backend must be running on :8000)
cd frontend && npm install && npm run dev        # http://localhost:5173
# (in background tasks run `node node_modules/vite/bin/vite.js --port 5173` instead: stopping `npx vite` leaves its node child holding the port)
cd frontend && npm test && npm run build && npx oxlint src

# UI check without PayPal or Gemini quota: fake PayPal, rules only, separate database
cd backend && PAYPAL_MODE=fake AI_PROVIDER=none DATABASE_PATH=data/ui.db   ../.venv/Scripts/python -m uvicorn app.main:create_app --factory --port 8000

# Demo: backend in demo mode, reset before each take, optional rehearsal (see demo/README.md)
cd backend && AI_CACHE_DIR=demo/ai-cache DATABASE_PATH=data/demo.db HOLD_TIMEOUT_SECONDS=120   ../.venv/Scripts/python -m uvicorn app.main:create_app --factory --port 8000
DATABASE_PATH=data/demo.db .venv/Scripts/python scripts/reset_demo.py
DATABASE_PATH=data/demo.db .venv/Scripts/python scripts/demo_rehearsal.py --runs 3 --standalone 3

# Judge mode: no keys (fake PayPal + stored AI replies)
cd backend && PAYPAL_MODE=fake AI_PROVIDER=replay AI_CACHE_DIR=demo/ai-cache DATABASE_PATH=data/judge.db   ../.venv/Scripts/python -m uvicorn app.main:create_app --factory --port 8000

# Public demo (what Render runs): the Docker image, a workspace per visitor, no keys -> http://localhost:8000
docker build -t safepay-demo . && docker run --rm -e PORT=8000 -p 8000:8000 safepay-demo
# The same without Docker (keys from .env must be blanked, or public-demo mode refuses to start):
cd frontend && npm run build && cd ../backend && PUBLIC_DEMO=true PAYPAL_MODE=fake AI_PROVIDER=replay AI_CACHE_DIR=demo/ai-cache \
  HOLD_TIMEOUT_SECONDS=120 FRONTEND_DIST=frontend/dist WORKSPACE_DIR=data/ws-local PAYPAL_CLIENT_ID= PAYPAL_CLIENT_SECRET= \
  SANDBOX_CARD_NUMBER= SANDBOX_CARD_SECURITY_CODE= GEMINI_API_KEY= ../.venv/Scripts/python -m uvicorn app.main:create_app --factory --port 8010
# Store Gemini's reply for a new demo scenario (live call, needs GEMINI_API_KEY), in the state the public demo asks for it
PYTHONIOENCODING=utf-8 .venv/Scripts/python scripts/record_demo_replies.py --only <scenario-id>

# Evaluation: offline from committed replies, or live
PYTHONIOENCODING=utf-8 .venv/Scripts/python eval/run_eval.py --cached
PYTHONIOENCODING=utf-8 .venv/Scripts/python -u eval/run_eval.py --repeat 3 --sleep 4 --timeout 25
```

Environment: Python 3.10.2 in `.venv` (the `py` launcher defaults to 3.14, so use the venv), Node 24, npm 11. `gh` is not installed; git pushes over HTTPS work.

## Map of the code

| Path | What it does |
|---|---|
| `backend/app/main.py` | `create_app()` factory, routes, lifespan (recovery + sweeper), `/health` |
| `backend/app/state.py` | `PaymentService`: create, decide (claim then capture or void), sweep, recover, serialisation, status text for sender and guardian |
| `backend/app/paypal.py` | `PayPalClient` (sandbox) and `FakePayPal` (fault injection), `request_id()` |
| `backend/app/db.py` | Schema, migrations (`ADDED_COLUMNS`), `transaction()` with BEGIN IMMEDIATE |
| `backend/app/risk/` | `rules.py`, `ai.py` (prompt, schema, Gemini, cache), `text.py` (grounding), `patterns.py` (BM25), `engine.py` (aggregation), `config.py` (all numbers, frozen) |
| `backend/tests/` | Payment safety, PayPal client, risk engine, eval-set tests |
| `eval/` | `cases.json`, `run_eval.py`, `results.md/json`, `cache/` (committed AI replies), `history/` (before-tuning run) |
| `scripts/` | `sandbox_gate.py`, `api_smoke.py`, `reset_demo.py`, `demo_rehearsal.py` |
| `backend/app/demo.py` | Seed history (3 payees, 7 past payments, typical ~$50, marked `is_seed`), reset, void open authorizations |
| `demo/` | Runbook, scenarios, stored AI replies |
| `frontend/src/` | `App.tsx` (shell, header, hash routes `#/send`, `#/send/{id}`, `#/guardian`), `api.ts` (only network code), `types.ts`, `hooks.ts` (3 s polling, countdown, hash router), `highlight.ts` (evidence segments), `format.ts` (wording helpers), `components.tsx` (risk badge, AI banner, highlighted message, messages thread), `sender/` (SendPage, PaymentPage), `guardian/` (GuardianArea routes, QueuePage, ReviewPage, ActivityPage with AG Grid v36, InsightsPage, `events.ts` audit-log wording) |

## API shape the frontend relies on

`GET /payments/{id}` returns: `id`, `status`, `amount` ("500.00"), `payee {name, trusted, captured_payments}`, `note`, `message_text`, `risk {level, score, score_label, mode, ai_unavailable, ai_unavailable_text, summary, category, indicators[], evidence_spans[], patterns[]}`, `text {sender, guardian}`, `can {confirm, cancel, approve, decline, retry}`, `hold_seconds_left`, `decision_note`, `decided_by`, `last_error`, `final`, `events[]`, `messages[]`.

- `risk.indicators[]`: `{source: rule|ai, type, label, evidence, explanation, weight, hard, spans[]}`. `label` is plain language for the sender.
- `risk.evidence_spans[]`: `{field: message|note, start, end, text, type, source}`, offsets into the original `message_text` or `note`.
- `GET /payments?queue=guardian` lists the guardian queue; `?status=HELD,WARNED` filters.
- Actions: `POST /payments/{id}/confirm|cancel|approve|decline|retry` with optional `{note}`; a 409 returns `{error, message, payment}`.

## Gotchas

- **Gemini free tier is 20 requests/day per model** (it was for `gemini-2.5-flash`). Every payment created with the AI on costs one request. For demo rehearsals and the video, set `AI_CACHE_DIR` so repeated demo messages reuse stored replies. `gemini-3.1-flash-lite` has its own quota, limit unknown; about 80 calls worked on Nov 9.
- **`gemini-3.1-flash-lite` sometimes takes over 8 s** (twice in live use, Nov 9 and 10). The app timeout is now 12 s; past it, the app falls back to rules with the banner (by design). The eval uses `--timeout 25`.
- **Never read or print `.env`.** Check keys with a script that prints only "set/EMPTY". The card expiry there is `MM/YYYY`; config converts it to PayPal's `YYYY-MM`.
- **Commits:** only "Himani Agrawal" with `100171053+him-agni@users.noreply.github.com` (set in the repo's git config), no co-author lines, small commits with descriptive bodies. Shell heredocs break on apostrophes, so commit through a small Python script with `git commit -F -`. Scan before pushing: `git log -p origin/main..HEAD | grep -E "AIza|[0-9]{15,16}"`.
- **Ask your activity:** the frontend sends a fixed column description (`frontend/src/guardian/ask.ts`, `ASK_COLUMNS`); the backend (`app/activity_query.py`) validates every proposed filter against it. Stored replies match only if that description and the question are identical; dates go into the prompt only for time questions. If you change `ASK_COLUMNS`, re-store the three example questions with live Gemini.
- **Held-out set:** `eval/heldout_cases.json` was written after the freeze and must never be used for tuning. Run it with `--cases eval/heldout_cases.json --out results_heldout`. The 11 real messages come from a CC BY 4.0 dataset: keep the attribution in the file and the README.
- **Evaluation is frozen** (prompt `2026-11-10.2`, config `2026-11-10.2`). Changing `risk/config.py`, the prompt or the rules changes the results: re-run the eval and record it.
- Start uvicorn with `--factory`. Importing `app.main` never touches the real database.
- SQLite files live in `data/` (git-ignored). Payment ids are UUIDs, so PayPal request ids never repeat after a reset.
- **Screenshots for checking the UI:** Edge headless works (`msedge --headless=new --screenshot=... --virtual-time-budget=6000`), but give each run its own `--user-data-dir` (runs sharing one attach to the first and are dropped), wait for the file (Edge returns before writing it), and note headless windows have a minimum width of about 500px: for a true 400px phone view, load the app inside a 400px iframe served from the Vite dev server (a `file://` wrapper does not load).
- **Gemini busy spells (Nov 10):** `gemini-3.1-flash-lite` returned HTTP 503 "high demand" and timeouts for long stretches. The client retries a 503 once after 1.5 s; past that the engine falls back to rules. Without the AI, demo scenario 3 (no scam keywords) is only Medium: that is the honest rules-only result. Stored replies keep the demo independent of this.
- **Screenshots** are saved in `data/uploads/` (git-ignored) under a SHA-256 name; stored transcriptions in `demo/ai-cache/img-*.json` are keyed by the image's fingerprint, so a re-saved or edited PNG needs a new live read.
- **AG Grid update loop:** setting `pinnedBottomRowData` fires `onModelUpdated`; recomputing the totals there must skip unchanged totals (`ActivityPage.tsx` keeps a key) or the page never settles (headless screenshots time out, real browsers burn CPU).
- AG Grid v36.2 deprecated `tooltipValueGetter`; use `tooltip: (params) => ...`. `PinnedColumnModule` is not exported; column pinning is core.
- Himani may have her own app running on ports 5173 and 8000: test on other ports (`SAFEPAY_BACKEND=http://localhost:8002 node node_modules/vite/bin/vite.js --port 5174`) and never stop processes you did not start.
- Git Bash rewrites arguments that start with `/`, so `"#/guardian/..."` passed to a script becomes a Windows path. Prefix with `MSYS_NO_PATHCONV=1`.
- **AG Charts v14:** axes are a dictionary bound by key (`x`, `y`), not by role. For horizontal bars the category axis is still `x` and needs `position: 'left'` (the count axis `position: 'bottom'`), or the chart shows "No data to display". Set `height` in the options and `minHeight: 0`; the container height alone is ignored and the 300 px default minimum overflows the card. `InsightsCharts.tsx` passes only the bar, axis and legend modules.
- **Rate limits** (`app/ratelimit.py`) are per IP address, in memory, per process. Behind a proxy (the optional Render demo) start uvicorn with `--proxy-headers --forwarded-allow-ips='*'` or every visitor shares the proxy's address. Set a `RATE_LIMIT_*` value to 0 to turn that limit off. Tests that create more than 20 payments in one app must raise `rate_limit_payments`.
- **Themes:** every colour is a token in `frontend/src/index.css` (`:root` light, `:root[data-theme='dark']` dark); all text pairs were checked at WCAG AA or better (lowest 5.5:1). `index.html` sets `data-theme` before the app loads (`?theme=` for one page load, else the saved choice, else the device). `src/theme.ts` has `useTheme()`; AG Grid (`GRID_THEMES` in `ActivityPage.tsx`) and AG Charts (`CHART_COLOURS` in `InsightsCharts.tsx`) pick their colours from it. Chart colours were validated per mode with the dataviz palette checker; the dark outcome palette is the same hues stepped for the dark card. Do not add a hard-coded colour to a component; add a token.
- **Second review fixes (Nov 10, `0a64dce` to the hardening commits):** a payment is CAPTURED only when PayPal's capture status is COMPLETED (`paypal.CAPTURE_DONE`); PENDING or unknown is CAPTURE_PENDING and the sweeper re-reads it (`get_capture`, `capture_recheck_seconds`); the hold deadline is a guard inside `_transition` for confirm, approve and retry; an unanswered authorization stays CREATED (`auth_retry_seconds`, `auth_give_up_seconds`) and is retried with the same request id; `POST /payments` takes `Idempotency-Key` (columns `idempotency_key`, `request_fingerprint`, partial unique index); `route_note` explains a Low payment sent for a double-check because the AI did not run (`confirm_when_ai_unavailable`). The risk engine, prompt and evaluation were not touched, so the freeze still holds. The fake PayPal can queue capture statuses (`next_capture_status`, `set_capture_status`). Each fix has tests that fail with the fix switched off.
- **Rejected from that review, on purpose:** real login and guardian pairing (documented in the README; an identity provider such as Clerk would need keys and break the no-keys judge mode), verified payee identity (payees are labels), webhooks and multi-worker (single worker, documented), re-encoding screenshots (needs an image library), prompt changes for injection through the payee and note fields (would invalidate the stored demo replies and the frozen evaluation).
- **`DATABASE_PATH` is relative to the repo root**, not to `backend/` (config resolves it from `REPO_ROOT`). Delete a test database at `data/<name>.db`, not `backend/data/`.
- **README images** (`docs/images/`) were captured from judge mode (fake PayPal, stored AI replies) on spare ports after `reset_demo.py` and the three demo scenarios, with headless Edge over the DevTools protocol (light theme via `?theme=light`, reduced motion on for static pages, off for the hero so the story is mid-loop). Re-take them if the UI changes. The README's four Mermaid diagrams were checked by rendering them with mermaid 11.4.1; keep node labels in quotes and avoid semicolons in the sequence diagram.
- **Demo mode buttons and refresh-safe submissions** (`sender/demoScenarios.ts`, `sender/pending.ts`): the send page shows the three demo scenarios as buttons when the backend runs `AI_PROVIDER=replay`, or when the address has `?demo` (use it in demo mode for the recording). The text must stay identical to `demo/scenarios.json` and the picture to `demo/screenshots/` (a vitest test checks both). A payment whose answer never arrived is kept in sessionStorage for 30 minutes and offered as "Check what happened".
- **Home page motion** (`frontend/src/motion.css`, `home/motion.ts`, `home/HeroScene.tsx`): only transform and opacity move; entrances use `backwards` fill (never `forwards`, which would block hover effects). Every animation is switched off under `prefers-reduced-motion` and the React hooks then return the finished state (`usePrefersReducedMotion`). Cursor tracking (`usePointerLook`) only runs with a fine pointer; it sets `--lx`/`--ly` on `.hero-visual` without re-rendering. The story deck is `Story` in `HeroScene.tsx` (4 stages, 4.2 s each, pauses when off screen, hovered or hidden). `motion.css` loads after `index.css`: a rule there overrides an equal-specificity rule in `index.css`, including the phone media queries (that bit once: the hero stayed two columns on phones). To check by hand: dev server on a spare port, headless Edge over the DevTools protocol (a script in the session scratchpad drove viewport, reduced motion, mouse moves and screenshots); navigating to the same URL with only a hash change does not reload the page.
- **Home page** (`frontend/src/home/HomePage.tsx`) is the default route `#/`; the sender is `#/send`. Its numbers (46 of 46 flagged, 44 held, 0 of 17 everyday payments held) come from `eval/results_heldout.md`; update them if the evaluation is re-run.
- **Safety tips** (`frontend/src/sender/safetyTips.ts`): one tip per scam category, then general ones. If a category is added to the AI schema, add a tip (a unit test lists the categories).
- **Insights timeline** includes seeded past payments (marked `past`, captured) so the demo chart has context; every other Insights number still excludes seeds. The browser groups `recent` by its own local day (`guardian/insights.ts`).
- AG Grid v36 needs each feature's module registered (`ActivityPage.tsx`); the dev-only `ValidationModule` shows a popup naming any missing one (that is how `CellStyleModule` was found).
- **Stored demo replies only match if the prompt is identical**: same payee, amount, note, message and the same sender history. Reset, then play 1, 2, 3 in order (scenario 2's capture changes the history scenario 3 sees). Scenario 3 is also stored standalone. Changing the prompt or `PROMPT_VERSION` invalidates them: re-run `demo_rehearsal.py --standalone 3` with Gemini on.
- The AI timeout is 12 s (raised from 8 s on Nov 10). Restart the backend after changing it; `.env` sets `AI_TIMEOUT_SECONDS`.
- Sender wording comes from the backend's `text.sender`; the frontend never says "authorization voided" on the sender side (`format.ts` has a test for it).
- Known wart, left on purpose: in the Phase 2 history, deleting `risk/stub.py` landed in the first Phase 2 commit, so a few intermediate commits do not start. The final code is fine.

## Hackathon rules (read Nov 9)

https://paypalaihackathon.devpost.com/rules (WebFetch gets HTTP 403; `curl -A "Mozilla/5.0 ..."` works). Deadline Nov 12, 12:00pm PT. Must use the PayPal sandbox and any AI. Submit a text description, a "Tools" section (which AI and how), a public repo with the license visible in GitHub About (done, MIT), run instructions or a hosted URL, and a public YouTube video under 3 minutes with no third-party trademarks or copyrighted music. Five equally weighted criteria: technical implementation, design, potential impact, innovation, presentation. A project can win one main or honorable-mention prize plus one sponsor prize; the AG Grid prize is open to any AG Grid use. No rule on AI coding assistants.

## Open questions for Himani

- None right now. Phase 6b scope, priorities and the held-out evaluation approach were agreed on Nov 9.

## Progress log

- **Nov 9, Phase 0.** Repo, MIT license, `.env.example`, FastAPI skeleton, `/health`. Pushed to github.com/him-agni/safepay_guardian; history rewritten before the first push so only the no-reply email appears.
- **Nov 9, gate test.** The old gate scripts were lost; `scripts/sandbox_gate.py` rewritten and passed. Card orders come back COMPLETED with the authorization attached.
- **Nov 9, Phase 1.** State machine with claims, fake PayPal with fault injection, 49 tests (mutation-checked), sandbox smoke test passed with every authorization cross-checked on PayPal.
- **Nov 9, Phase 2.** Hybrid engine. D1, D2, D3 High with the AI (D3 is only Medium on rules). The Phase 1 placeholder engine was removed.
- **Nov 9, Phase 3.** 16-case evaluation. Switched to `gemini-3.1-flash-lite` after the 2.5-flash quota ran out. First run 15/16 (A2 miss); one tuning round (trusted-payee prompt rule, AI weights capped at the AI's own recommendation); frozen at 16/16, consistent over 3 runs. 82 tests.
- **Nov 9, docs.** Plan and handoff split into `BUILD_PLAN.md` and `HANDOFF.md`.
- **Nov 9, Phase 4.** Sender screens built and checked in headless Edge at desktop and true 400px phone width against the fake PayPal: send form, sent, warning (Medium, continue or cancel), on hold (High, highlighted evidence, guardian question and reply, countdown, cancel), declined with the guardian's note, rules-only banner. Fixed after review: the rules-built summary repeating the reasons list, four lint warnings.
- **Nov 9, Phase 5.** `GET /stats` and a scam category on list rows. Guardian queue, review, activity grid (AG Grid, loaded only on that tab so the sender's bundle stays ~256 kB), insights. Checked in headless Edge; fixed an AG Grid missing-module error, oversized badges in the grid, truncated columns, header width, doubled brackets, "Not classified" ranked first, and the question box staying open on final payments. All three demo scenarios driven through the app's API on the real sandbox with Gemini; PayPal's own records matched (VOIDED, CAPTURED, VOIDED).
- **Nov 9, Phase 6.** Demo seed and reset (`app/demo.py`, voids open sandbox holds first), `demo/scenarios.json` and runbook, rehearsal script, replay AI mode for judges. Rehearsed 3 full runs plus scenario 3 alone on the real sandbox: every level, status and AI check as expected, all 10 authorizations matched on PayPal; 4 Gemini replies stored. Judge mode (fake PayPal + replay, no keys) passed the same rehearsal. Timeout kept at 8 s.
- **Nov 9, planning.** Read the official rules (project valid; two adjustments: trademark-free demo messages, enter the AG Grid prize). Evaluated a second AI review: most of it was already built; adopted screenshot analysis, the "three layers" framing and the safety-tips box; declined Elastic, Render Workflows, APIMatic, Supabase, webhooks and engine changes. Agreed Phase 6b (AG Grid Tier 1 + 2, screenshot analysis, ~60-case held-out evaluation incl. ~8 real SMS, AG Charts) and an optional no-keys Render demo.
- **Nov 9, Phase 6b items 1-2.** Demo scenario 1 no longer names a brand (new stored reply; re-rehearsed on the sandbox). Activity grid upgraded with AG Grid Community: list rows carry a risk brief (summary, top quoted evidence, rules/AI/stored reply); preset views with counts, evidence tooltips, Top evidence / Checked by / Voids in columns, flashing Status and Decision cells, row styling, date and floating filters, pinned totals row, CSV report, remembered layout, Enter to open, pinned Review button. Found and fixed an update loop between the totals row and the grid, and a v36.2 deprecation.
- **Nov 10, Phase 6b items 3-6.** Screenshot reading (demo scenario 3 uploads a made-up text screenshot), 69-case held-out evaluation (hybrid 68/69, no legitimate payment held), "Ask your activity" (validated grid filters from a plain-English question), and AG Charts on Insights (payments over time by outcome, top scam categories, recipients flagged most often, each with a table view; `/stats` gains `recent` and `flagged_payees`). Charts checked in headless Edge at desktop and phone width in judge mode; fixed horizontal bars bound to the wrong axis position, charts overflowing their cards, and long category names cut off on phones.
- **Nov 10, security review.** Whole codebase reviewed before polish; `npm audit` and `pip-audit` clean, no secrets in git history, SQL fully parameterised. Fixed: a non-JSON AI reply crashed payment creation (now rules only, plus a catch-all on the payment path); the AI cache shared its stored-reply flag between threads and could read half-written files (thread-local flags, atomic writes, unreadable file = miss); "Ask" accepted `inf` amounts (500); `limit=-1` removed the list cap; no request size cap (8 MB limit, 413); messages could be added to final payments (409); CSV report open to formula injection (`csvSafe`). 8 regression tests, each checked to fail on the old code. Not changed (documented in README): no login, no rate limits.
- **Nov 10, rate limits and safety tips.** Per-visitor rate limits on payments, screenshots, AI checks and messages (429 with a plain message and Retry-After; reading never limited); checked live (21st AI check in a minute refused). Sender hold screen gains "While you wait: staying safe": a tip for the detected kind of scam plus two general tips. Checked in headless Edge at desktop and phone width.
- **Nov 10, redesign.** Indigo/violet look with light and dark mode on every screen, Inter bundled (`@fontsource-variable/inter` 5.2.8, OFL), new Home page, theme toggle in the header, AG Grid and AG Charts themed per mode. Checked in headless Edge: Home (light, dark, phone), send form, hold screen, review, Activity, Insights; fixed an invisible "AND" connector, the steps wrapping 3 + 1, the header wrapping on sender pages and phones, and a hero tile that disappeared in dark mode. Rehearsal passed after the change.
- **Nov 10, animated Home page.** Hero rewritten around a one-line explainer, three promises (sender, guardian, safe by design), a cursor-following shield and lock, and a looping four-step hold story with step buttons; scroll reveals, a drawing payment path, a count-up for "46 of 46", FAQ and card hover motion, drifting shapes in the closing band; light page, button and badge motion on the other screens. Reduce motion shows the finished picture. 12 new unit tests for the motion maths. Checked in headless Edge (desktop light and dark, phone, reduced motion, cursor moves); fixed a phone layout override, cards showing through each other and a wrapped eyebrow. See `test-runs/LOG.md`.
- **Nov 10, second review.** Another agent reviewed the code; every claim was checked against the code first. Fixed and tested: capture status (new CAPTURE_PENDING), hold deadline inside the decision, unanswered authorizations retried instead of failed, idempotent payment creation, a double-check when the AI did not run, a checked sandbox address, settings ranges, a real 413 for streamed bodies, a demo reset that stops if a void failed, malformed URLs, an error boundary, request timeouts, the Activity 500-row note. Wording corrected (README honest limits, evaluation conditions: 30 s timeout versus the app's 12 s, screenshots go to Gemini, audit log, "never lost money"). Not done: see "Rejected from that review".
- **Nov 11, re-verification.** After the second-review fixes: sandbox smoke test passed (6/6 authorizations matched PayPal, capture status `COMPLETED`), idempotency key checked live, demo rehearsal 3 runs + standalone passed with every stored reply still matching, cached evaluation unchanged. See `test-runs/LOG.md`.
- **Nov 10, README.** Rewritten for judges: problem, what it does, screenshots of every screen, no-keys run instructions for PowerShell and Bash, four diagrams (architecture, the path of a scam payment, the state machine, the risk engine), the PayPal calls, how Gemini is used, the evaluation with its conditions, the tests, and honest limits.
- **Nov 11, judge setup.** Fresh clone, README PowerShell steps, tests, and the three scenarios in a browser all passed (see `test-runs/LOG.md`). Also fixed: a capture PayPal shows is confirmed by its own status even if the capture id was lost; Demo mode buttons; refresh-safe submissions; README Node version (22 or 24) and claims.
