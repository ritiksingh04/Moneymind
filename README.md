# MoneyMind: AI Personal Finance & Tax Assistant

MoneyMind tracks your expenses, monitors your investments and turns your **Form 16** into a **draft ITR** in minutes.

**Stack:** Python · FastAPI · React · PostgreSQL · scikit-learn · Tesseract OCR

![Dashboard](docs/dashboard.png)

## Features

### Expense tracking with AI categorisation
- Type "Swiggy order" or paste a UPI string like `UPI-ZOMATO LTD` and it is filed under the right category automatically.
- The model is **TF-IDF (word + character n-grams) → logistic regression**, trained on Indian bank/UPI-style descriptions. Character n-grams let it recognise merchant names inside noisy statement strings.
- **Learns from you:** correct a category once, and similar transactions follow your choice from then on.
- **Optional LLM fallback:** when the model is unsure and `ANTHROPIC_API_KEY` is set, Claude picks the category.
- A live category preview appears while you type, and you can import a bank statement as CSV.

### Financial insights
- Monthly income vs spending, a category breakdown and your savings rate.
- Month-over-month spikes ("Food & Dining is up 45% versus last month").
- **Anomaly detection:** flags spends far above your usual amount for that category (z-score).
- An optional AI-written summary of your finances.

### Investment monitoring and recommendations
- Track stocks, mutual funds, ELSS, PPF, EPF, NPS, FDs, gold and cash, with invested amount, current value and returns.
- Compares your **asset allocation against a target** built from your age and risk appetite.
- Recommendations cover rebalancing, emergency-fund gaps (6 months of expenses), unused 80C limit and single-stock concentration.

![Investments](docs/investments.png)

### Form 16 → draft ITR
- Upload Form 16 as a **digital PDF** (text read directly with pdfplumber) or a **scan/photo** (OCR with Tesseract).
- Label-anchored parsing pulls out gross salary, exemptions, professional tax, Chapter VI-A deductions (80C, 80CCD(1B), 80CCD(2), 80D, 80TTA), TDS, PAN, TAN and the assessment year.
- You review and edit every value before anything is calculated.
- **Old vs new regime comparison** for FY 2025-26 (AY 2026-27): slabs, standard deduction, 87A rebate with marginal relief, surcharge with marginal relief, 4% cess, and senior-citizen slabs.
- Download a **draft ITR-1 (Sahaj) JSON** laid out like the official form, with eligibility warnings.

![Tax](docs/tax.png)

> Tax output is an estimate for salaried individuals, not tax advice. Capital gains and business income are not covered. The ITR JSON is a review draft, not the official CBDT upload file.

## Project structure

```
backend/
  app/
    main.py              FastAPI app
    models.py            SQLAlchemy models (users, transactions, holdings, tax documents)
    routers/             auth, transactions, investments, insights, tax
    services/
      categorizer.py     ML expense categorisation (+ personal memory, LLM fallback)
      insights.py        trends, savings rate, anomaly detection
      portfolio.py       portfolio metrics and recommendations
      form16.py          PDF text / OCR extraction and field parsing
      tax_calc.py        old vs new regime tax engine
      itr.py             draft ITR-1 generator
  scripts/               demo data seeder, sample Form 16 generator
  tests/                 pytest suite
frontend/
  src/pages/             Dashboard, Transactions, Investments, Tax, Profile
docker-compose.yml       PostgreSQL + API + web
```

## Running locally

### Option 1: Docker (PostgreSQL included)

```bash
docker compose up --build
```

Open http://localhost:3000. The API docs are at http://localhost:8000/docs.

### Option 2: run each part yourself

**Backend** (Python 3.11+, plus [Tesseract](https://github.com/tesseract-ocr/tesseract) for scanned Form 16s):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env      # set DATABASE_URL to your PostgreSQL; leave it unset to use SQLite
python -m scripts.seed_demo   # optional demo account: demo@moneymind.app / demo12345
uvicorn main:app --reload
```

**Frontend** (Node 18+):

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The dev server forwards `/api` to the backend on port 8000.

### Try the Form 16 flow

```bash
cd backend
python scripts/make_sample_form16.py sample_form16.pdf --scan
```

This creates a fictional Form 16 as a PDF and as a PNG "scan". Upload either one on the **Tax & ITR** page.

## Tests

```bash
cd backend
pytest
```

The 27 tests cover:
- tax results checked against hand-worked figures, including 87A marginal relief and surcharge
- Form 16 extraction from a PDF and an OCR scan
- the categoriser
- auth, learning from corrections, CSV import and the investment API

The API tests also run against PostgreSQL: `DATABASE_URL=postgresql+psycopg://... pytest`.

## API overview

| Area | Endpoints |
|---|---|
| Auth | `POST /api/auth/register`, `POST /api/auth/login`, `GET/PATCH /api/auth/me` |
| Transactions | `GET/POST /api/transactions`, `PATCH/DELETE /api/transactions/{id}`, `POST /api/transactions/categorize`, `POST /api/transactions/import` |
| Investments | `GET/POST /api/investments`, `PATCH/DELETE /api/investments/{id}`, `GET /api/investments/summary`, `GET /api/investments/recommendations` |
| Insights | `GET /api/insights?months=6&ai=false` |
| Tax | `POST /api/tax/form16`, `GET /api/tax/documents`, `POST /api/tax/compute`, `POST /api/tax/itr-draft?regime=new` |

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./moneymind.db` | e.g. `postgresql+psycopg://user:pass@host:5432/moneymind` |
| `JWT_SECRET` | - | Long random string for signing logins |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed origins |
| `ANTHROPIC_API_KEY` | empty | Optional: LLM category fallback and AI summary |
| `MAX_UPLOAD_MB` | `10` | Form 16 upload size limit |

## Roadmap

- Alembic migrations
- Live NAV/stock prices (AMFI, exchange APIs)
- Capital gains (ITR-2) and HRA exemption calculator
- Official ITR JSON schema export
