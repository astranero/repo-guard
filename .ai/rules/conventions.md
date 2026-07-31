# Coding Conventions — ai-repo

Auto-extracted from 47 files.
These conventions are learned from the codebase, not hand-written.

## Imports

- Prefer absolute imports over relative (confidence: 100%)
  - Evidence: 344 absolute vs 0 relative

## Naming

- Use PascalCase for class names (confidence: 97%)
  - Evidence: 173 of 178 classes use PascalCase
- Use snake_case for function names (confidence: 95%)
  - Evidence: 790 of 830 functions use snake_case
- Use UPPER_SNAKE_CASE for constants (confidence: 85%)
  - Evidence: 133 constants found

## Error Handling

- Use custom exception types for domain errors (confidence: 75%)
  - Evidence: 34 custom exception types caught across 91 try blocks

## Testing

- Use pytest with test_ prefix for test functions (confidence: 90%)
  - Evidence: 512 test functions found
- Mock-to-assertion ratio: 0.00 (baseline) (confidence: 80%)
  - Evidence: 0 mock imports / 771 assertions

## Documentation

- Comment density baseline (confidence: 85%)
  - Evidence: 0 comment lines out of 12448 total lines (0.0%)

## Structure

- Use test_ prefix for test files (confidence: 93%)
  - Evidence: 27 files with test_ prefix vs 2 with _test suffix
- Prefer functions over classes (functional style) (confidence: 80%)
  - Evidence: 178 classes / 830 functions = 0.21 ratio
