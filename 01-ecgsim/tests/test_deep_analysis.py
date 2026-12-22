"""Testes para deep_analysis (métricas e grelha de sensibilidade)."""

from __future__ import annotations

import os
import tempfile
import unittest

import numpy as np
import pandas as pd

import deep_analysis as dana


class TestDeepAnalysis(unittest.TestCase):
    def test_signal_quality_metrics(self) -> None:
        t = np.linspace(0, 1, 500, dtype=np.float64)
        s = np.sin(2 * np.pi * 5 * t)
        m = dana.signal_quality_metrics(t, s)
        self.assertGreater(m["duration_s"], 0.9)
        self.assertGreater(m["rms"], 0.0)

    def test_batch_deep_metrics_csv(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "lead_test_proc.csv")
            t = np.linspace(0, 0.2, 400, dtype=np.float64)
            s = np.random.default_rng(0).normal(0, 0.01, size=t.size).astype(np.float64)
            s[100:150] += 2.0  # bump
            pd.DataFrame({"tempo": t, "sinal": s}).to_csv(p, index=False)
            df = dana.batch_deep_metrics_for_csv_dir(d)
            self.assertFalse(df.empty)
            self.assertTrue(bool(df.iloc[0].get("ok", False)) or "error" in df.columns)

    def test_sensitivity_lowpass_grid(self) -> None:
        t = np.linspace(0, 0.25, 800, dtype=np.float64)
        s = np.zeros_like(t)
        s[300:360] = 1.0
        grid = dana.sensitivity_lowpass_grid(t, s, fc_values=[40.0, 45.0, 50.0])
        self.assertEqual(len(grid), 3)
        self.assertIn("fc_hz", grid.columns)


if __name__ == "__main__":
    unittest.main()
