#!/usr/bin/env python3
"""
Edge case and failure mode tests for taste extractor and slop detector.
Validates behavior on syntax errors, empty files, non-Python files,
malformed code, unicode/encoding issues, and extreme structures.
"""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "src"))
import slop_detector  # noqa: E402
import taste_extractor  # noqa: E402


class TestEdgeCases(unittest.TestCase):

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp_dir.name)
        (self.root / "src").mkdir()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_empty_directory(self):
        """Edge case 1: Empty directory with no Python files."""
        extractor = taste_extractor.PythonConventionExtractor(self.root)
        profile = extractor.extract()
        self.assertEqual(len(profile.conventions), 0)
        self.assertIn("error", profile.metadata)

    def test_syntax_error_file(self):
        """Edge case 2: Files with Python syntax errors should not crash the extractor/detector."""
        (self.root / "src" / "syntax_error.py").write_text('''
def broken_syntax(
    print("unclosed paren"
''', encoding="utf-8")
        extractor = taste_extractor.PythonConventionExtractor(self.root)
        profile = extractor.extract()
        # Should gracefully skip or handle without crashing
        self.assertIsNotNone(profile)

        detector = slop_detector.PythonSlopDetector(self.root, {})
        report = detector.analyze_files([self.root / "src" / "syntax_error.py"])
        self.assertEqual(len(report.findings), 0)

    def test_unicode_and_special_chars(self):
        """Edge case 3: Unicode characters in strings or comments."""
        (self.root / "src" / "unicode.py").write_text('''
# 🚀 Unicode test: café & 🐍
class CaféModel:
    def process_data(self) -> str:
        return "🔥 success"
''', encoding="utf-8")
        extractor = taste_extractor.PythonConventionExtractor(self.root)
        profile = extractor.extract()
        self.assertGreater(len(profile.conventions), 0)

    def test_deeply_nested_code(self):
        """Edge case 4: Deep nesting and complex AST structures."""
        (self.root / "src" / "nested.py").write_text('''
class DeepContainer:
    def level_one(self):
        def level_two():
            try:
                if True:
                    while False:
                        pass
            except:
                pass
''', encoding="utf-8")
        taste = {"conventions": []}
        detector = slop_detector.PythonSlopDetector(self.root, taste)
        report = detector.analyze_files([self.root / "src" / "nested.py"])
        # Should catch bare except even when deeply nested
        bare_excepts = [f for f in report.findings if f.category == "convention"]
        self.assertEqual(len(bare_excepts), 1)

    def test_missing_taste_baseline(self):
        """Edge case 5: Slop detector running with missing or empty taste profile."""
        (self.root / "src" / "clean.py").write_text('''
class CleanClass:
    def clean_method(self):
        pass
''', encoding="utf-8")
        detector = slop_detector.PythonSlopDetector(self.root, {})
        report = detector.analyze_files([self.root / "src" / "clean.py"])
        self.assertEqual(report.score, 100.0)


if __name__ == "__main__":
    unittest.main()
