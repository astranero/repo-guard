# AGENTS.md — ai-repo

**Language:** python
**Files analyzed:** 47

## Project conventions

This project follows these conventions (auto-extracted):

- **Imports:** Prefer absolute imports over relative
  - Evidence: 344 absolute vs 0 relative (confidence: 100%)
- **Naming:** Use PascalCase for class names
  - Evidence: 173 of 178 classes use PascalCase (confidence: 97%)
- **Naming:** Use snake_case for function names
  - Evidence: 790 of 830 functions use snake_case (confidence: 95%)
- **Structure:** Use test_ prefix for test files
  - Evidence: 27 files with test_ prefix vs 2 with _test suffix (confidence: 93%)
- **Testing:** Use pytest with test_ prefix for test functions
  - Evidence: 512 test functions found (confidence: 90%)
- **Naming:** Use UPPER_SNAKE_CASE for constants
  - Evidence: 133 constants found (confidence: 85%)
- **Documentation:** Comment density baseline
  - Evidence: 0 comment lines out of 12448 total lines (0.0%) (confidence: 85%)
- **Testing:** Mock-to-assertion ratio: 0.00 (baseline)
  - Evidence: 0 mock imports / 771 assertions (confidence: 80%)
- **Structure:** Prefer functions over classes (functional style)
  - Evidence: 178 classes / 830 functions = 0.21 ratio (confidence: 80%)
- **Error_Handling:** Use custom exception types for domain errors
  - Evidence: 34 custom exception types caught across 91 try blocks (confidence: 75%)

## Before writing code
1. Read this file
2. Check .ai/rules/conventions.md for detailed rules
3. Follow the patterns above