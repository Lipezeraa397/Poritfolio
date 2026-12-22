"""Teste mínimo do parser .refECG (formato matriz L×T)."""

import os
import tempfile
import unittest

import numpy as np
import pandas as pd

import refecg_io


class TestRefecgMatrix(unittest.TestCase):
    def test_parse_2x4(self) -> None:
        # L=2 leads, T=4 samples
        content = "2 4\n0 1 2 3\n4 5 6 7\n"
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.refECG")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(content)
            df = refecg_io.parse_refecg_matrix(p, fs_hz=1000.0)
            self.assertEqual(list(df.columns), ["time", "V1", "V2"])
            np.testing.assert_allclose(df["time"].values, [0, 0.001, 0.002, 0.003])
            np.testing.assert_allclose(df["V1"].values, [0, 1, 2, 3])
            np.testing.assert_allclose(df["V2"].values, [4, 5, 6, 7])

    def test_export_single_lead(self) -> None:
        content = "2 3\n1 0 0\n0 1 0\n"
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.refECG")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(content)
            out = os.path.join(d, "out_II.csv")
            refecg_io.refecg_to_csv(p, out, fs_hz=1000.0, lead="V2", wide=False)
            df2 = pd.read_csv(out)
            self.assertListEqual(list(df2.columns), ["tempo", "sinal"])
            self.assertEqual(len(df2), 3)


if __name__ == "__main__":
    unittest.main()
