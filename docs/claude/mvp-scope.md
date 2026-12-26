# Version 1 scope

## In scope
- Paper positions for Stocks, Mutual Funds and F&O.
- F&O: simulated long (buy) Futures, CE and PE only.
- Manual price/NAV entry. No API needed.
- Summary metrics, history table and chart.

## Out of scope
- Watchlist (maybe a later version).
- Margin, brokerage and transaction charges.
- Selling/short positions, real trading, market-data APIs, login.

## Approved rules
- Every F&O figure is labelled "Simplified educational simulation".
- The first price added is the entry price. Its date is the entry date.
- Entry date is not the date you typed the record.
- Earlier-dated prices stay visible but are excluded from calculations.
- The backend blocks deleting or re-dating the entry price.
- The entry price value can be corrected.
- To restart, delete the whole position (after confirmation) and create a new one.
- F&O: enter positive whole lots.
- Lots, lot size and stock shares: 2 and 2.0 both mean 2; 2.5 is rejected.
- Total quantity = lots x lot size.
- Stock shares are positive whole numbers.
- Mutual fund units allow up to 3 decimals.
- Extra decimals are rejected, never rounded.
- Future dates are rejected. F&O dates after expiry are rejected.
- Stock quantity, MF units, lots and lot size cannot be edited after
  position creation.
- Expired F&O contracts are only marked "Expired". No automatic
  settlement and no invented settlement price or final value.
- A contract is active on its expiry day and expired from the next day (India).
- Expired positions still accept and correct prices dated up to expiry.
- Their value uses the last recorded price, labelled "not a settlement value".
- A price dated today is allowed.
- CSV import is not started until manual entry works.
- Field names and URLs may be refined in Phase 1.
- An instrument with no positions can be edited or deleted.
- With any linked position, its important details are locked and it
  cannot be deleted. Delete its positions (after confirmation) first.

## Assumptions (to confirm)
- "Important details" means every instrument field, including the name.
- If several positions use an instrument, all must be deleted to unlock it.
