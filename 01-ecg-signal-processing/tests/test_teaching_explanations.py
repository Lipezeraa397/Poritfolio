"""Testes mínimos para textos didáticos."""

from __future__ import annotations

import unittest

import pandas as pd

import teaching_explanations as tx


class TestTeaching(unittest.TestCase):
    def test_explain_empty_summary(self) -> None:
        lines = tx.explain_from_summary_and_deep(pd.DataFrame(), None)
        self.assertTrue(any("Ainda não há" in L for L in lines))

    def test_checklist_flags(self) -> None:
        md = tx.checklist_from_flags({"minimal_export": True, "has_ventricle_tri": False, "has_aligned_mat": False})
        self.assertTrue(any("Export mínimo" in x for x in md))


if __name__ == "__main__":
    unittest.main()
