# Paper Trading Tracker API - v1.0.0

## Overview

The Paper Trading Tracker API provides endpoints for managing
instruments, investment positions, historical prices and
portfolio performance.

### Base URL

```text
http://127.0.0.1:8000
```

### Interactive Documentation

```text
http://127.0.0.1:8000/docs
```

### Request Format

- Content-Type: application/json
- Dates: YYYY-MM-DD
- Prices: Decimal strings
- IDs: Positive integers
- Preserve collection trailing slashes.

## 1. API Operations

| Method | Path | Success | Description |
|---|---|---|---|
| GET | `/` | 200 | Application status |
| GET | `/api/health` | 200 | Health check |
| GET | `/api/instruments/` | 200 | List instruments |
| POST | `/api/instruments/` | 201 | Create instrument |
| PATCH | `/api/instruments/{instrument_id}` | 200 | Update instrument |
| DELETE | `/api/instruments/{instrument_id}` | 204 | Delete instrument |
| GET | `/api/positions/` | 200 | List positions |
| POST | `/api/positions/` | 201 | Create position |
| GET | `/api/positions/{position_id}` | 200 | Position details |
| DELETE | `/api/positions/{position_id}` | 204 | Delete position |
| POST | `/api/positions/{position_id}/entries` | 201 | Add price |
| PATCH | `/api/positions/{position_id}/entries/{entry_id}` | 200 | Update price |
| DELETE | `/api/positions/{position_id}/entries/{entry_id}` | 204 | Delete price |
| GET | `/api/portfolio/summary` | 200 | Portfolio summary |

## 2. Instrument Management

### Create Stock

POST `/api/instruments/`

```json
{
  "category": "STOCK",
  "name": "RELIANCE"
}
```

### Create Mutual Fund

POST `/api/instruments/`

```json
{
  "category": "MF",
  "name": "Example Growth Fund"
}
```

### Create Futures Contract

POST `/api/instruments/`

```json
{
  "category": "FNO",
  "name": "NIFTY FUT",
  "underlying": "NIFTY",
  "contract_type": "FUT",
  "expiry_date": "2030-12-26",
  "lot_size": 50
}
```

### Create Call Option

POST `/api/instruments/`

```json
{
  "category": "FNO",
  "name": "NIFTY 25000 CE",
  "underlying": "NIFTY",
  "contract_type": "CE",
  "strike": "25000",
  "expiry_date": "2030-12-26",
  "lot_size": 50
}
```

For put options, use PE as the contract type.

### Validation Rules

- Supported categories are STOCK, MF and FNO.
- Instrument names must contain 1 to 100 characters after trimming.
- Whitespace-only names are rejected.
- FNO requires underlying, contract type, expiry date and lot size.
- Options require a positive strike price.
- Futures cannot contain a strike price.
- Lot size must be a positive integer within SQLite storage limits.
- Stocks and mutual funds must omit FNO-specific fields.
- Instruments with linked positions cannot be edited or deleted.

### Update Instrument

PATCH `/api/instruments/{instrument_id}`

```json
{
  "name": "Updated Instrument"
}
```

Send only the fields being modified.

The resulting instrument must satisfy all creation rules.

## 3. Position Management

### Create Stock Position

POST `/api/positions/`

```json
{
  "instrument_id": 1,
  "quantity": 10
}
```

### Create Mutual Fund Position

```json
{
  "instrument_id": 2,
  "quantity": "10.125"
}
```

### Create FNO Position

```json
{
  "instrument_id": 3,
  "lots": 2
}
```

All example IDs are illustrative. Use actual IDs returned
by the backend.

### Validation Rules

- Stock quantities must be positive whole numbers.
- Mutual fund quantities support three decimal places.
- FNO positions require positive whole lots.
- Never submit quantity and lots together.
- Position quantity and lot editing are currently unsupported.
- Deleting a position also deletes its price history.

## 4. Price Entry Management

### Add Price Entry

POST `/api/positions/{position_id}/entries`

```json
{
  "price_date": "2026-01-01",
  "price": "1500.1234"
}
```

### Update Price Entry

PATCH `/api/positions/{position_id}/entries/{entry_id}`

```json
{
  "price": "1550.50"
}
```

### Validation Rules

- Prices must be positive and finite.
- Prices support up to four decimal places.
- Future price dates are rejected.
- FNO price dates cannot exceed contract expiry.
- The expiry date itself is allowed if it has arrived.
- Only one price entry per position per date is permitted.
- The first recorded price becomes the entry price.
- Adding an earlier historical price does not replace the entry.
- The entry price amount can be corrected.
- The entry price date cannot be changed.
- Entry prices cannot be deleted individually.
- Manual price entries use source MANUAL.

## 5. Position Performance

GET `/api/positions/{position_id}`

The response contains four main fields.

| Field | Description |
|---|---|
| position | Position information |
| price_history | Historical price records |
| performance | Calculated performance or null |
| is_expired | Contract expiry status |

### Performance Fields

| Field | Description |
|---|---|
| quantity | Actual investment units |
| entry_price | Original entry price |
| latest_price | Latest recorded price by date |
| invested_value | Initial investment value |
| current_value | Latest investment value |
| profit_loss | Profit or loss |
| return_percentage | Percentage return |
| lots | Number of FNO lots |
| lot_size | Units per lot |
| contract_type | FUT, CE or PE |
| entry_contract_value | Initial futures contract value |
| current_contract_value | Latest futures contract value |

Some fields are only applicable to specific instruments.

### Performance Behaviour

- Positions without sufficient price data return null performance.
- A single entry price produces zero profit or loss.
- Futures contract values are reported separately.
- Futures invested value, current value and percentage return
  are null because margin calculations are unsupported.
- Expiry detection uses the Asia/Kolkata timezone.
- Contracts become expired after their expiry date.
- Automatic settlement is unsupported.

## 6. Portfolio Summary API

GET `/api/portfolio/summary`

Returns aggregate performance across all stored positions.

### Example Response

```json
{
  "total_positions": 4,
  "profitable_positions": 1,
  "loss_positions": 0,
  "break_even_positions": 1,
  "unpriced_positions": 2,
  "futures_positions": 0,
  "total_invested": "49502.50",
  "total_current": "49755.0",
  "investment_profit_loss": "252.50",
  "futures_profit_loss": "0",
  "total_profit_loss": "252.50",
  "return_percentage": "0.51007524872481187818797030453007423867481440331296"
}
```

### Response Field Definitions

| Field | Description |
|---|---|
| total_positions | All positions |
| profitable_positions | Positions with positive P&L |
| loss_positions | Positions with negative P&L |
| break_even_positions | Positions with zero P&L |
| unpriced_positions | Positions lacking sufficient price data |
| futures_positions | Priced futures positions |
| total_invested | Investment value excluding futures |
| total_current | Current value excluding futures |
| investment_profit_loss | Non-futures profit and loss |
| futures_profit_loss | Futures profit and loss |
| total_profit_loss | Combined profit and loss |
| return_percentage | Investment return excluding futures |

### Calculation Rules

- Unpriced positions are excluded from financial totals.
- Futures P&L is included in combined P&L.
- Futures contract values are excluded from invested capital.
- Portfolio returns use aggregate invested capital.
- Individual return percentages are never simply averaged.
- Return percentage is null when eligible invested capital is zero.
- Expired contracts use their latest recorded prices.
- Portfolio values are recalculated when the endpoint is requested.

## 7. Numeric Storage and Display

| Field | Storage Scale | Display Conversion |
|---|---|---|
| price_scaled | 10000 | Divide by 10000 |
| strike_scaled | 10000 | Divide by 10000 |
| quantity_scaled | 1000 | Divide by 1000 |

### Examples

| Stored Value | Field | Actual Value |
|---|---|---|
| 15001234 | price_scaled | 1500.1234 |
| 250000000 | strike_scaled | 25000 |
| 10125 | quantity_scaled | 10.125 |

Performance and portfolio decimal values are already calculated
in actual units. Do not scale them again.

Preserve decimal strings during processing.

Large integer values may exceed JavaScript's safe integer range.
Use lossless parsing where necessary.

## 8. Frontend Dashboard Guidelines

### Suggested Dashboard Cards

- Total Invested
- Current Value
- Total Profit and Loss
- Investment Return Percentage
- Total Positions
- Profitable Positions
- Loss-making Positions
- Unpriced Positions

### Display Rules

- Format monetary dashboard totals using Indian rupees.
- Display dashboard totals to two decimal places.
- Preserve up to four decimal places for individual prices.
- Preserve up to three decimal places for mutual fund quantities.
- Display percentage returns to two decimal places.
- Do not multiply return_percentage by 100 again.
- Display unavailable returns as N/A.
- Distinguish missing values from zero.
- Use green for profits and red for losses.
- Include signs or labels alongside colors.
- Clearly identify futures P&L separately.
- Refresh portfolio data after successful position or price changes.

### Example Display

| API Value | Dashboard Display |
|---|---|
| "49502.50" | ₹49,502.50 |
| "49755.0" | ₹49,755.00 |
| "252.50" | +₹252.50 |
| "-100.00" | -₹100.00 |
| "0.5100752487" | +0.51% |
| null | N/A |

## 9. HTTP Status Codes

| Status | Meaning |
|---|---|
| 200 | Successful retrieval or update |
| 201 | Resource created |
| 204 | Successful deletion without response body |
| 404 | Resource not found |
| 409 | Operation conflicts with existing data |
| 422 | Validation failure |

### Error Handling

The frontend must support detail as either a string or
an array of validation error objects.

Example:

```json
{
  "detail": "Instrument not found"
}
```

### Client Behaviour

- Preserve form input after failed requests.
- Display validation errors near relevant inputs.
- Ask for confirmation before deleting positions.
- Never call response.json() on a 204 response.
- Refresh affected data after successful changes.
- Handle loading, empty and network error states.

## 10. Recommended Integration Flow

1. Verify backend availability using the health endpoint.
2. Retrieve available instruments.
3. Create or select an instrument.
4. Create a position.
5. Add an entry price.
6. Add subsequent price records.
7. Retrieve individual position performance.
8. Retrieve the portfolio summary.
9. Display dashboard metrics.
10. Refresh affected views after modifications.

If the frontend and backend use different origins,
configure CORS or a development proxy before browser integration.

## 11. Testing Status

Backend testing milestone as of January 1, 2027:

- 220 automated tests reported passing.
- 14 portfolio API integration tests.
- Portfolio summary manually verified through Swagger UI.

Use the running OpenAPI documentation to confirm response
schemas before generating frontend types.