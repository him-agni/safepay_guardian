"""SafePay Guardian FastAPI app.

Only this backend talks to PayPal and the AI model. The React screens poll it every 3 seconds.
"""

from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from datetime import date
from typing import Optional

from fastapi import Depends, FastAPI, Header, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import activity_query
from .config import Settings, get_settings
from .models import AssessRequest, CreatePaymentRequest, DecisionRequest, MessageRequest, ScreenshotRequest
from .paypal import PaymentGateway, build_gateway
from .ratelimit import RateLimiter, TooManyRequests
from .risk.engine import build_assessor
from .risk.types import Assessor
from .state import SCREENSHOT_MEDIA, PaymentError, PaymentService
from .workspaces import COOKIE as WORKSPACE_COOKIE
from .workspaces import WorkspaceManager

log = logging.getLogger("safepay")

# The largest legitimate request is a screenshot: at most 4 MB of image, about 5.4 MB as base64 in JSON.
MAX_BODY_BYTES = 8_000_000


def _too_large() -> JSONResponse:
    return JSONResponse(status_code=413, content={
        "error": "too_large", "message": "That request is too large. Screenshots must be under 4 MB."})


class BodySizeLimit:
    """Refuse oversized request bodies before they are read into memory (pure ASGI, so streaming works)."""

    def __init__(self, app, max_bytes: int = MAX_BODY_BYTES) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        length = dict(scope.get("headers") or []).get(b"content-length")
        if length is not None and (not length.isdigit() or int(length) > self.max_bytes):
            return await _too_large()(scope, receive, send)
        seen = 0
        tripped = False  # a body sent without a Content-Length turned out to be over the limit
        answered = False

        async def limited_receive():
            nonlocal seen, tripped
            if tripped:
                return {"type": "http.request", "body": b"", "more_body": False}
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > self.max_bytes:
                    # Stop reading and give the app an empty body. The framework would turn an error raised here
                    # into a 400, so the 413 is sent in place of whatever the app answers.
                    tripped = True
                    return {"type": "http.request", "body": b"", "more_body": False}
            return message

        async def guarded_send(message):
            nonlocal answered
            if not tripped:
                return await send(message)
            if not answered:
                answered = True
                await _too_large()(scope, receive, send)

        return await self.app(scope, limited_receive, guarded_send)


class StripApiPrefix:
    """Serve the API under /api as well, the same paths the Vite dev server forwards, so the built frontend works
    unchanged when this app serves it."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and (scope["path"] == "/api" or scope["path"].startswith("/api/")):
            path = scope["path"][4:] or "/"
            scope = {**scope, "path": path, "raw_path": path.encode()}
        return await self.app(scope, receive, send)


def create_app(
    settings: Settings | None = None,
    *,
    gateway: PaymentGateway | None = None,
    assessor: Assessor | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    gateway = gateway or build_gateway(settings)
    assessor = assessor or build_assessor(settings)
    # The public demo gives every visitor a workspace of their own; otherwise there is one service and one database.
    workspaces = WorkspaceManager(settings, assessor) if settings.public_demo else None
    service = None if workspaces is not None else PaymentService(settings, gateway, assessor)
    health_cache: dict = {"at": 0.0, "paypal_reachable": None, "ai_reachable": None}
    ai_provider = getattr(assessor, "provider", None)
    limiter = RateLimiter({
        "payments": settings.rate_limit_payments,
        "screenshots": settings.rate_limit_screenshots,
        "ai_checks": settings.rate_limit_ai_checks,
        "messages": settings.rate_limit_messages,
        "workspaces": settings.rate_limit_workspaces,
    })

    async def sweeper() -> None:
        while True:
            await asyncio.sleep(settings.sweeper_interval_seconds)
            try:
                await asyncio.to_thread(workspaces.sweep_all if workspaces is not None else service.sweep)
            except Exception:  # keep the loop alive; the next tick retries
                log.exception("sweep failed")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if service is not None:
            await asyncio.to_thread(service.recover)
        task = asyncio.create_task(sweeper()) if settings.sweeper_interval_seconds > 0 else None
        yield
        if task:
            task.cancel()

    app = FastAPI(title="SafePay Guardian", version="0.2.0", lifespan=lifespan)
    app.state.service = service
    app.state.workspaces = workspaces
    if settings.frontend_path:
        app.add_middleware(StripApiPrefix)
    app.add_middleware(BodySizeLimit)

    def get_service(request: Request) -> PaymentService:
        if workspaces is None:
            return service
        if not workspaces.exists(request.state.workspace):
            # Making a workspace costs a database: limit how fast one address can make them, so a script cannot
            # fill the demo and lock real visitors out.
            limiter.check("workspaces", request.client.host if request.client else "unknown")
        return workspaces.get(request.state.workspace)

    if settings.frontend_path:
        @app.middleware("http")
        async def browser_headers(request: Request, call_next):
            """Standard protections for a public site, and long caching for the frontend's fingerprinted files."""
            response = await call_next(request)
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("X-Frame-Options", "DENY")
            response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
            path = request.url.path
            if path.startswith("/assets/") and response.status_code == 200:
                response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            elif path in ("/", "/index.html"):
                response.headers["Cache-Control"] = "no-cache"
            return response

    if workspaces is not None:
        @app.middleware("http")
        async def workspace_cookie(request: Request, call_next):
            """Give a new visitor a signed workspace id; the workspace itself is made on their first API call."""
            workspace_id = request.cookies.get(WORKSPACE_COOKIE)
            fresh = not workspaces.is_valid(workspace_id)
            if fresh:
                workspace_id = workspaces.new_id()
            request.state.workspace = workspace_id
            response = await call_next(request)
            if fresh:
                response.set_cookie(WORKSPACE_COOKIE, workspace_id, max_age=int(settings.workspace_idle_seconds) * 24,
                                    httponly=True, samesite="lax", secure=request.url.scheme == "https")
            return response
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(PaymentError)
    async def payment_error(_: Request, exc: PaymentError) -> JSONResponse:
        headers = {"Retry-After": str(exc.retry_after)} if isinstance(exc, TooManyRequests) else None
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.code, "message": exc.message, "payment": exc.payment},
            headers=headers,
        )

    @app.get("/health")
    def health() -> dict:
        """Configuration state plus cached PayPal and AI reachability checks. Never returns secret values."""
        if time.monotonic() - health_cache["at"] > 60:
            health_cache["paypal_reachable"] = gateway.check()
            health_cache["ai_reachable"] = ai_provider.check() if ai_provider is not None else False
            health_cache["at"] = time.monotonic()
        return {
            "status": "ok",
            "sandbox_only": settings.sandbox_only,
            "paypal": {
                "mode": settings.paypal_mode,
                "configured": settings.paypal_configured,
                "reachable": health_cache["paypal_reachable"],
            },
            "ai": {
                "provider": settings.ai_provider,
                "configured": ai_provider is not None,
                "model": getattr(ai_provider, "model", None),
                "reachable": health_cache["ai_reachable"],
                "mode": ("replay" if settings.ai_provider == "replay" else "hybrid")
                if ai_provider is not None and health_cache["ai_reachable"] else "rules_only",
            },
            "hold_timeout_seconds": settings.hold_timeout_seconds,
            "public_demo": settings.public_demo,
        }

    @app.post("/payments", status_code=201, dependencies=[Depends(limiter.dependency("payments"))])
    def create_payment(
        body: CreatePaymentRequest, response: Response, svc: PaymentService = Depends(get_service),
        idempotency_key: Optional[str] = Header(default=None, pattern=r"^[A-Za-z0-9_-]{8,64}$"),
    ) -> dict:
        """Run the risk engine, authorize on PayPal, then capture, warn or hold by risk level.

        Send an Idempotency-Key header (one per intended payment). Sending the same request again returns the
        first payment (200, Idempotent-Replayed: true) instead of creating another.
        """
        payment, replayed = svc.create_or_replay(
            payee_name=body.payee_name, payee_email=body.payee_email, amount_cents=body.amount_cents,
            note=body.note, message_text=body.message_text, screenshot_id=body.screenshot_id,
            idempotency_key=idempotency_key,
        )
        if replayed:
            response.status_code = 200
            response.headers["Idempotent-Replayed"] = "true"
        return payment

    @app.get("/payments")
    def list_payments(
        status: Optional[str] = Query(default=None, max_length=200),
        queue: Optional[str] = Query(default=None, max_length=20),
        limit: int = Query(default=200, ge=1, le=500),
        svc: PaymentService = Depends(get_service),
    ) -> dict:
        statuses = [s.strip().upper() for s in status.split(",")] if status else None
        return {"payments": svc.list_payments(statuses=statuses, queue=queue, limit=limit)}

    @app.post("/activity/ask", dependencies=[Depends(limiter.dependency("ai_checks"))])
    def ask_activity(body: activity_query.AskRequest, svc: PaymentService = Depends(get_service)) -> dict:
        """Turn a plain-English question into validated filters for the activity grid (read-only)."""
        result = activity_query.ask(ai_provider, body, date.today())
        if settings.public_demo and result.error and not result.cached:
            # No stored reply for this question, and the public demo has no live AI: say so plainly.
            result.error = ("In this public demo the live AI is off, so only the example questions can be answered. "
                            "Please use the filters or preset views for anything else.")
        svc._event(None, "guardian", "activity.asked", {
            "question": body.question, "filters": len(result.filters), "ignored": len(result.ignored),
            "error": result.error is not None, "cached": result.cached, "latency_ms": result.latency_ms,
        })
        return result.as_dict()

    @app.post("/screenshots", dependencies=[Depends(limiter.dependency("screenshots"))])
    def read_screenshot(body: ScreenshotRequest, svc: PaymentService = Depends(get_service)) -> dict:
        """Save a screenshot of the conversation and transcribe it for the sender to confirm."""
        return svc.read_screenshot(body.image_base64, body.mime_type)

    @app.get("/screenshots/{screenshot_id}")
    def get_screenshot(screenshot_id: str, svc: PaymentService = Depends(get_service)) -> FileResponse:
        path = svc.screenshot_file(screenshot_id)
        return FileResponse(path, media_type=SCREENSHOT_MEDIA[path.suffix.lstrip(".")],
                            headers={"Cache-Control": "private, max-age=86400"})

    @app.get("/stats")
    def stats(svc: PaymentService = Depends(get_service)) -> dict:
        """Counts and totals for the guardian's Insights cards (seeded history excluded)."""
        return svc.stats()

    @app.get("/payments/{payment_id}")
    def get_payment(payment_id: str, svc: PaymentService = Depends(get_service)) -> dict:
        return svc.get_payment(payment_id)

    def _action(name: str, doc: str):
        def handler(payment_id: str, body: Optional[DecisionRequest] = None,
                    svc: PaymentService = Depends(get_service)) -> dict:
            return svc.act(payment_id, name, note=body.note if body else None)

        handler.__doc__ = doc
        handler.__name__ = f"{name}_payment"
        app.post(f"/payments/{{payment_id}}/{name}")(handler)

    _action("confirm", "Sender confirms a medium-risk warning, which captures.")
    _action("cancel", "Sender cancels a warned or held payment, which voids.")
    _action("approve", "Guardian approves a held payment, which captures (idempotent).")
    _action("decline", "Guardian declines a held payment, which voids (idempotent).")
    _action("retry", "Guardian retries a failed capture or void.")

    @app.post("/assess", dependencies=[Depends(limiter.dependency("ai_checks"))])
    def assess(body: AssessRequest, svc: PaymentService = Depends(get_service)) -> dict:
        """Run the risk engine on a message (and optional payment details) without creating a payment."""
        return svc.assess_only(message_text=body.message_text, note=body.note,
                                   amount_cents=body.amount_cents, payee_name=body.payee_name)

    @app.post("/payments/{payment_id}/messages", status_code=201,
              dependencies=[Depends(limiter.dependency("messages"))])
    def add_message(payment_id: str, body: MessageRequest, svc: PaymentService = Depends(get_service)) -> dict:
        return svc.add_message(payment_id, body.from_role, body.body)

    if settings.frontend_path:
        # Last, so every API route above wins. The screens use hash routes (#/send), so no fallback page is needed.
        app.mount("/", StaticFiles(directory=settings.frontend_path, html=True), name="frontend")

    return app


# Run with: uvicorn app.main:create_app --factory --port 8000
# (a factory, so importing this module in tests never touches the real database or PayPal)
