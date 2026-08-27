import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from io import BytesIO


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from save_plan import build_request, save_plan  # noqa: E402


class FakeResponse:
    status = 201

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return b'{"saved":true}'


class SavePlanTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((ROOT / "tests" / "fixtures" / "valid-plan.json").read_text(encoding="utf-8"))

    def test_request_uses_full_json_bearer_and_idempotency_key(self):
        request = build_request(self.plan, "https://api.example.com/v1/travel-plans", "secret-token")
        self.assertEqual("POST", request.method)
        self.assertEqual("Bearer secret-token", request.get_header("Authorization"))
        self.assertEqual(self.plan["planId"], request.get_header("Idempotency-key"))
        self.assertEqual(self.plan, json.loads(request.data.decode("utf-8")))

    def test_dry_run_never_opens_network(self):
        with mock.patch("save_plan.urlopen") as opener:
            result = save_plan(self.plan, endpoint=None, token=None, commit=False)
        opener.assert_not_called()
        self.assertEqual("validated", result["status"])

    def test_commit_requires_endpoint_and_token(self):
        with self.assertRaises(ValueError):
            save_plan(self.plan, endpoint=None, token="token", commit=True)
        with self.assertRaises(ValueError):
            save_plan(self.plan, endpoint="https://api.example.com/v1/travel-plans", token=None, commit=True)

    def test_commit_reports_saved_only_after_2xx(self):
        with mock.patch("save_plan.urlopen", return_value=FakeResponse()):
            result = save_plan(self.plan, "https://api.example.com/v1/travel-plans", "token", commit=True)
        self.assertEqual("saved", result["status"])
        self.assertEqual(201, result["httpStatus"])

    def test_non_2xx_is_reported_as_failure(self):
        error = HTTPError(
            "https://api.example.com/v1/travel-plans",
            422,
            "Unprocessable Entity",
            {},
            BytesIO(b'{"error":"invalid plan"}'),
        )
        with mock.patch("save_plan.urlopen", side_effect=error):
            with self.assertRaisesRegex(RuntimeError, "HTTP 422"):
                save_plan(self.plan, "https://api.example.com/v1/travel-plans", "token", commit=True)


if __name__ == "__main__":
    unittest.main()
