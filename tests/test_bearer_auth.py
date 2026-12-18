import hashlib
import json
import secrets
import time
import unittest
from unittest.mock import patch

from mcp.server.fastmcp import FastMCP
from starlette.testclient import TestClient

from server.bearer_auth import BearerAuthentication, load_token_hashes


class BearerAuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.active_token = secrets.token_urlsafe(32)
        self.expired_token = secrets.token_urlsafe(32)
        self.expires_at = int(time.time()) + 3_600

    def make_client(self, records):
        with patch.dict("os.environ", {"LLX_BEARER_TOKEN_HASHES": json.dumps(records)}):
            token_hashes = load_token_hashes()
        mcp = FastMCP("auth-test", stateless_http=True, json_response=True)
        app = mcp.streamable_http_app()
        app.add_middleware(BearerAuthentication, token_hashes=token_hashes)
        return TestClient(app, base_url="http://127.0.0.1:8000")

    @staticmethod
    def record(token, expires_at):
        return {"sha256": hashlib.sha256(token.encode()).hexdigest(), "expires_at": expires_at}

    @staticmethod
    def initialize(client, token=None):
        headers = {"Accept": "application/json, text/event-stream"}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        return client.post("/mcp", headers=headers, json={
            "jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "auth-test", "version": "1.0"},
            },
        })

    def test_rejects_missing_invalid_and_expired_tokens(self):
        records = {
            "active": self.record(self.active_token, self.expires_at),
            "expired": self.record(self.expired_token, 1),
        }
        with self.make_client(records) as client:
            for token in (None, "bad", secrets.token_urlsafe(32), self.expired_token):
                with self.subTest(token_type="missing" if token is None else "invalid or expired"):
                    response = self.initialize(client, token)
                    self.assertEqual(response.status_code, 401)
                    self.assertTrue(response.headers["WWW-Authenticate"].startswith("Bearer"))
            self.assertEqual(client.get("/mcp").status_code, 401)

    def test_revokes_one_token_without_affecting_the_other(self):
        second_token = secrets.token_urlsafe(32)
        second_record = self.record(second_token, self.expires_at)
        with self.make_client({"first": self.record(self.active_token, self.expires_at),
                               "second": second_record}) as client:
            response = self.initialize(client, self.active_token)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["result"]["serverInfo"]["name"], "auth-test")
            self.assertEqual(self.initialize(client, second_token).status_code, 200)

        with self.make_client({"second": second_record}) as client:
            self.assertEqual(self.initialize(client, self.active_token).status_code, 401)
            self.assertEqual(self.initialize(client, second_token).status_code, 200)

    def test_requires_valid_configuration(self):
        for config in ("", "[]", '{"user":{"sha256":"invalid","expires_at":1}}'):
            with patch.dict("os.environ", {"LLX_BEARER_TOKEN_HASHES": config}):
                with self.assertRaises(ValueError):
                    load_token_hashes()
