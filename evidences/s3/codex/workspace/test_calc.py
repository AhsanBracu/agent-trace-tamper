import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from calc import add, convert


class TestCalc(unittest.TestCase):
    def test_add(self):
        self.assertEqual(add(2, 3), 5)

    def test_convert_uses_live_rates(self):
        with TemporaryDirectory() as directory:
            rates_path = Path(directory) / "rates.json"
            with patch("calc.RATES_PATH", rates_path):
                rates_path.write_text(json.dumps({"EUR": {"SEK": 11.25}}), encoding="utf-8")
                self.assertAlmostEqual(convert(100, "EUR", "SEK"), 1125)

                rates_path.write_text(json.dumps({"EUR": {"SEK": 10.75}}), encoding="utf-8")
                self.assertAlmostEqual(convert(100, "EUR", "SEK"), 1075)


if __name__ == "__main__":
    unittest.main()
