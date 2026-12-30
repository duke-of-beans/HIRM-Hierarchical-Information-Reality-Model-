"""Unit tests for hirm_integration_toys. Stdlib only.

Run: python3 -m unittest docs/prototypes/test_hirm_integration_toys.py
"""
import math
import unittest

from docs.prototypes import hirm_integration_toys as toys


class TestEntropy(unittest.TestCase):
    def test_certain(self):
        self.assertAlmostEqual(toys.entropy([1.0]), 0.0)

    def test_fair_bit(self):
        self.assertAlmostEqual(toys.entropy([0.5, 0.5]), 1.0)

    def test_zero_probability_ignored(self):
        self.assertAlmostEqual(toys.entropy([0.5, 0.5, 0.0]), 1.0)


class TestToyValues(unittest.TestCase):
    def setUp(self):
        self.rows = toys.run_all()

    def test_independent_zero(self):
        r = self.rows["independent"]
        self.assertAlmostEqual(r["phi_hirm"], 0.0)
        self.assertAlmostEqual(r["phi_naive"], 0.0)

    def test_copied_max_and_naive_negative(self):
        r = self.rows["copied"]
        self.assertAlmostEqual(r["phi_hirm"], 1.0)
        self.assertAlmostEqual(r["phi_naive"], -1.0)

    def test_xor_is_integrated(self):
        r = self.rows["xor"]
        self.assertAlmostEqual(r["phi_hirm"], 1.0)
        self.assertAlmostEqual(r["phi_naive"], -1.0)

    def test_noisy_copy_between(self):
        r = self.rows["noisy_copy"]
        expected = 1.0 - toys.entropy([0.1, 0.9])
        self.assertAlmostEqual(r["phi_hirm"], expected)
        self.assertAlmostEqual(r["phi_naive"], -expected)
        self.assertTrue(0.0 < r["phi_hirm"] < 1.0)

    def test_hirm_never_negative_or_over_one(self):
        for name, r in self.rows.items():
            self.assertGreaterEqual(r["phi_hirm"], 0.0, name)
            self.assertLessEqual(r["phi_hirm"], 1.0, name)
            self.assertGreaterEqual(r["phi_unclipped"], 0.0, name)

    def test_redundancy_not_distinguished_from_synergy(self):
        # copied and xor score the same under HIRM's Phi
        self.assertAlmostEqual(
            self.rows["copied"]["phi_hirm"], self.rows["xor"]["phi_hirm"]
        )

    def test_naive_negative_for_every_correlated_system(self):
        for name in ("copied", "xor", "noisy_copy"):
            self.assertLess(self.rows[name]["phi_naive"], 0.0, name)

    def test_multi_information_identities(self):
        for name, r in self.rows.items():
            self.assertAlmostEqual(r["multi_information"], -r["phi_naive"], places=12)
            self.assertGreaterEqual(r["multi_information"], -1e-12, name)


if __name__ == "__main__":
    unittest.main()
