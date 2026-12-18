"""Temporary, individually revocable credentials for the MCP endpoint."""

import hashlib
import hmac
import json
import os
import re
import time

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


_CONFIG_NAME = "LLX_BEARER_TOKEN_HASHES"
_TOKEN_FORMAT = re.compile(rb"[A-Za-z0-9_-]{43}")
_DIGEST_FORMAT = re.compile(r"[a-f0-9]{64}")


def load_token_hashes() -> tuple[tuple[str, int], ...]:
    """Read token digests and Unix expiry times from the deployment secret."""
    try:
        records = json.loads(os.environ.get(_CONFIG_NAME, ""))
    except ValueError:
        raise ValueError(f"{_CONFIG_NAME} must be a JSON object.") from None

    if not isinstance(records, dict):
        raise ValueError(f"{_CONFIG_NAME} must be a JSON object.")

    tokens = []
    for record in records.values():
        if not isinstance(record, dict):
            raise ValueError("Each token record must be an object.")
        digest, expiry = record.get("sha256"), record.get("expires_at")
        if not isinstance(digest, str) or not _DIGEST_FORMAT.fullmatch(digest):
            raise ValueError("Each token record must have a lowercase SHA-256 digest.")
        if type(expiry) is not int or expiry <= 0:
            raise ValueError("Each token record must have a positive Unix expiry time.")
        tokens.append((digest, expiry))

    return tuple(tokens)


class BearerAuthentication:
    def __init__(self, app: ASGIApp, token_hashes: tuple[tuple[str, int], ...]):
        self.app = app
        self.token_hashes = token_hashes

    def _is_authorized(self, scope: Scope) -> bool:
        authorization = [value for name, value in scope["headers"] if name == b"authorization"]
        if len(authorization) != 1:
            return False

        scheme, _, token = authorization[0].partition(b" ")
        if scheme.lower() != b"bearer" or not _TOKEN_FORMAT.fullmatch(token):
            return False

        digest = hashlib.sha256(token).hexdigest()
        now = time.time()
        return any(
            hmac.compare_digest(digest, stored) and now < expiry
            for stored, expiry in self.token_hashes
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and not self._is_authorized(scope):
            response = JSONResponse(
                {"error": "A valid LLX bearer token is required."},
                status_code=401,
                headers={"WWW-Authenticate": 'Bearer realm="llx-skills"', "Cache-Control": "no-store"},
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)
