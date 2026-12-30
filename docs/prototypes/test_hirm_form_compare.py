import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from hirm_form_compare import FORMS, scale_exponent, sensitivity, zero_collapse


class T(unittest.TestCase):
    def test_collapse(self):
        self.assertEqual(zero_collapse(FORMS["product"]), 0)
        self.assertEqual(zero_collapse(FORMS["min"]), 0)
        self.assertGreater(zero_collapse(FORMS["additive"]), 0.5)

    def test_scale(self):
        self.assertAlmostEqual(scale_exponent(FORMS["product"]), 3)
        self.assertAlmostEqual(scale_exponent(FORMS["geomean"]), 1)
        self.assertAlmostEqual(scale_exponent(FORMS["min"]), 1)

    def test_elasticity(self):
        for e in sensitivity(FORMS["product"]):
            self.assertAlmostEqual(e, 1, places=4)


if __name__ == "__main__":
    unittest.main()
