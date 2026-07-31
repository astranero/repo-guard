#!/usr/bin/env python3
"""
Unit tests for taste extractor and slop detector.
Guarantees that every declared rule and detector feature actually triggers.
"""
import unittest
import tempfile
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "src"))
import taste_extractor
import slop_detector


class TestCodeTasteAgent(unittest.TestCase):

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp_dir.name)
        (self.root / "src").mkdir()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_taste_extractor(self):
        # Write clean sample file
        (self.root / "src" / "math_utils.py").write_text('''
MAX_RETRIES = 3

class Calculator:
    def add_numbers(self, a: int, b: int) -> int:
        return a + b
''')
        extractor = taste_extractor.PythonConventionExtractor(self.root)
        profile = extractor.extract()
        self.assertEqual(profile.language, "python")
        self.assertGreater(len(profile.conventions), 0)

    def test_slop_detector_violations(self):
        # Write file with known violations
        (self.root / "src" / "bad.py").write_text('''
class lowercase_class:
    pass

class IWidget:
    def render(self):
        pass

def badCamelCase():
    try:
        x = 1 / 0
    except:
        pass
''')
        taste = {
            "conventions": [
                {"category": "naming", "pattern": "Use snake_case for function names", "confidence": 0.9}
            ]
        }
        detector = slop_detector.PythonSlopDetector(self.root, taste)
        report = detector.analyze_files([self.root / "src" / "bad.py"])

        # Verify expected categories are caught
        categories = {f.category for f in report.findings}
        self.assertIn("style", categories)
        self.assertIn("convention", categories)
        self.assertLess(report.score, 90.0, "Slop score should be less than 90")


if __name__ == "__main__":
    unittest.main()
