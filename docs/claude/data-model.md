# Data model (proposed design)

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
