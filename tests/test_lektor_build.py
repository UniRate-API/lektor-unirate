"""Builds a real Lektor project with the installed plugin (rates mocked)."""
import os
import pathlib
import tempfile
import unittest

try:
    from lektor.builder import Builder
    from lektor.project import Project
except ImportError:  # pragma: no cover
    Builder = None

import lektor_unirate as lu

FILES = {
    "site.lektorproject": "[project]\nname = Shop\n",
    "models/page.ini": "[model]\nname = Page\n\n[fields.price]\ntype = float\n",
    "content/contents.lr": "_model: page\n---\nprice: 20.5\n",
    "templates/page.html": (
        "<p id=eur>{{ this.price|convert_currency('EUR') }}</p>"
        "<p id=jpy>{{ this.price|convert_currency('JPY', decimals=0) }}</p>"
        "<p id=rate>{{ exchange_rate('GBP') }}</p>"
        "<p id=n>{{ exchange_rates()|length }}</p>"),
    "configs/unirate.ini": "base = USD\n",
}


@unittest.skipIf(Builder is None, "Lektor not installed")
class BuildTest(unittest.TestCase):
    def test_build(self):
        calls = []

        def fake(base, key, timeout=30, opener=None):
            calls.append((base, key))
            return {"USD": 1.0, "EUR": 0.5, "JPY": 100.0, "GBP": 0.25}

        orig = lu.fetch_rates
        lu.fetch_rates = fake
        os.environ["UNIRATE_API_KEY"] = "secret"
        try:
            with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
                for name, text in FILES.items():
                    p = pathlib.Path(src, name)
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_text(text)
                env = Project.discover(src).make_env()
                self.assertIn("unirate", env.plugins)
                Builder(env.new_pad(), out).build_all()
                html = pathlib.Path(out, "index.html").read_text()
        finally:
            lu.fetch_rates = orig
        self.assertIn("<p id=eur>10.25</p>", html)
        self.assertIn("<p id=jpy>2050.0</p>", html)
        self.assertIn("<p id=rate>0.25</p>", html)
        self.assertIn("<p id=n>4</p>", html)
        self.assertEqual(calls, [("USD", "secret")])


if __name__ == "__main__":
    unittest.main()
