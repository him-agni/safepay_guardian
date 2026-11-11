# Video script: SafePay Guardian (target 2:45, hard limit 3:00)

The hackathon rules: **a public YouTube video under 3 minutes**, showing the project working on the PayPal sandbox, with **no third-party trademarks and no copyrighted music**. This script is a tight cut of [demo/README.md](../demo/README.md), which has the click-by-click for every scenario.

**The story in one line:** a scam that contains no scam words gets caught, a trusted person decides, PayPal's hold is voided and nothing is taken, and a real payment still goes through.

---

## 1. Before you record (10 minutes, once)

Use a **new PowerShell window** (old windows may still have `PAYPAL_MODE=fake` set from judge mode, which would silently switch the recording to the fake PayPal).

```powershell
# Terminal 1: the backend, on the REAL PayPal sandbox with the stored AI replies
cd "C:\dev\Paypal SafePay Guardian\backend"
Remove-Item Env:PAYPAL_MODE, Env:AI_PROVIDER -ErrorAction SilentlyContinue
$env:AI_CACHE_DIR="demo/ai-cache"; $env:DATABASE_PATH="data/demo.db"; $env:HOLD_TIMEOUT_SECONDS="120"
..\.venv\Scripts\python -m uvicorn app.main:create_app --factory --port 8000
```

```powershell
# Terminal 2: reset the demo (voids any open sandbox holds, seeds Margaret's history), then the web app
cd "C:\dev\Paypal SafePay Guardian"
$env:DATABASE_PATH="data/demo.db"
.\.venv\Scripts\python scripts\reset_demo.py
cd frontend
npm run dev
```

1. Open `http://localhost:8000/health` once: it must say `"mode":"sandbox"` for PayPal and `"mode":"hybrid"` for the AI.
2. **Dry run once** and reset again before the real take: `.\.venv\Scripts\python scripts\demo_rehearsal.py --runs 1`, then `scripts\reset_demo.py` again.
3. Two browser windows side by side: left **Sender** `http://localhost:5173/?demo#/send`, right **Guardian** `http://localhost:5173/#/guardian`. The `?demo` shows the one-click scenario buttons.
4. Browser zoom 110 to 125%, light theme, a clean profile or a private window, all other tabs and notifications closed. Windows: **Win + Alt + R** (Game Bar) or OBS. Record at 1080p, microphone on, **no background music**.
5. Keep the audio of the PayPal and AI vendors' *logos* off screen. Say "PayPal sandbox" and "an AI model"; the Devpost text names the tools.

If anything goes wrong mid-take, run `scripts\reset_demo.py` again and start over. Never record with a half-finished payment on screen.

---

## 2. The cut

| Time | On screen | Do | Say |
|---|---|---|---|
| **0:00** to 0:15 | Home page hero | Let the story loop run; move the mouse so the shield follows it | "Scammers don't break into accounts. They talk people into sending the money themselves. Payment apps see the payment, not the conversation behind it. SafePay Guardian adds a second look before money leaves." |
| **0:15** to 0:27 | Home: *How it works* | Scroll to the path of a payment | "Every payment is first *reserved* on PayPal, not taken. We read the payment and the message behind it. Everyday payments go straight through. Doubtful ones wait for someone you trust." |
| **0:27** to 0:52 | Sender window | Click **3. Polite 'bank' text**. Wait for "We read 3 messages…". Click **Send for check** | "Margaret gets a polite text from her bank asking her to move three hundred dollars to a protected account. No scary words. She adds a screenshot; the AI copies the messages word for word, and she checks them before sending." |
| **0:52** to 1:05 | Sender: *On hold* | Point at the highlighted words | "The payment is on hold. No money has been sent. She sees why, in plain words, with the suspicious words highlighted." |
| **1:05** to 1:35 | Guardian window | Open the payment. Show screenshot next to the text, the evidence labelled **AI** and **Rule**, the matched pattern. Click the suggested question *Did you speak to this person on the phone?* and **Send** | "Her son Daniel sees it in his queue. Every reason quotes her message, labelled rule or AI, next to the screenshot. He asks her a question in the app." |
| **1:35** to 1:50 | Sender, then Guardian | Sender types *No, it was a text message. It said it was from my bank.* and Sends. Guardian types the note, clicks **Decline and void** | "She answers. Daniel declines." |
| **1:50** to 2:05 | Guardian result, then Sender | Show *Payment not captured, authorization voided.* Scroll to the audit log and the PayPal authorization id. Switch to Sender: *Declined. No payment was taken.* | "On PayPal this is an authorization that was voided. Here is its ID and the audit log: authorized, then voided. Nothing was ever taken. Margaret sees it plainly." |
| **2:05** to 2:25 | Sender | Click **2. Legitimate contractor**, **Send for check**. Show the *Medium* warning, click **Yes, send it** | "It doesn't block everything. A real three-hundred-fifty-dollar deposit to a new contractor gets a warning, not a block. Margaret confirms and the payment is captured." |
| **2:25** to 2:42 | Guardian: Activity | Click the example question *High-risk payments that I declined*; point at the chips | "Daniel can look back at every case. He asks in plain English, and the AI turns it into filters. It can only filter the view. It can never move money." |
| **2:42** to 2:50 | Home hero, or the Insights page | Hold on one frame | "It runs on the PayPal sandbox with test money. A second look before money leaves." |

That is about 370 words of narration. Read it aloud once with a timer before recording; if you run over 2:50, use the cut list.

### Cut list, in order, if you are over time
1. Drop the Activity question (2:25 to 2:42). 
2. Shorten the home page intro to the first sentence only.
3. Skip the audit log scroll and just read the authorization id.

### Optional add, only if you finish under 2:30
Show the *Insights* tab for 5 seconds, or briefly say: "If the AI is ever unavailable, the safety rules still check the payment, the screen says so, and a payment to a new person still asks for confirmation."

---

## 3. Things not to do on camera

- Do not show `.env`, a terminal with keys, or the PayPal developer dashboard with credentials.
- Do not say or show third-party brand names in the messages (the demo text is already brand-free). No logos, no music.
- Do not claim it is production-ready or stops real fraud. Say it is a working prototype on the sandbox. The README states the limits honestly; the video should not contradict it.

## 4. After recording

1. Watch it once at full speed. Check the length (**under 3:00**), that the audio is clear and no secrets are visible.
2. Upload to YouTube, visibility **Public** (not Unlisted). Suggested title: *SafePay Guardian: a second look before money leaves (PayPal AI Hackathon)*.
3. Description: one sentence on what it does, the GitHub link, "PayPal sandbox, test money only".
4. Add the YouTube link to the Devpost submission, and to the README under the hero image.
5. Run `scripts\reset_demo.py` once more so your local demo is clean.
