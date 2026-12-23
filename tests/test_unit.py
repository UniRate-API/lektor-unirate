import io
import json
import os
import unittest
import urllib.error

import lektor_unirate as lu


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def opener_for(payload, calls):
    def opener(req, timeout=None):
        calls.append(req)
        return FakeResp(json.dumps(payload).encode())
    return opener


def failing(code):
    def opener(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, code, "x", {}, None)
    return opener


class Cfg(dict):
    pass


class P(lu.UniRatePlugin):
    cfg = {}

    def get_config(self):
        return Cfg(self.cfg)


class FetchTests(unittest.TestCase):
    def test_numbers_and_strings(self):
        calls = []
        r = lu.fetch_rates("usd", "k", opener=opener_for(
            {"rates": {"EUR": 0.9, "gbp": "0.8"}}, calls))
        self.assertEqual(r, {"EUR": 0.9, "GBP": 0.8, "USD": 1.0})
        req = calls[0]
        self.assertIn("from=usd", req.full_url)
        self.assertIn("api_key=k", req.full_url)
        self.assertEqual(req.get_header("Accept"), "application/json")
        self.assertTrue(req.get_header("User-agent").startswith("lektor-unirate/"))

    def test_errors(self):
        for code, text in [(401, "invalid API key"), (429, "Rate limit"), (500, "HTTP 500")]:
            with self.assertRaises(lu.UniRateError) as cm:
                lu.fetch_rates("USD", "k", opener=failing(code))
            self.assertIn(text, str(cm.exception))
            self.assertNotIn("api_key", str(cm.exception))

    def test_bad_payload(self):
        with self.assertRaises(lu.UniRateError):
            lu.fetch_rates("USD", "k", opener=opener_for({"oops": 1}, []))


class PluginTests(unittest.TestCase):
    def setUp(self):
        os.environ["UNIRATE_API_KEY"] = "k"
        self.calls = []
        self.p = P()
        self.p.opener = opener_for({"rates": {"EUR": 0.9123, "JPY": 150}}, self.calls)

    def test_convert_and_cache(self):
        self.assertEqual(self.p.convert(10, "eur"), 9.12)
        self.assertEqual(self.p.convert("2.5", "JPY", decimals=0), 375)
        self.assertEqual(self.p.rate("EUR"), 0.9123)
        self.assertEqual(len(self.calls), 1)
        self.p.on_before_build_all(None)
        self.p.rate("EUR")
        self.assertEqual(len(self.calls), 2)

    def test_config(self):
        P.cfg = {"base": "eur", "decimals": "3", "api_key_env": "MY_KEY"}
        try:
            p = P()
            p.opener = self.p.opener
            os.environ["MY_KEY"] = "z"
            self.assertEqual(p.base, "EUR")
            self.assertEqual(p.convert(1, "JPY"), 150.0)
            self.assertIn("from=EUR", self.calls[-1].full_url)
            self.assertIn("api_key=z", self.calls[-1].full_url)
        finally:
            P.cfg = {}

    def test_missing_key_and_unknown_code(self):
        del os.environ["UNIRATE_API_KEY"]
        with self.assertRaises(lu.UniRateError) as cm:
            self.p.rate("EUR")
        self.assertIn("UNIRATE_API_KEY", str(cm.exception))
        os.environ["UNIRATE_API_KEY"] = "k"
        with self.assertRaises(lu.UniRateError):
            self.p.rate("XYZ")

    def test_force_fail(self):
        if os.environ.get("FORCE_FAIL") == "1":
            self.fail("negative control")


if __name__ == "__main__":
    unittest.main()
