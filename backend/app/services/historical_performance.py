from decimal import Decimal, localcontext


def calculate_price_history(prices):
    ordered = sorted(prices, key=lambda p: p.price_date)

    if ordered and sum(p.is_entry for p in ordered) != 1:
        raise ValueError("Expected exactly one entry price")

    rows = []
    previous = high = worst = deepest = None

    with localcontext() as context:
        context.prec = 50

        for record in ordered:
            if record.price_scaled <= 0:
                raise ValueError("Price must be positive")

            price = Decimal(record.price_scaled) / 10000

            change = drawdown = None

            if record.is_entry:
                kind = "ENTRY"
                high = price
                drawdown = Decimal("0")

            elif previous is None:
                kind = "BACKGROUND"

            else:
                kind = "COUNTED"

                high = max(high, price)

                change = (
                    (price - previous) * 100 / previous
                )

                drawdown = (
                    (price - high) * 100 / high
                )

                worst = (
                    change if worst is None
                    else min(worst, change)
                )

                deepest = (
                    drawdown if deepest is None
                    else min(deepest, drawdown)
                )

            if kind != "BACKGROUND":
                previous = price

            rows.append({
                "price_date": record.price_date,
                "price": price,
                "classification": kind,
                "change_pct": change,
                "running_high": high,
                "from_high_pct": drawdown,
            })

    return {
        "rows": rows,
        "highest_price": high,
        "worst_change_pct": worst,
        "max_drawdown_pct": deepest,
    }
