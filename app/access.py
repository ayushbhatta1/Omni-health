"""Process-local access and admission controls for a single-worker research lab."""

import hmac
import os
import time
from collections import deque

from starlette.datastructures import Headers
from starlette.responses import JSONResponse


class ResearchAccess:
    def __init__(self, app):
        self.app = app
        self.starts = {"summary": deque(), "raw": deque()}
        self.active = 0

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "").rstrip("/")
        protected = path == "/session" or path == "/analyze" or path.startswith("/analyze/")
        if scope["type"] != "http" or not protected or scope["method"] == "OPTIONS":
            return await self.app(scope, receive, send)
        raw = path == "/analyze"
        summary = os.getenv("OMNI_ACCESS_TOKEN", "").strip()
        expected = os.getenv("OMNI_RAW_TOKEN", "").strip() if raw else summary

        async def reject(status, detail, headers=None):
            response = JSONResponse({"detail": detail}, status, headers=headers)
            await response(scope, receive, send)

        if len(expected) < 32 or (raw and expected == summary):
            return await reject(503, "The operator must configure access for this research mode.")
        scheme, _, token = Headers(scope=scope).get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not hmac.compare_digest(expected.encode(), token.encode()):
            return await reject(401, "Research access is required.", {"WWW-Authenticate": "Bearer"})
        if path == "/session":
            return await self.app(scope, receive, send)

        now = time.monotonic()
        starts = self.starts["raw" if raw else "summary"]
        while starts and starts[0] <= now - 60:
            starts.popleft()
        if len(starts) >= int(os.getenv("OMNI_REQUESTS_PER_MINUTE", "24")):
            return await reject(429, "Research request quota reached.", {"Retry-After": "60"})
        # Bound uploads before parsing too. Existing inference slots guard CPU and GPU work.
        if self.active >= 8:
            return await reject(503, "Research intake is busy.", {"Retry-After": "5"})
        self.active += 1
        starts.append(now)
        try:
            return await self.app(scope, receive, send)
        finally:
            self.active -= 1
