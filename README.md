# Monthly Budget and Savings Advisor

A responsive, personal finance tracker and savings advisor built with Python and Flask that records income and expenses, organizes spending into customizable categories, compares actual spending against monthly budget limits, generates budget warnings and savings insights, and exports CSV reports—featuring individual user accounts, system security controls, a beginner-friendly clean-slate dashboard, and an optional Sample Data preview without collecting bank credentials.

---

## Group 3 Contributors

| Enrollment No. | Name | Focus Area |
| :--- | :--- | :--- |
| `0827CY251076` | Vanshika Patidar | Budget Engine & Categories |
| `Lateral` | Harsh Sharma | Full-Stack Architecture & UI |
| `0827CY251068` | Shubham Kaushal | Analytics & Reports |
| `0827CY251074` | Suyash Rathore | File I/O & Testing |

**Repository:** `https://github.com/Harshsharma-ui/library-management-system-python.git`

---

## Key Features

- **Default Landing Page (`/`):** Clear, beginner-friendly overview with Sign Up, Sign In, and 1-click Sample Data Demo options.
- **Individual Accounts & Clean Start (`/signup`, `/login`):** New accounts start completely clean (`₹0`) with per-user isolated workspaces.
- **System Security Center (`/security`):** Salted `PBKDF2-SHA256` password hashing (600,000 iterations), 5-attempt brute-force lockout, CSRF tokens, session fixation protection, XSS sanitization, and live audit telemetry.
- **Sample Data & Guide (`/sample-data`):** Dedicated left-sidebar walkthrough showing a structured multi-month sample dataset with 1-click Load Sample Data and Start Fresh controls.
- **Dashboard (`/dashboard`):** Plain-language Money In, Money Out, Net Savings, and Monthly Budget Left KPIs, category chart & table, spending alerts, and Savings Tips.
- **Add Income (`/income`) & Add Expense (`/expense`):** Validated transaction entry forms with live ledger search, category impact alerts, and entry deletion.
- **Manage Categories (`/categories`):** Create custom income/expense categories, update default monthly caps, and delete unused categories safely.
- **Set Monthly Budget (`/budget`):** Configure any exact monthly spending limit (e.g., `80000`, `85000`) and optional per-category caps with live remaining-budget preview.
- **Reports & CSV Export (`/reports`):** Month-over-month trend charts, full category breakdown, Savings Tips, and 3 downloadable CSV exports (`transactions`, `category-summary`, `monthly-comparison`).
- **3 Selectable Themes:** Light (`Off-White • Yellow • Green`), Dark (`Black-Gray • White`), and Dark (`Black-White • Green`), cross-platform responsive across desktop and mobile.

---

## Python Concepts Demonstrated

1. **Numbers:** Floating-point & integer arithmetic for balances, savings rates, and utilization percentages.
2. **Lists, Dictionaries & Tuples:** Lists of transactions, dictionary category/budget lookups, and immutable `DEFAULT_CATEGORIES` and `PROJECT_TEAM` tuples.
3. **Functions:** Modular validation, password strength checks, CSV formula sanitization, and aggregation helpers.
4. **Object-Oriented Programming (OOP):** `Transaction` base class with `IncomeRecord` and `ExpenseRecord` subclasses, plus `Category`, `UserAccount`, `FinanceStore`, `WorkspaceStore`, `SavingsAdvisor`, and `FinanceDataFrame`.
5. **DataFrame Operations:** Custom pure-Python `FinanceDataFrame` supporting `.filter()`, `.where()`, `.groupby_sum()`, `.sum()`, `.sort_values()`, `.shape`, and `.to_csv()`.
6. **Conditional Statements:** Threshold rules for Healthy (`<75%`), Warning (`75–99%`), and Exceeded (`>=100%`) budgets plus savings rate coaching.
7. **Exception Handling:** `try/except` blocks handling File I/O errors, corrupt JSON fallback, numeric/date parsing, and zero-division guards.
8. **File I/O & Serverless Sync:** Persistent JSON storage (`data/finance_data.json` locally; `/tmp/finance_data.json` paired with HMAC-signed HTTP-only cookie state sync on Vercel) and CSV exports.

---

## Running Locally

```bash
pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:5000` in your browser.

## Running Automated Tests

```bash
pytest test_app.py -v
```
