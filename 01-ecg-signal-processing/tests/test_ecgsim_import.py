"""Testes para ecgsim_import (classificação, ficheiros soltos, ZIP)."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
import zipfile

import ecgsim_import as eimp


class TestEcgsimImport(unittest.TestCase):
    def test_classify_single_file_csv(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.csv")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("a,b\n")
            cat, msg = eimp.classify_single_file(p)
            self.assertEqual(cat, "csv")
            self.assertIn("CSV", msg)

    def test_validate_loose_files_csv_only(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s.csv")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("1,2\n")
            insp = eimp.validate_loose_files([p])
            self.assertTrue(insp.ok)
            self.assertEqual(insp.kind, "single_file")

    def test_inspect_zip_invalid(self) -> None:
        with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
            tmp.write(b"not a zip")
            path = tmp.name
        try:
            insp = eimp.inspect_zip(path)
            self.assertFalse(insp.ok)
        finally:
            os.unlink(path)

    def test_inspect_zip_minimal_structure(self) -> None:
        bio = io.BytesIO()
        with zipfile.ZipFile(bio, "w") as zf:
            zf.writestr("Case1/model/readme.txt", "x")
            zf.writestr("Case1/ecgs/x.refECG", "2 1\n0\n0\n")
            zf.writestr("Case1/ventricular_beats/beat1/user.source", "dummy")
        raw = bio.getvalue()
        with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
            tmp.write(raw)
            path = tmp.name
        try:
            insp = eimp.inspect_zip(path)
            self.assertTrue(insp.ok)
            self.assertEqual(insp.details.get("zip_internal_root"), "Case1")
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
