import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check_sources


class CheckSourcesTests(unittest.TestCase):
    def test_missing_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "source"
            with mock.patch.object(check_sources, "SOURCE", missing):
                self.assertEqual(check_sources.main(), 2)

    def test_empty_dump_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            (source / "japan-rev1").mkdir(parents=True)
            with mock.patch.object(check_sources, "SOURCE", source):
                self.assertEqual(check_sources.main(), 2)


if __name__ == "__main__":
    unittest.main()
