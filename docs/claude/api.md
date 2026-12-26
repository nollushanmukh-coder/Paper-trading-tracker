# API contract (proposed)

Prices and mutual fund units travel as text ("123.45") to avoid float errors.
The backend converts them to scaled integers.

| Method | URL | Purpose |
|---|---|---|
| GET | /health | Is the server running? |
| GET, POST | /instruments | List or create instruments |
| PATCH | /instruments/{id} | Edit, only if no positions use it |
| DELETE | /instruments/{id} | Delete, only if no positions use it |
| GET, POST | /positions | List or create positions |
| GET | /positions/{id} | Position, summary and history |
| DELETE | /positions/{id} | Delete position and its prices |
| POST | /positions/{id}/entries | Add a price |
| PATCH | /positions/{id}/entries/{entry_id} | Correct a price or date |
| DELETE | /positions/{id}/entries/{entry_id} | Delete a price |

## Errors
- 404: record not found
- 409: duplicate date, deleting/re-dating the entry price, or
  editing/deleting an instrument that has positions
- 422: invalid input, including future date, date after expiry,
  fractional lots or too many decimals

Lots, lot size and stock shares may be sent as numbers or text
(2 or 2.0 means 2; 2.5 is rejected). Mutual fund
units and all prices are sent as text.

F&O responses include is_expired. There is no endpoint to edit
a position's quantity or lots.

The frontend asks for confirmation before deleting a position.
Summary and history arrive with the calculation phase (Phase 2).
