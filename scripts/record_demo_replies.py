"""Store Gemini's reply for every demo scenario, exactly as the public demo will ask for it.

The public demo judges each payment against Margaret's seeded history only, so every scenario must be stored in
that state: this script plays each one in a fresh, freshly seeded database (fake PayPal, nothing else in it), with
live Gemini behind the stored-replies folder. A scenario already stored costs no call. It prints each result and
fails if a level or status is not what demo/scenarios.json expects.

Needs GEMINI_API_KEY in .env (one call per scenario not yet stored). From the repo root:
  PYTHONIOENCODING=utf-8 .venv/Scripts/python scripts/record_demo_replies.py
  PYTHONIOENCODING=utf-8 .venv/Scripts/python scripts/record_demo_replies.py --only new-phone fake-approval
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import demo  # noqa: E402
from app.config import Settings  # noqa: E402
from app.paypal import FakePayPal  # noqa: E402
from app.risk.engine import build_assessor  # noqa: E402
from app.state import PaymentService  # noqa: E402

SCENARIOS = json.loads((ROOT / "demo" / "scenarios.json").read_text(encoding="utf-8"))["scenarios"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="*", help="scenario ids to play (default: all)")
    args = parser.parse_args()

    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        for sc in SCENARIOS:
            if args.only and sc["id"] not in args.only:
                continue
            folder = Path(tmp) / sc["id"]
            settings = Settings(paypal_mode="fake", ai_provider="gemini", ai_cache_dir="demo/ai-cache",
                                database_path=str(folder / "demo.db"), upload_dir=str(folder / "uploads"),
                                sweeper_interval_seconds=0)
            if not settings.ai_configured:
                sys.exit("GEMINI_API_KEY is not set in .env")
            service = PaymentService(settings, FakePayPal(), build_assessor(settings))
            demo.reset(service.db_path)

            message, screenshot_id = sc["message"], None
            if sc.get("screenshot"):
                image = base64.b64encode((ROOT / sc["screenshot"]).read_bytes()).decode()
                shot = service.read_screenshot(image, "image/png")
                screenshot_id = shot["screenshot_id"]
                if shot["read"]:
                    message = shot["text"]
            payment, _ = service.create_or_replay(
                payee_name=sc["payee"], payee_email=None, amount_cents=round(float(sc["amount"]) * 100),
                note=sc["note"], message_text=message, screenshot_id=screenshot_id, idempotency_key=None)
            risk = payment["risk"]
            cached = risk["components"].get("ai_cached")
            ok = (payment["status"] == sc["expect"]["status"] and risk["level"] == sc["expect"]["level"]
                  and risk["mode"] == "hybrid")
            failures += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {sc['id']}: {payment['status']} / {risk['level']} / {risk['mode']}"
                  f" ({'stored reply' if cached else 'live call, now stored' if risk['mode'] == 'hybrid' else 'live call failed'})"
                  + ("" if risk["mode"] == "hybrid" else f": {risk.get('ai_error')}"))
            print(f"     {risk['summary']}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
