"""Testes para case_manager (índice JSON, registo externo)."""

from __future__ import annotations

import json
import os
import tempfile
import unittest

import case_manager as cm


class TestCaseManager(unittest.TestCase):
    def test_load_save_index_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            idx = cm.load_index(d)
            self.assertEqual(idx.get("cases"), [])
            idx["cases"].append(
                {
                    "id": "test_id",
                    "display_name": "t",
                    "created_utc": "x",
                    "storage": "external",
                    "case_dir": "/tmp",
                    "flags": {},
                    "analysis_history": [],
                }
            )
            cm.save_index(d, idx)
            path = os.path.join(d, "analysis_export", "cases_index.json")
            self.assertTrue(os.path.isfile(path))
            idx2 = cm.load_index(d)
            self.assertEqual(len(idx2["cases"]), 1)
            self.assertEqual(idx2["cases"][0]["id"], "test_id")

    def test_append_analysis_history(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            data = {"version": 1, "cases": [{"id": "c1", "analysis_history": []}]}
            cm.save_index(d, data)
            cm.append_analysis_history("c1", {"k": 1}, project_root=d)
            path = os.path.join(d, "analysis_export", "cases_index.json")
            with open(path, encoding="utf-8") as fh:
                loaded = json.load(fh)
            self.assertEqual(len(loaded["cases"][0]["analysis_history"]), 1)
            self.assertEqual(loaded["cases"][0]["analysis_history"][0].get("k"), 1)


if __name__ == "__main__":
    unittest.main()
