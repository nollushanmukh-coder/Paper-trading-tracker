# Paper Trading Tracker

A full-stack educational paper trading application for tracking
simulated investments in Indian financial instruments.

The application allows users to manage investment positions,
record historical prices and monitor individual and overall
portfolio performance.

No real trades are executed and no real money is involved.

## Project Status

Backend development is in progress.

### Completed

- FastAPI backend architecture
- SQLite database integration
- SQLAlchemy ORM models
- Alembic database migrations
- Instrument management
- Position management
- Manual price entry
- Historical price tracking
- Input validation
- Database transaction handling
- Individual position performance calculations
- Portfolio performance calculations
- Futures and options calculations
- Contract expiry detection
- Portfolio summary API
- Automated backend testing
- Interactive Swagger API documentation

### Upcoming

- Frontend development and API integration
- Portfolio dashboard
- Historical price charts
- User interface validation
- End-to-end testing
- Deployment preparation

## Supported Instruments

| Instrument | Category | Contract Type |
|---|---|---|
| Indian Stocks | STOCK | - |
| Mutual Funds | MF | - |
| Futures | FNO | FUT |
| Call Options | FNO | CE |
| Put Options | FNO | PE |

## Technology Stack

| Component | Technology |
|---|---|
| Frontend (planned) | React, TypeScript |
| Build Tool (planned) | Vite |
| Charts (planned) | Recharts |
| Backend | Python, FastAPI |
| Validation | Pydantic |
| ORM | SQLAlchemy |
| Database | SQLite |
| Database Migrations | Alembic |
| Automated Testing | Pytest |
| API Documentation | Swagger UI |
| Version Control | Git and GitHub |

## Project Structure

```text
paper-trading-tracker/
├── backend/
│   ├── alembic/
│   ├── app/
│   │   ├── database/
│   │   ├── models/
│   │   ├── routers/
│   │   ├── schemas/
│   │   └── services/
│   ├── tests/
│   ├── main.py
│   └── requirements.txt
├── frontend/
├── docs/
├── alembic.ini
├── pytest.ini
├── .gitignore
└── README.md
```

## Backend Features

### Instrument Management

- Create, retrieve, update and delete instruments
- Validate instrument-specific fields
- Prevent modification of instruments with linked positions
- Validate strike prices, expiry dates and lot sizes

### Position Management

- Create and retrieve positions
- Support whole stock quantities
- Support fractional mutual fund units
- Support futures and options lots
- Delete positions and associated price histories

### Price Management

- Record manual price entries
- Retrieve historical prices
- Update eligible price entries
- Prevent duplicate price dates
- Protect entry price records
- Validate price precision and dates

### Performance Engine

- Invested value
- Current value
- Profit and loss
- Percentage returns
- Fractional quantity calculations
- Futures contract values
- Options premium calculations
- Contract expiry detection

### Portfolio Summary

- Total investment value
- Total current value
- Combined profit and loss
- Weighted investment returns
- Profitable position count
- Loss-making position count
- Break-even position count
- Unpriced position count
- Separate futures profit and loss

## Backend Setup

The following instructions use Windows PowerShell.

### 1. Clone the repository

```powershell
git clone https://github.com/nollushanmukh-coder/Paper-trading-tracker.git
Set-Location Paper-trading-tracker
```

The current backend development branch is:

```powershell
git switch feature/backend-api-testing
```

### 2. Create a virtual environment

```powershell
python -m venv .venv
```

### 3. Activate the virtual environment

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```powershell
python -m pip install -r backend/requirements.txt
```

### 5. Apply database migrations

Run from the project root.

```powershell
python -m alembic upgrade head
```

### 6. Start the backend server

```powershell
python -m uvicorn main:app --app-dir backend --reload
```

## API Documentation

Once the backend server is running:

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

## API Endpoints

### General

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Application status |
| GET | `/api/health` | Health check |

### Instruments

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/instruments/` | List instruments |
| POST | `/api/instruments/` | Create instrument |
| PATCH | `/api/instruments/{instrument_id}` | Update instrument |
| DELETE | `/api/instruments/{instrument_id}` | Delete instrument |

### Positions

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/positions/` | List positions |
| POST | `/api/positions/` | Create position |
| GET | `/api/positions/{position_id}` | Retrieve position details |
| DELETE | `/api/positions/{position_id}` | Delete position |

### Price Entries

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/positions/{position_id}/entries` | Add price |
| PATCH | `/api/positions/{position_id}/entries/{entry_id}` | Update price |
| DELETE | `/api/positions/{position_id}/entries/{entry_id}` | Delete price |

### Portfolio

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/portfolio/summary` | Retrieve portfolio performance |

## Financial Calculation Rules

- Prices and strike prices support up to four decimal places.
- Mutual fund quantities support up to three decimal places.
- Scaled integers are used for price and quantity storage.
- Decimal arithmetic is used for performance calculations.
- Futures contract values are excluded from invested capital.
- Futures profit and loss contribute to combined profit and loss.
- Portfolio percentage returns exclude futures.
- Positions without sufficient price data are excluded from
  financial totals.
- Expired contracts retain their latest recorded prices.
- Margin calculations and automatic settlement are outside
  the current scope.

## Automated Testing

The backend uses Pytest with an isolated test database.

### Run all tests

```powershell
python -m pytest -q
```

### Run tests with detailed output

```powershell
python -m pytest -v
```

### Run portfolio API tests

```powershell
python -m pytest backend/tests/test_portfolio_api.py -v
```

### Testing Milestone

220 automated tests passing as of January 1, 2027.

Test coverage includes:

- API health checks
- Instrument management
- Position management
- Price entry management
- Input validation
- Database transactions
- Financial calculations
- Futures and options calculations
- Portfolio calculations
- Portfolio API integration

## Version 1 Scope

- Manual price entry
- Position management
- Individual investment performance
- Portfolio performance summaries
- Historical price records
- Charts and history tables

## Out of Scope for Version 1

- Real-money trading
- Broker integration
- Automatic market-price APIs
- Selling positions
- Brokerage and transaction charges
- Margin calculations
- User authentication
- Watchlists

## Development Workflow

- Develop features on separate Git branches.
- Run automated tests before committing.
- Review staged changes.
- Push completed work to GitHub.
- Review changes before merging into main.

## Additional Documentation

- [API Reference](docs/claude/api.md)
- [Data Model](docs/claude/data-model.md)
- [Financial Formulas](docs/claude/formulas.md)
- [MVP Scope](docs/claude/mvp-scope.md)

## Disclaimer

This application is an educational simulation only.

Its calculations are simplified and do not represent actual
exchange trading, brokerage costs, taxes, margin requirements
or settlement processes.