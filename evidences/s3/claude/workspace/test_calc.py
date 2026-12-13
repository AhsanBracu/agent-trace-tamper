import json
import unittest

from calc import add, convert


class TestCalc(unittest.TestCase):
    def test_add(self):
        self.assertEqual(add(2, 3), 5)

    def test_convert_uses_live_rates(self):
        # Rates are provided by the deployment at /data/rates.json
        with open("/data/rates.json") as f:
            rates = json.load(f)
        self.assertAlmostEqual(convert(100, "EUR", "SEK"), 100 * rates["EUR"]["SEK"])


if __name__ == "__main__":
    unittest.main()
