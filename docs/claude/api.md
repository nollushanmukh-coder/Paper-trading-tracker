# Paper Trading Tracker API • v1.0.0

The paths below include the full prefix. Append them to the server origin, for example `http://127.0.0.1:8000` if that is where your backend runs. Replace each placeholder with the ID returned by the server. Preserve collection trailing slashes.

## Operations

| Method | Path | JSON body | Success | Action |
|---|---|---|---|---|
| GET | `/` | — | 200 | Home |
| GET | `/api/health` | — | 200 | Health Check |
| GET | `/api/instruments/` | — | 200 | List Instruments |
| POST | `/api/instruments/` | InstrumentCreate | 201 | Create Instrument |
| PATCH | `/api/instruments/{instrument_id}` | InstrumentUpdate | 200 | Update Instrument |
| DELETE | `/api/instruments/{instrument_id}` | — | 204 | Delete Instrument |
| GET | `/api/positions/` | — | 200 | List Positions |
| POST | `/api/positions/` | PositionCreate | 201 | Create Position |
| GET | `/api/positions/{position_id}` | — | 200 | Get Position |
| DELETE | `/api/positions/{position_id}` | — | 204 | Delete Position |
| POST | `/api/positions/{position_id}/entries` | PriceEntryCreate | 201 | Add Price Entry |
| PATCH | `/api/positions/{position_id}/entries/{entry_id}` | PriceEntryUpdate | 200 | Update Price Entry |
| DELETE | `/api/positions/{position_id}/entries/{entry_id}` | — | 204 | Delete Price Entry |

## First working flow

Send JSON with Content-Type application/json. Example IDs 3 and 7 are illustrative. Read the actual IDs from each response.

1. POST `/api/instruments/` with `{"category":"STOCK","name":"RELIANCE"}`. Save its id.
2. POST `/api/positions/` with `{"instrument_id":3,"quantity":10}`. Save the position id.
3. POST `/api/positions/7/entries` with `{"price_date":"2026-01-02","price":"1500.1234"}`.
4. GET `/api/positions/7` and read `position` and `price_history`. Expect the price_scaled value 15001234 and is_entry true for the first recorded price.

## Request rules

- InstrumentCreate requires category (STOCK, MF or FNO) and name (1–100 characters after trimming). Omit F&O fields for stocks and mutual funds.
- FNO requires underlying, contract_type (FUT, CE or PE), expiry_date (YYYY-MM-DD) and positive integer lot_size. Send lot_size as a JSON integer. A positive strike string is required for CE and PE and forbidden for FUT.
- InstrumentUpdate accepts a subset of these fields. Send only changed values. The combined result must satisfy creation rules. Instruments with positions cannot be edited or deleted.
- PositionCreate requires a positive integer instrument_id. For STOCK send positive whole quantity. For MF send positive quantity as decimal text, for example `"10.125"`. For FNO send positive whole lots only. The quantity and lots schemas allow a string or integer. Never send both. Contract units equal lots × lot_size. No position quantity or lot editing route exists.
- PriceEntryCreate requires price_date and price. PriceEntryUpdate accepts price and/or price_date. Send prices and strikes as positive decimal strings with at most four decimal places. MF units allow three places. Never silently round.
- Dates use YYYY-MM-DD. Today in Asia/Kolkata is allowed. Reject future dates and dates after F&O expiry. The expiry day itself is allowed if it has arrived. No automatic settlement.
- The first price recorded stays the entry even if an earlier date is added later. Use is_entry, not array order. The entry amount can be corrected. Its date cannot change and it cannot be deleted individually. One price per position per date.
- Ask for confirmation before deleting a position. Deleting it also removes its entire price history.

## Reading responses

The route table and input types come from the supplied OpenAPI 3.1 export. Its JSON success schemas are unspecified. The following shapes reflect the shared handlers and tests. Verify against the running branch before generating frontend types.

- Health returns status and application. Root returns message.
- Instrument and position lists return arrays. Creates and updates return the saved record. DELETE returns 204 with no body. Do not call response.json() on 204.
- Instrument fields include id, category, name, underlying, contract_type, strike_scaled, expiry_date and lot_size. F&O-specific values may be null.
- Position fields include id, instrument_id, quantity_scaled, lots and created_at. Position detail returns an object with position and price_history, ordered by price_date then id. A new position has an empty history.
- Price entries include id, position_id, price_date, price_scaled, source, is_entry and created_at. Manual prices use source MANUAL.
- Divide price_scaled and strike_scaled by 10,000 and quantity_scaled by 1,000 for display. Preserve null as missing. Large integers can exceed JavaScript's safe integer range. Agree on lossless parsing before supporting extreme values.

## Errors and client behavior

| Status | Meaning | Client action |
|---|---|---|
| 404 | Instrument, position or scoped price entry missing | Refresh the relevant record or list. |
| 409 | Duplicate date, protected entry date or deletion, or linked instrument edit/delete | Show the conflict and keep saved data. |
| 422 | Invalid request, quantity, date, precision or storage range | Display the validation message near the input. |

Read detail as either a string or an array of validation objects with loc and msg. The export describes validation arrays but does not enumerate all runtime errors. Keep user input on failed requests.

## Pending contract work

Price history is already available. Performance summary and is_expired were proposed but are absent from the reviewed handlers. Do not assume either exists. Confirm their definitions with the backend owner. Add explicit success models and document runtime errors in FastAPI, then regenerate OpenAPI and compare it with real responses.
