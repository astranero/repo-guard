---
title: "GitHub - Samarpeet/AST-SQL-Query-Validator-POC: A comprehensive Proof of Concept (POC) demonstrating Abstract Syntax Tree (AST) analysis for validating SQL queries against natural language prompts. Features detailed query analysis, issue identification, and educational demonstrations."
type: source
created: "2026-07-29T17:09:57.570308"
source: "https://github.com/Samarpeet/AST-SQL-Query-Validator-POC"
word_count: 1517
tags: [research-source, web]
anchor_id: "d0ccd6944"
---
## AST-based SQL Query Validation POC

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#ast-based-sql-query-validation-poc)
A comprehensive Proof of Concept (POC) demonstrating Abstract Syntax Tree (AST) analysis for validating SQL queries against natural language prompts. Features detailed query analysis, issue identification, and educational demonstrations.

## Overview

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#overview)
This POC reads prompts and corresponding SQL queries from a CSV file, parses the SQL queries into Abstract Syntax Trees (ASTs), and validates whether the queries correctly implement the requirements expressed in the natural language prompts.

*   **SQL AST Parsing**: Converts SQL queries into structured Abstract Syntax Trees with detailed component analysis
*   **Natural Language Analysis**: Extracts requirements from prompts using advanced pattern matching and keyword detection
*   **Query Validation**: Validates queries against prompts with confidence scoring and detailed issue reporting
*   **Enhanced Query Display**: Shows actual SQL queries with formatted output and syntax highlighting
*   **Comprehensive Issue Analysis**: Identifies problems with severity levels, descriptions, and actionable suggestions
*   **Multiple Analysis Modes**: Basic validation, detailed analysis, and comprehensive demonstration modes
*   **Educational Tools**: Step-by-step AST parsing demonstrations and validation process visualization
*   **Extensible Architecture**: Modular design for easy enhancement and customization

## Project Structure

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#project-structure)

```
AST-SQL-Query-Validator/
├── main.py                    # Enhanced main application with query display and issue analysis
├── main2.py                   # Advanced version with detailed formatting and insights
├── csv_parser.py             # CSV file parsing and data structure management
├── sql_ast.py                # SQL Abstract Syntax Tree implementation
├── query_validator.py        # Query validation logic and prompt analysis
├── ast_validation_demo.py    # Comprehensive AST parsing and validation demonstration
├── test_demo.py              # Individual component functionality demonstrations
├── requirements.txt          # Python dependencies (uses Python standard library)
├── README.md                 # This documentation file
├── LICENSE                   # MIT License
├── CONTRIBUTING.md           # Contribution guidelines
├── CHANGELOG.md              # Version history and changes
├── .gitignore               # Git ignore patterns
├── docs/
│   └── FEATURES.md           # Comprehensive feature documentation
├── examples/
│   ├── README.md             # Example usage documentation
│   └── sample_data.csv       # Test dataset with prompts and queries
└── tests/
    ├── README.md             # Testing documentation
    └── test_basic.py         # Basic functionality tests
```

## Installation & Setup

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#installation--setup)
1.   **Clone or download** the project files to your local machine

2.   **Navigate** to the project directory:

cd BaseAST 
3.   **Install dependencies** (optional - uses Python standard library):

pip install -r requirements.txt 

## Usage

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#usage)
### Basic Usage

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#basic-usage)
Run the main application to validate all queries in the CSV file:

# Enhanced main application with query display and issue analysis
python main.py

# Advanced version with detailed formatting and comprehensive insights
python main2.py

### Command Line Options

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#command-line-options)

# Enhanced main application (main.py)
python main.py --detailed              # Show detailed validation results with AST analysis
python main.py --save                  # Save results to JSON file
python main.py --demo-ast              # Demonstrate AST parsing features
python main.py path/to/your/file.csv   # Use custom CSV file

# Advanced application (main2.py)
python main2.py --detailed              # Show comprehensive analysis with prompt requirements
python main2.py --save                  # Save enhanced results with metadata
python main2.py --demo-ast              # Advanced AST feature demonstration
python main2.py --hide-queries          # Hide query text in output (results only)

# Combine options
python main.py --detailed --save --demo-ast
python main2.py --detailed --save

### Detailed AST and Validation Analysis

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#detailed-ast-and-validation-analysis)
For in-depth analysis of how queries are parsed and validated:

# Quick demonstration
python ast_validation_demo.py

# Full comprehensive demo showing all features
python ast_validation_demo.py --full-demo

# Compare multiple queries from CSV file
python ast_validation_demo.py --csv-examples --num-examples 3

# Analyze custom query and prompt
python ast_validation_demo.py --custom-query "SELECT COUNT(*) FROM employees" --custom-prompt "Get total employees"

# Component demonstrations
python test_demo.py

### Example Output

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#example-output)
**Enhanced main.py output:**

```
AST-based SQL Query Validation POC
================================================================================

Step 1: Parsing CSV data...
   Parsed 25 total rows
   Found 20 valid prompt-query pairs

Step 2: Validating queries against prompts...

Validating Prompt 1/20
   Prompt: "Find employees in 'Sales' or 'Marketing'."
   Query 1: [PARTIAL] PARTIAL (confidence: 0.70)
            Query: SELECT * FROM employees WHERE department = 'Sales' OR department = 'Marketing';
            Issues (2 found):
              [MEDIUM] MISSING_CONDITIONS: Prompt suggests filtering but query has no WHERE clause
                 SUGGESTION: Add appropriate WHERE conditions
              [MEDIUM] MISSING_EQUALITY_CONDITION: Prompt suggests equality condition but none found
   Query 2: [VALID] VALID (confidence: 1.00)
            Query: SELECT * FROM employees WHERE department IN ('Sales', 'Marketing');
            No issues found - Perfect match!

Step 3: Validation Summary
----------------------------------------
Total Queries Analyzed: 35
Valid:              28 (80.0%)
Partial:            5 (14.3%)
Invalid:            2 (5.7%)

Most Common Issues:
   MISSING_CONDITIONS: 3 occurrences
   MISSING_AGGREGATION: 2 occurrences
```

**Advanced main2.py output features:**

*   Enhanced query formatting with SQL syntax highlighting
*   Comprehensive issue analysis with contextual explanations
*   Quality insights and recommendations
*   Advanced metadata and statistics

## AST Components

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#ast-components)
### Core AST Elements

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#core-ast-elements)
*   **Query Type**: SELECT, INSERT, UPDATE, DELETE, etc.
*   **Tables**: FROM clause tables with aliases
*   **Columns**: SELECT columns with functions and aliases
*   **Joins**: JOIN clauses with types and conditions
*   **Conditions**: WHERE clause conditions with operators
*   **Aggregations**: GROUP BY, HAVING, and aggregate functions
*   **Ordering**: ORDER BY clauses
*   **Limiting**: LIMIT and OFFSET clauses

### Complexity Analysis

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#complexity-analysis)
The AST calculates a complexity score based on:

*   Number of tables involved
*   Join complexity
*   Number of conditions
*   Use of aggregations
*   Presence of subqueries
*   Ordering and limiting

## Validation Features

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#validation-features)
### Prompt Analysis

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#prompt-analysis)
The system analyzes natural language prompts to identify:

*   **Operations**: SELECT, filter, join, aggregate, etc.
*   **Entities**: Table names, column names, values
*   **Conditions**: Equality, LIKE patterns, date ranges
*   **Aggregations**: COUNT, SUM, MAX, MIN, AVG
*   **Joins**: Relationship requirements
*   **Ordering**: Sort requirements
*   **Limiting**: Result set size constraints

### Validation Checks

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#validation-checks)
*   **Structure Validation**: Query type matches prompt intent
*   **Table Usage**: Required tables are included and properly referenced
*   **Condition Validation**: Filtering matches prompt requirements with proper WHERE clauses
*   **Aggregation Validation**: Aggregate functions (COUNT, SUM, MAX, MIN, AVG) match needs
*   **Join Validation**: Table relationships are properly established with appropriate JOIN types
*   **Ordering Validation**: Sort requirements are met with ORDER BY clauses
*   **Limiting Validation**: Result set constraints are applied with LIMIT/OFFSET
*   **Pattern Matching**: LIKE conditions for text pattern requirements
*   **Equality Conditions**: Specific value matching requirements

### Confidence Scoring

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#confidence-scoring)
Validation results include confidence scores (0.0 to 1.0) based on:

*   Number and severity of issues found
*   Complexity match between query and prompt
*   Completeness of implementation

## CSV File Format

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#csv-file-format)
The system expects a CSV file with the following structure:

Prompt,Query 1,Query 2,Query 3
"Find employees in Sales",SELECT * FROM employees WHERE department = 'Sales',"SELECT * FROM employees WHERE department IN ('Sales')",
"Get total employees",SELECT COUNT(*) FROM employees,,

*   **Column 1**: Natural language prompt
*   **Columns 2-4**: SQL queries that should implement the prompt
*   Empty cells are ignored
*   Queries can include descriptions and expected results

## Extending the POC

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#extending-the-poc)
### Adding New Validation Rules

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#adding-new-validation-rules)
1.   Edit `query_validator.py`
2.   Add new validation methods to `QueryValidator` class
3.   Call them from `validate_query()` method

### Enhancing AST Parsing

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#enhancing-ast-parsing)
1.   Edit `sql_ast.py`
2.   Add new parsing methods to `SQLASTNode` class
3.   Update the `_parse()` method to use them

### Improving Prompt Analysis

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#improving-prompt-analysis)
1.   Edit the `PromptAnalyzer` class in `query_validator.py`
2.   Add new keyword patterns or analysis methods
3.   Update the `analyze()` method

## Example Use Cases

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#example-use-cases)
*   **SQL Training & Education**: Validate student queries against exercise prompts with detailed feedback
*   **Code Review & Quality Assurance**: Check if queries implement requirements correctly with issue identification
*   **Documentation & Examples**: Ensure code examples match their descriptions with automated validation
*   **Automated Testing**: Systematic validation of query correctness in development workflows
*   **Learning & Analysis**: Understand SQL query structure through comprehensive AST analysis
*   **Database Migration**: Validate that migrated queries maintain semantic equivalence
*   **Query Optimization**: Identify potential improvements through complexity analysis
*   **Prompt Engineering**: Improve natural language prompt clarity based on validation results

## Technical Details

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#technical-details)
### AST Node Structure

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#ast-node-structure)

class SQLASTNode:
    - original_query: str
    - query_type: QueryType
    - select_columns: List[Column]
    - from_tables: List[Table]
    - joins: List[Join]
    - where_conditions: List[WhereCondition]
    - group_by: Optional[GroupBy]
    - order_by: List[OrderBy]
    - complexity_score: int

### Validation Result Structure

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#validation-result-structure)

class QueryValidationResult:
    - query: str
    - prompt: str
    - result: ValidationResult  # VALID, INVALID, PARTIAL, UNKNOWN
    - confidence: float
    - issues: List[ValidationIssue]
    - ast_analysis: Dict
    - prompt_analysis: Dict

## Contributing

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#contributing)
This is a POC project. To contribute:

1.   Fork the repository
2.   Create a feature branch
3.   Make your changes
4.   Add tests if applicable
5.   Submit a pull request

## License

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#license)
This POC is for educational and demonstration purposes.

## Future Enhancements

[](https://github.com/Samarpeet/AST-SQL-Query-Validator-POC#future-enhancements)
*   **Enhanced SQL Parsing**: Integration with external SQL parsers (sqlparse, antlr4) for more robust parsing
*   **Advanced NLP**: Integration with spaCy, NLTK, or transformer models for better prompt understanding
*   **Extended SQL Support**: Support for more complex SQL features (CTEs, window functions, stored procedures)
*   **Interactive Tools**: Web interface for real-time validation and educational use
*   **Schema Integration**: Database schema validation and constraint checking
*   **Performance Optimization**: Multi-threading and caching for large dataset processing
*   **Machine Learning**: ML-based validation scoring and pattern recognition
*   **Export Formats**: Support for multiple output formats (PDF reports, Excel, etc.)
*   **IDE Integration**: Plugins for popular database IDEs and code editors
*   **Collaborative Features**: Team-based validation workflows and shared prompt libraries