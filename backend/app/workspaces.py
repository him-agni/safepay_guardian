"""Visitor workspaces for the public demo.

The hosted demo has no login, and two visitors trying it at the same time must never see or act on each other's
payments. So each visitor gets a workspace of their own: a small SQLite database (seeded with Margaret's history),
an uploads folder and a fake PayPal, behind a PaymentService exactly like the local app's.

A visitor is recognised by a cookie holding a workspace id that this server minted and signed. The signing key is
made fresh at every start, so ids from before a restart (when the disk was wiped anyway) are simply replaced.
Workspaces are created on the visitor's first API call, deleted after an idle hour, and capped in number.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import shutil
import threading
import time
from dataclasses import dataclass
from typing import Callable

from . import demo
from .config import Settings
from .paypal import PaymentGateway, build_gateway
from .risk.types import Assessor
from .state import PaymentError, PaymentService

log = logging.getLogger("safepay.workspaces")

COOKIE = "safepay_workspace"
# A workspace that has been quiet this long may make room for a new visitor when the cap is reached.
EVICT_WHEN_FULL_AFTER_SECONDS = 300.0


class DemoBusy(PaymentError):
    status_code = 503
    code = "demo_busy"


@dataclass
class Workspace:
    id: str
    service: PaymentService
    last_seen: float


class WorkspaceManager:
    def __init__(
        self,
        settings: Settings,
        assessor: Assessor,
        *,
        gateway_factory: Callable[[Settings], PaymentGateway] = build_gateway,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.settings = settings
        self.assessor = assessor
        self.gateway_factory = gateway_factory
        self.root = settings.workspace_path
        self._clock = clock
        self._key = secrets.token_bytes(32)
        self._spaces: dict[str, Workspace] = {}
        self._lock = threading.Lock()
        # Workspaces from an earlier run belong to cookies this run cannot verify: start empty.
        shutil.rmtree(self.root, ignore_errors=True)
        self.root.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ ids

    def _sign(self, token: str) -> str:
        return hmac.new(self._key, token.encode(), hashlib.sha256).hexdigest()[:24]

    def new_id(self) -> str:
        token = secrets.token_hex(12)
        return f"{token}.{self._sign(token)}"

    def is_valid(self, workspace_id: str | None) -> bool:
        """True only for ids this server minted since it started (so the id is also safe as a folder name)."""
        if not workspace_id or workspace_id.count(".") != 1:
            return False
        token, signature = workspace_id.split(".")
        if len(token) != 24 or not all(c in "0123456789abcdef" for c in token):
            return False
        return hmac.compare_digest(signature, self._sign(token))

    def _folder_name(self, workspace_id: str) -> str:
        return workspace_id.split(".")[0]

    # ------------------------------------------------------------------ lookup

    def get(self, workspace_id: str) -> PaymentService:
        """The visitor's service, creating and seeding the workspace on first use."""
        if not self.is_valid(workspace_id):
            raise ValueError("unsigned workspace id")
        now = self._clock()
        with self._lock:
            space = self._spaces.get(workspace_id)
            if space is None:
                self._evict_idle(now)
                if len(self._spaces) >= self.settings.max_workspaces and not self._evict_quietest(now):
                    raise DemoBusy("The demo is busy right now. Please try again in a few minutes.")
                space = self._create(workspace_id, now)
            space.last_seen = now
            return space.service

    def exists(self, workspace_id: str) -> bool:
        return workspace_id in self._spaces

    def __len__(self) -> int:
        return len(self._spaces)

    def services(self) -> list[PaymentService]:
        with self._lock:
            return [space.service for space in self._spaces.values()]

    # ------------------------------------------------------------------ background work

    def sweep_all(self) -> None:
        """Run each workspace's sweeper (holds that time out are voided), then delete idle workspaces."""
        for service in self.services():
            try:
                service.sweep()
            except Exception:  # one broken workspace must not stop the others
                log.exception("workspace sweep failed")
        with self._lock:
            self._evict_idle(self._clock())

    # ------------------------------------------------------------------ internals (lock held)

    def _create(self, workspace_id: str, now: float) -> Workspace:
        folder = self.root / self._folder_name(workspace_id)
        settings = self.settings.model_copy(update={
            "database_path": str(folder / "safepay.db"),
            "upload_dir": str(folder / "uploads"),
        })
        service = PaymentService(settings, self.gateway_factory(settings), self.assessor)
        demo.reset(service.db_path)
        space = Workspace(workspace_id, service, now)
        self._spaces[workspace_id] = space
        log.info("workspace created (%d open)", len(self._spaces))
        return space

    def _evict(self, workspace_id: str) -> None:
        self._spaces.pop(workspace_id, None)
        shutil.rmtree(self.root / self._folder_name(workspace_id), ignore_errors=True)

    def _evict_idle(self, now: float) -> None:
        for workspace_id in [w.id for w in self._spaces.values()
                             if now - w.last_seen > self.settings.workspace_idle_seconds]:
            self._evict(workspace_id)

    def _evict_quietest(self, now: float) -> bool:
        quiet = [w for w in self._spaces.values() if now - w.last_seen > EVICT_WHEN_FULL_AFTER_SECONDS]
        if not quiet:
            return False
        self._evict(min(quiet, key=lambda w: w.last_seen).id)
        return True
