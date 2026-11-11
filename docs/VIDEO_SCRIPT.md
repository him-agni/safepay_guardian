# Video plan: SafePay Guardian (2:50, hard limit 3:00)

The hackathon rules: **a public YouTube video under 3 minutes**, showing the project working on the PayPal sandbox, with **no third-party trademarks and no copyrighted music**. The click-by-click for each scenario is in [demo/README.md](../demo/README.md); this file is the cut, the commands and the narration.

**The story in one line:** a scam with no scary words is caught, a trusted person decides, PayPal's hold is voided and nothing is taken, a real payment still goes through, and the guardian can look back with AG Grid and AG Charts.

**What the video must show** (each is in the timeline below):

| Topic | Where |
|---|---|
| **PayPal:** authorize (the hold), void, capture, request ids, the authorization id and audit log, every authorization read back | 0:10, 0:20, 0:44, 1:12, 2:20 |
| **AI (Gemini):** reads a screenshot, risk analysis with quoted evidence, plain-English question to grid filters | 0:20, 0:44, 1:28 |
| **AG Grid Community:** live status flash, preset views, evidence tooltips, pinned totals, CSV report | 1:12, 1:28 |
| **AG Charts Community:** payments over time, top scam categories, flagged recipients, table view | 1:56 |

---

## 1. How to record

- **Tool:** OBS Studio, or the Windows Game Bar (Win + Alt + R). 1080p, 30 fps, **no background music**.
- **Easiest method:** record the screen **silently in short clips**, then record the voice-over afterwards while watching them, and join everything in Clipchamp (free in Windows 11). A bad line then costs one retake, not the whole video, and your clicks stay clean.
- **Screen:** two browser windows side by side, **Sender** on the left and **Guardian** on the right. Browser zoom 110 to 125%, light theme, a private window, every other tab and notification closed. Turn on the Windows mouse-pointer highlight.
- **Captions:** add automatic captions in the editor. Many judges watch muted.
- **Speak** at a calm pace. If a scene runs long, speed that clip up 2x (the guardian chat is the usual one).

### Set up the demo (10 minutes, once)

Use a **new PowerShell window**. An old one may still have `PAYPAL_MODE=fake` set from judge mode, which would silently turn the recording into a fake-PayPal run.

```powershell
# Terminal 1: the backend, on the REAL PayPal sandbox, with the stored AI replies
cd "C:\dev\Paypal SafePay Guardian\backend"
Remove-Item Env:PAYPAL_MODE, Env:AI_PROVIDER -ErrorAction SilentlyContinue
$env:AI_CACHE_DIR="demo/ai-cache"; $env:DATABASE_PATH="data/demo.db"; $env:HOLD_TIMEOUT_SECONDS="120"
..\.venv\Scripts\python -m uvicorn app.main:create_app --factory --port 8000
```

```powershell
# Terminal 2: reset the demo (voids open sandbox holds, seeds Margaret's history), then the web app
cd "C:\dev\Paypal SafePay Guardian"
$env:DATABASE_PATH="data/demo.db"
.\.venv\Scripts\python scripts\reset_demo.py
cd frontend
npm run dev
```

1. Open `http://localhost:8000/health`. It must show `"mode":"sandbox"` for PayPal and `"mode":"hybrid"` for the AI.
2. Left window: `http://localhost:5173/?demo#/send` (the `?demo` shows the one-click scenario buttons). Right window: `http://localhost:5173/#/guardian`.
3. **Run the proof first** (see section 2), then run `scripts\reset_demo.py` again so the demo starts clean.
4. If anything goes wrong mid-take, run `scripts\reset_demo.py` and start that clip again. Never record with a half-finished payment on screen.

---

## 2. Tests to show on screen

| When | Test | Expected result |
|---|---|---|
| **0:20** | **Test 1:** a scam with no scary words (demo button 3, the screenshot) | High risk, on hold, then declined and voided |
| **1:12** | **Test 2:** a real $350 deposit to a new contractor (demo button 2) | Medium warning, then confirmed and captured |
| **2:20** | **Proof,** run beforehand and shown as a terminal still | `pytest` shows 206 passed; `npm test` shows 75 passed; `demo_rehearsal.py --runs 1` ends with "PayPal cross-check ... REHEARSAL PASSED" |

Commands for the proof (run in a third terminal before recording, leave the output on screen to capture):

```powershell
cd "C:\dev\Paypal SafePay Guardian\backend";  ..\.venv\Scripts\python -m pytest -q
cd ..\frontend;                               npm test
cd ..; $env:DATABASE_PATH="data/demo.db";     .\.venv\Scripts\python scripts\demo_rehearsal.py --runs 1
.\.venv\Scripts\python scripts\reset_demo.py   # then reset again before the real take
```

---

## 3. What to record (screen)

| Time | Screen and actions |
|---|---|
| **0:00 to 0:10** | Home hero. Move the mouse so the shield follows it. |
| **0:10 to 0:20** | Scroll to **How it works** and the path of a payment. |
| **0:20 to 0:44** | Sender: click **3. Polite 'bank' text**, wait for "We read 3 messages", click **Send for check**, show **On hold** with the highlighted words. |
| **0:44 to 1:12** | Guardian: open the payment. Point at the screenshot, the **AI** and **Rule** labels and the scam pattern. Click the suggested question *Did you speak to this person on the phone?* and **Send**; sender answers *No, it was a text message. It said it was from my bank.*; click **Decline and void**. Scroll to the PayPal authorization id and the audit log. |
| **1:12 to 1:28** | Switch the Guardian window to **Activity**. In the sender window click **2. Legitimate contractor**, **Send for check**, then **Yes, send it**. The Status cell flashes in the grid. |
| **1:28 to 1:56** | Activity grid: click the presets *Stopped (not captured)*, then *High risk*, then *All* (do **not** use *Needs a decision*: nothing is waiting by now, so it would be empty). Hover an evidence cell, point at the pinned totals row, click the example question *High-risk payments that I declined* and show the two chips, click **Download report (CSV)**. |
| **1:56 to 2:20** | **Insights:** the stat tiles, then the three charts (payments over time, top scam categories, flagged recipients). Click **Show as a table** once. |
| **2:20 to 2:34** | The terminal stills from section 2, then the evaluation table in the README. |
| **2:34 to 2:50** | A quick dark-mode flip, then the home page. End on a text card with the GitHub address. |

---

## 4. What to say (narration, about 360 words)

| Time | Narration |
|---|---|
| **0:00 to 0:10** | "Scammers don't hack accounts. They talk people into paying. Apps see the payment, not the conversation. SafePay Guardian adds a second look before money leaves." |
| **0:10 to 0:20** | "Each payment is reserved on PayPal, not taken. Rules and AI read the message. Low goes through, medium asks the sender, high waits for a guardian." |
| **0:20 to 0:44** | "Test one: a scam with no scary words. Margaret gets a polite text from her bank: move three hundred dollars to a protected account. She adds a screenshot. Gemini copies the messages word for word, and she checks them. PayPal authorizes the payment. The money is reserved, not taken, and it's on hold." |
| **0:44 to 1:12** | "Her son Daniel sees the evidence. Every AI reason quotes her message, labelled AI or rule, next to the screenshot. He asks, she answers, he declines. That voids the PayPal authorization, and nothing is taken. Here is the authorization ID and the audit log. Every PayPal call carries a request ID, so a retry can never charge twice." |
| **1:12 to 1:28** | "Test two: a real three-hundred-fifty-dollar deposit to a new contractor. Not blocked, just a warning. Margaret confirms, PayPal captures, and watch the grid update live." |
| **1:28 to 1:56** | "Daniel's case log is built with AG Grid Community. Cells flash on live changes. Preset views filter in one click. Hover shows the quoted evidence. A pinned row totals the view, and one click exports a report. He can also just ask: Gemini turns a plain-English question into validated, read-only filters." |
| **1:56 to 2:20** | "Insights uses AG Charts Community: payments over time by outcome, top scam categories, and the recipients flagged most. Each has a table view. We say 'held from capture', not 'money saved', because we can't prove each one was fraud." |
| **2:20 to 2:34** | "On sixty-nine unseen test cases, all forty-six scams were flagged and none of seventeen everyday payments was held. Two hundred six backend tests, seventy-five frontend, and every PayPal authorization read back and checked." |
| **2:34 to 2:50** | "It's a sandbox prototype: no real login yet, and rules alone miss some scams, which is why the AI and a human matter. SafePay Guardian: a second look before money leaves." |

Read it aloud once with a timer before recording.

### If you run over 3:00, cut in this order
1. The dark-mode flip and the CSV mention.
2. The second sentence of the Insights line.
3. The audit-log scroll (just read out the authorization id).

---

## 5. Do not forget

1. **Say the prize technologies aloud:** PayPal authorize, capture and void, **AG Grid Community** and **AG Charts Community**, and put them in the YouTube description too. Say the names, but do not show logos or brand screens (the rules ban third-party trademarks).
2. **Disclose the stored AI replies** in the description: "Recorded with stored Gemini replies so the recording does not depend on free-tier limits; the same prompts run live." Otherwise it can look faked.
3. **Show a legitimate payment going through.** Test 2 does this; it shows the product protects without blocking.
4. **Keep the honest limits** in the last 16 seconds. They match the README.
5. **Captions on**, for muted viewers.
6. **Never show** `.env`, a terminal with keys, or a PayPal developer page with credentials.
7. **Do not claim** it is production-ready or stops real fraud. It is a working prototype on the sandbox.

## 6. After recording

1. Watch it once at full speed. Check the length (**under 3:00**), the audio, and that no secret is visible.
2. Upload to YouTube with visibility **Public** (not Unlisted). Suggested title: *SafePay Guardian: a second look before money leaves (PayPal AI Hackathon)*.
3. Description: one sentence on what it does, the GitHub link, "PayPal sandbox, test money only", the technologies (PayPal Orders and Payments, Gemini, AG Grid Community, AG Charts Community), and the stored-replies note.
4. Add the YouTube link to the Devpost submission and, once you have it, to the README under the hero image.
5. Run `scripts\reset_demo.py` once more so your local demo is clean.
