import os
import unittest

import lektor_unirate as lu


@unittest.skipUnless(os.environ.get("UNIRATE_LIVE") == "1", "live test")
class Live(unittest.TestCase):
    def test_rates(self):
        r = lu.fetch_rates("USD", os.environ["UNIRATE_API_KEY"])
        self.assertGreater(len(r), 100)
        self.assertGreater(r["EUR"], 0)
        self.assertEqual(r["USD"], 1.0)

    def test_bad_key(self):
        with self.assertRaises(lu.UniRateError):
            lu.fetch_rates("USD", "not-a-key")


if __name__ == "__main__":
    unittest.main()
