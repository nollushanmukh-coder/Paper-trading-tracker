# Formulas

## Terms
- Q: shares or units; for F&O, total quantity = lots x lot size
- P0: entry price (first price added)
- Price date: the day the price belongs to
- Entry date: price date of the first price added
- Created at: when the record was typed (never used to classify prices)
- Pt: latest counted price, by date
- Counted prices: dated on or after the entry date
- Background prices: dated before it; shown, but not calculated

## Metrics (counted prices only)
- Entry cost = Q x P0
- Paper value = Q x Pt
- Gain/loss = paper value - entry cost
- Gain/loss % = gain/loss / entry cost x 100
- Day change % = (price - previous counted price) / previous x 100
- From high % = (price - highest price so far) / highest x 100
- Worst single-day move = smallest day change %
- Deepest fall = smallest from-high %

With only the entry price, worst move and deepest fall show "-".
Background rows show "-" for day change, from high and value.

A price added later but dated after the entry date is counted, and
later day changes are recalculated.

## Worked example (Q = 10)
| Added | Price date | Price | Type | Day change | From high |
|---|---|---|---|---|---|
| 1st | 10 Dec | 100 | Entry | - | 0% |
| 2nd | 12 Dec | 120 | Counted | +20% | 0% |
| 3rd | 8 Dec | 80 | Background | - | - |
| 4th | 15 Dec | 90 | Counted | -25% | -25% |

Result: cost 1000, value 900, gain/loss -100 (-10%),
worst move -25%, deepest fall -25%.

## F&O (simplified educational simulation)
Long only.
- Total quantity = lots x lot size
- Value = Pt x total quantity
- Gain/loss = (Pt - P0) x total quantity
Futures use the futures price; CE and PE use the premium.
For futures, "value" is full contract value, not margin.

Example (made-up lot size 50): 2 lots = 100 total quantity.
Price 100 to 110: value 11000, gain +1000.

## Precision
| What | Scale | Example |
|---|---|---|
| Price, NAV, strike | x 10,000 (4 decimals) | 123.45 -> 1234500 |
| Stock shares, MF units | x 1,000 (3 decimals) | 12.345 -> 12345 |
| F&O lots, lot size | not scaled | 2 -> 2 |

- Stock shares must be whole numbers.
- Stock/MF value = price_scaled x quantity_scaled / 10,000,000
- F&O value = price_scaled x lots x lot_size / 10,000
- Use Python Decimal, never float. Round only for display (2 decimals, half up).
- Reject extra decimal places instead of silently rounding them.

## Input checks
| Input | Accepted | Rejected |
|---|---|---|
| Lots, lot size, stock shares | 1, 2, 2.0 (means 2) | 0, -1, 1.5, 2.5 |
| MF units | 12, 12.5, 12.345 | 0, 12.3456 |
| Price/NAV | 45.6789 | 0, 45.67891 |

## Expired F&O
No settlement is calculated. Value and gain/loss use the last recorded
counted price, labelled "Last recorded price, not a settlement value".
With no price recorded, they show "-".

## Portfolio Performance Calculations

### Total Invested Value

Total invested value is the sum of invested values across
all eligible priced positions.

Includes:
- Stocks
- Mutual funds
- Call options
- Put options

Excludes:
- Futures contract values
- Positions without sufficient price data

### Total Current Value

Total current value is the sum of current values across
all eligible priced non-futures positions.

### Investment Profit and Loss

Investment P&L = Total Current Value - Total Invested Value

### Futures Profit and Loss

Futures P&L = (Latest Price - Entry Price) x Lots x Lot Size

Aggregate futures P&L is the sum across priced futures positions.

### Combined Portfolio Profit and Loss

Total P&L = Investment P&L + Futures P&L

### Portfolio Return Percentage

Return % = (Investment P&L / Total Invested Value) x 100

When total invested value is zero, return percentage is null.

Futures P&L is excluded from this percentage because margin
and actual capital allocation are unsupported.

### Weighted Return Example

| Instrument | Invested | Current | Return |
|---|---:|---:|---:|
| Stock A | 1000 | 1500 | 50% |
| Stock B | 9000 | 8100 | -10% |
| Total | 10000 | 9600 | -4% |

Portfolio return = ((9600 - 10000) / 10000) x 100

Result = -4%

Individual percentage returns must never be simply averaged.

### Position Classification

| Condition | Classification |
|---|---|
| P&L greater than zero | Profitable |
| P&L less than zero | Loss-making |
| P&L equal to zero | Break-even |
| Insufficient price data | Unpriced |

Priced futures participate in profit and loss classification.

### Special Cases

- Empty portfolios return zero monetary totals.
- Empty portfolios return null percentage returns.
- A single recorded entry price produces break-even performance.
- Unpriced positions are counted separately.
- Expired contracts retain their latest recorded prices.
- Calculations use Python Decimal arithmetic.
- Performance and portfolio calculations use 50-digit decimal precision.
- Rounding is reserved for presentation.

## Implementation Status

### Implemented

- Individual position performance
- Portfolio performance aggregation
- Weighted portfolio returns
- Futures contract valuation
- Options premium valuation
- Profit and loss classification
- Contract expiry detection
- Missing price handling

### Planned Historical Analytics

The following formulas are part of the intended Version 1 design.
They are not yet exposed by the reviewed performance implementation.

- Day change percentage
- Running historical high
- Percentage decline from historical high
- Worst single-day movement
- Maximum drawdown
- Historical portfolio valuation
- Background price classification for historical metrics

Historical analytics must exclude prices dated before the entry
date from performance calculations while preserving their visibility.