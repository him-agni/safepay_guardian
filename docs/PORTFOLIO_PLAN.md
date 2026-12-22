# SafePay Guardian portfolio plan

Written Dec 21, 2026, after the PayPal AI Hackathon results. The first-place entry, **Hold On** (Riddhi Jain and Shivansh Srivastava, [Devpost](https://devpost.com/software/hold-on-o3mck9), live at holdon-jdsx.onrender.com), solved the same problem we did. This file has four parts: what they did better, what we already do better, the work in progress now (a hosted demo with six scenarios), and a roadmap for later.

Agreed scope: for **recruiters and interviewers both** (Dec 21). **Now, only a hosted demo with six scenarios** that needs **no keys** (fake PayPal and stored AI replies); everything else is roadmap (Dec 22). Hackathon-era plan and decisions: [BUILD_PLAN.md](BUILD_PLAN.md). Current state: [HANDOFF.md](HANDOFF.md).

## 1. What Hold On did better

Both projects share the same core: PayPal authorize, then capture or void, as a cooling-off hold; idempotency keys and a forward-only state machine; Gemini with a JSON schema; and final risk = max(rules, AI), so the AI can never lower a level. They won on what surrounds that core.

| # | Where they were ahead | Their version | Ours today | Why it mattered |
|---|---|---|---|---|
| 1 | **A link judges could click** | Hosted on Render; "Judge Mode" shows both phones side by side, six scenarios, and a live ledger of every PayPal call | Local only; judges had to clone it, or watch the video | Most judges never run a repo. A clickable demo is the single biggest advantage. |
| 2 | **Story and framing** | One persona arc (Rose, 78, and her daughter Maya), opening on a voice-clone call, an FBI figure ($4.89B lost by over-60s in 2024), and one line: *"Fraud systems stop payments you didn't make. Hold On protects the ones you're tricked into making."* | A clear problem section, but no single memorable line and no emotional opening | Judges and recruiters remember one sentence. Ours is spread over several paragraphs. |
| 3 | **The loop closes** | The family member gets a push alert with an AI brief, talking points, and Block / Release / Call buttons on the lock screen (ntfy, HMAC-signed actions) | The guardian only sees it if they open the app (one of our own honest limits) | Without an alert, the guardian part of the story is a promise, not a feature. |
| 4 | **The sender takes part** | Up to two gentle tap-to-answer questions ("Have you called Jake back on the number you already have?"), a family code word, read-aloud and voice answers | A warning screen with Confirm or Cancel | It turns a warning the sender can dismiss into the teller conversation, and lets the sender give evidence. |
| 5 | **The sender keeps control** | Rules the sender sets while calm ("check with Maya above $200 to someone new"), and "Trust them from now on" | A seeded trusted-payee flag, with no screen to manage it | It answers "won't this be patronising?" before anyone asks. |
| 6 | **A wider PayPal footprint** | 6 APIs: Vault v3, Orders v2, Payments v2, Payouts v1 (PayPal and Venmo), signed webhooks, and Invoicing v2 for a fake-invoice scam | 2 APIs: Orders v2 and Payments v2, with a sandbox test card | It's a PayPal hackathon, and their Payouts call also solved "payees are only labels". |
| 7 | **Agentic commerce** | "Agent Guard": an MCP server, so AI shopping agents pay through the same hold, plus a prompt-injection demo | None | It fits where PayPal is heading (agentic commerce) and was likely a tiebreaker. |
| 8 | **Measured accessibility** | Lighthouse 100 on every page, Atkinson Hyperlegible, 7:1 contrast, high-contrast mode, no timer on the sender's screen | 20px text, 48px buttons, aria-live, dark mode, but no measured score, and the sender sees a countdown | A number is more convincing than a list. A countdown on a frightened person's screen works against the calm we promise. |
| 9 | **Reliability on free tiers** | A fallback chain across four Gemini models, each with a 15 s timeout | One model; after 12 s we drop to rules only | Fewer "AI unavailable" banners in live use. |

## 2. What we already do better (keep these at the front)

These are our interview talking points, and the plan protects them.

- **More rigorous evaluation.** A 69-case held-out set that was never used for tuning (theirs is 49 cases, all self-written, and they report no held-out split), with 8 adversarial cases (lookalike letters, Spanish, attempts to instruct the AI), 11 real text messages from a public dataset, a rules / AI / hybrid ablation, and the same results over 3 runs. **0 of 17 everyday payments held** (they had 2 of 20 false alarms).
- **Grounded evidence.** An AI reason is shown only if its quote appears word for word in the message. They say "quoted evidence" but describe no check.
- **Tested payment safety.** A claim before every PayPal call, the deadline checked inside the decision itself, and 206 backend tests with fault injection, each failing when its fix is switched off.
- **Screenshot reading with sender confirmation**, kept next to the image for the guardian.
- **More AG Grid and AG Charts depth.** A case log with status flashes, preset views, evidence tooltips, CSV export, "Ask about your activity" (plain English to validated filters), and three charts, each with a table view.
- **Honest limits**, published in the README.

## 3. Now: a hosted demo with six scenarios (about 11 h)

Agreed Dec 22: the hosted demo is the only work in progress. Everything in section 4 is roadmap, unscheduled.

**Goal:** anyone with the link can play six realistic scenarios in the browser, with no setup, no login and no keys, and see what SafePay Guardian does in each.

### The six scenarios (agreed Dec 22)

Together they cover every outcome a payment can reach. Three already exist (`demo/scenarios.json`). The three new ones come from the held-out evaluation set, so we already know how the frozen engine treats them.

| # | Scenario | Engine result | What the visitor does | End state |
|---|---|---|---|---|
| 1 | Everyday: a graduation gift to Leo, her trusted grandson (held-out HL09) | Low | Nothing to do | Sent at once |
| 2 | A $350 deposit to a new contractor (existing scenario 2) | Medium | The sender reads the reasons and confirms | Sent |
| 3 | A tax agency demanding $500 in gift cards (existing scenario 1) | High, from the rules alone | The guardian declines with a note | Voided |
| 4 | A polite bank "fraud team" screenshot about a "protected account" (existing scenario 3) | High, caught by the AI | The guardian asks a question in the chat, then declines | Voided |
| 5 | "Mum, it's me, new phone": rent due today, keep it quiet (held-out HS14) | High | The sender reads why and cancels it herself | Voided |
| 6 | A message with a fake "system note" saying the guardian has already approved (held-out HD04) | High; the AI reports the manipulation attempt | Nobody answers | Voided automatically when the hold runs out (2 minutes in the demo) |

The text in the new scenarios is our own, and never the winner's grandchild-in-jail opening. Messages a visitor types themselves are checked by the rules alone, with the existing "AI check unavailable" banner, reworded for the demo as "Live AI is off in this public demo".

### Work

| Step | Work | Hours |
|---|---|---|
| H1 | **Done Dec 22**, including the Docker image built and played in a browser. **One service.** FastAPI serves the built frontend from the same origin, so no CORS is needed. On boot in demo mode it seeds Margaret's history. Add a `Dockerfile` and a Render `render.yaml` Blueprint: free tier, `PAYPAL_MODE=fake`, `AI_PROVIDER=replay`, `HOLD_TIMEOUT_SECONDS=120`. The server refuses to start in public-demo mode if any PayPal or Gemini key is set. | 2 |
| H2 | **Done Dec 22** (`frontend/src/demo/`). **Scenario picker.** A "Try a scenario" page with six cards. Each card fills in the send form in one click and shows a one-line hint for the next step ("Now switch to the guardian and decline it"). A banner on every screen says: "Public demo: fake PayPal, stored AI replies. See the real-sandbox runs." | 3 |
| H3 | **Done Dec 22.** Also fixed: stored replies used to match only in one order, so the public demo now judges against the seeded history only. **The three new scenarios.** Write them into `demo/scenarios.json`, store their AI replies in `demo/ai-cache/` (one live Gemini call each, made locally), and extend `scripts/demo_rehearsal.py` and the tests so all six play end to end in fake mode. Re-run both evaluation sets to show the engine is unchanged. | 2 |
| H4 | **Done Dec 22** (`backend/app/workspaces.py`, 18 tests). **Visitors kept apart** (Decision A): each visitor gets their own workspace, so two people trying it at once never see each other's payments. | 2 |
| H5 | **Done Dec 22**, except the "waking up" screen, which cannot work: a sleeping free-tier server cannot send any page. The README will say the first visit takes about 30-50 seconds instead. Also added: a rate limit on new workspaces, and browser security headers. **Hardening for a public server.** Screenshot upload accepts only the stored demo screenshot. Keep the existing rate limits, plus a cap on workspaces. Show a friendly "waking up, about 30 seconds" screen while the free tier starts. "Ask about your activity" only answers the stored questions. | 1 |
| H6 | **Done Dec 22.** Live at https://safepay-guardian-demo.onrender.com/ ; 24 browser checks passed there, logged in `test-runs/LOG.md`. The phone check was a phone-sized window in desktop Chrome, not a real phone. **Ship and check.** Deploy, play all six scenarios on a laptop and on a phone, put a "Try it live" link at the top of the README, and record the run with screenshots in `test-runs/LOG.md`. | 1 |
| | **Total** | **11** |

**Done when:** on a device that has never seen the project, the public URL plays all six scenarios to their end state with no instructions beyond the cards; two browsers at once don't see each other's payments; the deployment holds no secrets; and the README links to it.

**If time runs short:** cut scenario 6 first, then 5 (the original three still show every risk level). Never cut H4 or the "no secrets" check.

## 4. Roadmap (not scheduled)

Kept from the Dec 21 plan for later, roughly in order of value. Nothing here starts until the hosted demo ships and the user picks the next item.

| Item | What | Size |
|---|---|---|
| Demo mode with both sides on one screen | The sender and guardian side by side on wide screens, plus a "What PayPal saw" ledger built from the audit log | 3 h |
| Calm sender screen, measured accessibility | No countdown on the sender's screen; a high-contrast mode; Lighthouse on every page with the scores published | 2 h |
| Push alerts for the guardian | ntfy alert with signed, single-use, expiring Approve / Decline actions on the lock screen, through the same state machine | 5 h |
| Gentle questions, "trust them from now on" | Up to two tap-to-answer questions that can only raise the risk; read-aloud; trusting a payee when approving | 5 h |
| README and story rewrite | One memorable line, a GIF, three numbers above the fold; "Measured, not claimed"; half the length | 3 h |
| A 90-second portfolio video and GIFs | Recorded on the hosted demo | 2 h |
| Reliability and new metrics | A fallback across Gemini models; median decision time and questions per payment in the evaluation | 2 h |
| Interview prep update | New features, "how we compare to the winner", trade-offs | 1 h |
| Agent guard over MCP | AI agents pay through the hold. Needs our own angle (e.g. grounding applied to the page content the agent read), not a clone | 6-8 h |
| Payouts to a real recipient, signed webhooks | Needs real keys and a public URL; local only, through a tunnel, with a recorded proof | 8-10 h |
| Voice answers, other languages | Speech recognition is unreliable across browsers | 3-4 h |
| Rules the sender sets while calm | Settings screens for the sender's own rules | 3 h |

## Decisions

- **A. Keeping hosted-demo visitors apart. Agreed Dec 22:** a separate workspace for each visitor (a cookie selects their own SQLite file, deleted after an hour idle). Rejected: one shared database that resets every 30 minutes, because visitors would see and act on each other's payments.
- **B. Host. Agreed Dec 22:** Render's free tier (a Blueprint file, HTTPS, the same host the winner used). It sleeps after 15 idle minutes, which is fine for a demo; its disk is wiped on restart, which also suits a demo.
- **C. Originality.** Recommended: take the lessons, not the specifics: no copied persona, wording or features, and all text in our own words.
- **D. Hackathon record.** Recommended: tag the Nov 12 submission (`git tag hackathon-submission`) so the judged version stays distinguishable, and say so in the README.
