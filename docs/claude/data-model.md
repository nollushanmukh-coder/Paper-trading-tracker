# Data Model - Implemented Backend Architecture

One instrument has many positions. One position has many price entries.

## instrument
| Field | Notes |
|---|---|
| id | primary key |
| category | STOCK, MF or FNO |
| name | required |
| underlying | F&O only |
| contract_type | F&O only: FUT, CE or PE |
| strike_scaled | CE/PE only |
| expiry_date | F&O only |
| lot_size | F&O only, positive whole number |

## position
| Field | Notes |
|---|---|
| id | primary key |
| instrument_id | links to instrument |
| quantity_scaled | STOCK and MF only (x 1,000) |
| lots | F&O only, positive whole number |
| created_at | when it was created |

## price_entry
| Field | Notes |
|---|---|
| id | primary key |
| position_id | links to position |
| price_date | required; the day the price belongs to |
| price_scaled | greater than 0 (x 10,000) |
| source | MANUAL for now |
| is_entry | set by the backend for the first price only |
| created_at | set by the backend when the record is typed |

Rules: one price per position per date; one entry price per position;
deleting a position also deletes its prices.
Summary metrics, total quantity and entry date are worked out when
requested, not stored. Entry date = price_date of the is_entry row.

## Date checks (on add and on edit)
- price_date must not be later than today in India (Asia/Kolkata).
- F&O: price_date must not be later than expiry_date (expiry day is allowed).

## Whole numbers
The backend reads lots, lot size and shares as exact decimals, checks
there is no fractional part, then normalizes them (2.0 -> 2). 2.5 is rejected.
Lots and lot size are stored as plain integers; stock shares use the
x 1,000 quantity scale (2 shares -> 2000).

## Expiry status
is_expired = today (India) is later than expiry_date. It is calculated,
not stored, so it cannot go out of date.

## No quantity editing
quantity_scaled and lots are set at position creation only.
lot_size is locked while any position uses the instrument.

## Instrument lock (backend)
- No linked positions: all fields can be edited (and re-validated),
  and the instrument can be deleted.
- One or more linked positions: every field, including name, is locked
  and deletion is refused.
- The foreign key position.instrument_id restricts instrument deletion.
- Deleting the last linked position unlocks the instrument.

## Entry-price protection (backend)
- Deleting the is_entry row is refused.
- Changing its price_date is refused.
- Clients cannot set or change is_entry, created_at or position_id.
- Deleting the whole position removes all its prices.
  SQLite needs foreign keys switched on for this cascade.

## Database Technology

- Database: SQLite
- ORM: SQLAlchemy
- Migration management: Alembic
- Foreign key enforcement: Enabled
- Relationship structure: One-to-many

## Entity Relationships

- One instrument can have multiple positions.
- One position belongs to one instrument.
- One position can have multiple price entries.
- One price entry belongs to one position.

## Derived Performance Data

Performance metrics are calculated dynamically.

The backend derives performance using stored positions,
instrument details and price histories.

### Position Performance

- Quantity
- Entry price
- Latest price
- Invested value
- Current value
- Profit and loss
- Return percentage
- Entry contract value for futures
- Current contract value for futures
- Expiry status

### Portfolio Performance

- Total positions
- Profitable positions
- Loss-making positions
- Break-even positions
- Unpriced positions
- Priced futures positions
- Total invested value
- Total current value
- Investment profit and loss
- Futures profit and loss
- Combined profit and loss
- Investment return percentage

Portfolio summaries are calculated on request.
No additional portfolio summary table is required.

## Database Integrity

- Each price entry must reference an existing position.
- Each position must reference an existing instrument.
- Duplicate price dates within a position are prohibited.
- Instruments with linked positions cannot be deleted.
- Deleting a position removes its associated price entries.
- Entry price records are protected by backend validation.
- Database transactions use a shared commit helper.

## Numeric Storage Limits

SQLite signed integer maximum:

9223372036854775807

The backend applies storage limits to supported numeric inputs.

| Data | Storage Method |
|---|---|
| Price | Scaled integer x 10000 |
| Strike | Scaled integer x 10000 |
| Stock quantity | Scaled integer x 1000 |
| Mutual fund quantity | Scaled integer x 1000 |
| Lots | Integer |
| Lot size | Integer |

## Database Migrations

Current migrations:

1. 938f246ab918 - Create initial database tables.
2. f0c1ff262c6a - Add unique price entry per position and date.

Apply migrations from the project root.

`python -m alembic upgrade head`

Check the current migration revision.

`python -m alembic current`

## Testing Strategy

Automated backend tests use an isolated SQLite test database.

The test environment enables foreign key enforcement and
overrides the application's database dependency.

Development database records remain separate from test data.
