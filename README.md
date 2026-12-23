# AI Expense Processing Pipeline

## Overview

This project automates employee expense claim processing using a hybrid AI and rule-based approach.

The pipeline analyzes PDF invoices and receipts, extracts relevant information, determines the expense category, validates the claimed amount against the document, and evaluates the expense according to the company policy.

Each claim receives one of three decisions: `APPROVED`, `REJECTED`, or `MANUAL_REVIEW`.

## Technologies

- Python 3.13
- Google Gemini API
- Gemini 3.5 Flash-Lite
- Pydantic
- python-dotenv
- Python standard libraries

Gemini Flash-Lite was selected because of its PDF processing capabilities, structured JSON output, and suitability for processing multiple documents within free-tier API limits.

## Setup and Execution

### 1. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 3. Configure the API key

Create a `.env` file based on `.env.example`:

```env
GEMINI_API_KEY=your_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

An API key can be obtained from Google AI Studio.

The `.env` file is excluded from version control to prevent exposing credentials.

### 4. Prepare input data

Place `claims.csv` and the `documents/` directory in the project root.

### 5. Run the pipeline

```bash
python main.py
```

The results are generated in `results.csv`.

## Project Structure

```text
expense-processing/
├── documents/
├── claims.csv
├── expense_policy.json
├── models.py
├── ai_client.py
├── policy_engine.py
├── main.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
└── results.csv
```

## Pipeline Architecture

The solution separates AI-based document interpretation from deterministic business decision-making.

### 1. Input Processing

The pipeline loads employee claims from `claims.csv` and matches each claim with its corresponding PDF document.

### 2. AI Document Analysis

Gemini receives the PDF document and the claim description.

The model extracts:

- Vendor and invoice number
- Document total in EUR
- Individual line items and their categories
- Business purpose
- Personal expense indicators
- Alcohol indicators
- Client information
- Transport type
- Number of accommodation nights
- Credit note indicators
- Uncertainty indicators

The response is validated using Pydantic models.

The AI model does not make the final reimbursement decision.

### 3. Category Determination

For documents containing multiple expense categories, line item amounts are aggregated by category. The category with the highest aggregated absolute amount is selected.

Absolute amounts are used to support the classification of negative credit notes.

### 4. Duplicate Detection

Duplicate detection uses two mechanisms:

- SHA-256 hashing to identify identical PDF files.
- Normalized vendor names and invoice numbers to identify potentially duplicated invoices stored in different PDF files.

Subsequent submissions of the same document are flagged for manual review.

### 5. Policy Evaluation

The policy engine applies the company expense rules independently of the AI model.

Monetary comparisons use Python's Decimal type to reduce floating-point precision issues.

Expense limits are stored in a separate JSON configuration file.

This separation improves maintainability, consistency, explainability, and testability.

### 6. Output Generation

Each result is written to `results.csv` using the required columns:

```text
id,category,amount_eur,decision,reasoning
```

Results are written incrementally to preserve completed processing if execution is interrupted.

## Rate Limiting and Error Handling

The pipeline uses a minimum interval of 6.5 seconds between API requests, targeting approximately nine requests per minute.

Temporary API errors, including HTTP 429 and 503, are handled using exponential backoff with a maximum of four attempts.

An in-memory cache avoids repeated API calls for identical documents with identical claim descriptions.

If document processing fails, the claim is assigned `MANUAL_REVIEW` and processing continues.

In such cases, the claimed amount is used as an unverified fallback, which is explicitly stated in the reasoning.

## Assumptions and Policy Interpretation

Some scenarios are not explicitly defined in the expense policy. The following assumptions were made:

- Missing or unclear business purpose requires manual review.
- Amount discrepancies require manual review.
- Missing client information requires manual review when the standard meal limit is exceeded but the client meal limit is not.
- Expenses classified as `other` require manual review.
- Duplicate detection flags subsequent submissions rather than the original submission.
- Category-specific limits are evaluated using the dominant expense category.
- Alcohol and personal expense restrictions apply regardless of the dominant category.
- Accommodation limits are calculated using accommodation line items divided by the number of nights.
- Public transport expenses must still satisfy general claim requirements.

## Regression Testing Strategy

### Implemented Unit Tests

The project includes automated unit tests for the deterministic policy engine using Python's built-in `unittest` framework.

The tests are independent of the AI service and do not consume API quota.

Run the tests using:

```bash
python -m unittest discover -s tests -v
```

Test coverage includes:

- Boundary value analysis for meal and client meal limits.
- Boundary value analysis for equipment, software, and services.
- Accommodation limits per night.
- Public transport and taxi expenses.
- Alcohol and personal expense restrictions.
- Missing business purpose and client information.
- Amount discrepancies.
- Duplicate document policy evaluation.
- Credit notes.
- Uncertain document analysis.
- Mixed-category aggregation.
- Expenses without a specific category policy.

### Test Execution Results

- Test methods: 18
- Individual test scenarios: 32
- Passed test methods: 18
- Failed test methods: 0
- Execution time: 0.033 seconds

These tests validate the deterministic business rules independently of the AI model, making it easier to distinguish policy engine regressions from AI extraction errors.

Important scenarios include:

- Meal amounts of 29.99, 30.00, and 30.01 EUR.
- Client meal amounts around the 80 EUR boundary.
- Equipment, software, and service amounts around the 200 EUR boundary.
- Accommodation costs around 120 EUR per night.
- Missing client names and business purposes.
- Alcohol and personal expenses.
- Amount mismatches.
- Duplicate documents and credit notes.
- Mixed-category invoices.

### AI Regression Testing

Maintain a reference dataset of representative PDF documents with manually verified expected extraction results.

Whenever the prompt or model changes, compare:

- Category accuracy
- Extracted amount accuracy
- Business purpose classification
- Alcohol detection
- Invoice identity extraction
- Final reimbursement decisions

Particular attention should be given to incorrect approvals, as they represent a financial risk.

### Integration Testing

Verify the complete pipeline using mocked AI responses, including:

- Temporary API failures
- Rate limiting
- Retry behavior
- Invalid AI responses
- Missing PDF files
- CSV output format
- Continued processing after individual failures

These tests could be integrated into a GitHub Actions CI pipeline.

## Future Improvements

Given more development time, I would:

- Extend unit test coverage and implement automated integration tests.
- Introduce persistent caching and resumable processing.
- Make API rate limits and retry settings configurable.
- Improve duplicate detection using document dates and additional invoice metadata.
- Improve validation of extracted line item totals.
- Support foreign currencies and exchange rates.
- Improve handling of mixed expenses and partially reimbursable invoices.
- Validate individual nightly accommodation rates instead of relying only on an average.
- Add confidence-based manual review and stronger prompt injection protection.
- Introduce structured audit logs and processing metrics.
- Improve handling of exhausted API quotas and persistent service outages.

The current solution prioritizes simplicity, explainability, and maintainability within the two-hour assignment time limit.

### AI Regression Experiment

Two complete pipeline executions were compared after refining the AI prompt.

The comparison showed:

- Amount consistency: 40/40 (100%)
- Category consistency: 39/40 (97.5%)
- Decision consistency: 38/40 (95%)
- Overall consistency across category, amount and decision: 37/40 (92.5%)

The experiment identified inconsistencies in business purpose interpretation and educational expense classification.

These findings were used to refine the prompt with more explicit classification and business context instructions.

Consistency metrics should not be interpreted as accuracy metrics. A manually verified reference dataset would be required to measure actual accuracy.