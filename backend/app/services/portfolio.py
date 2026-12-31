from decimal import Decimal, localcontext

from app.services.performance import calculate_position_summary


def calculate_portfolio_summary(positions):

    with localcontext() as context:
        context.prec = 50

        total_invested = Decimal("0")
        total_current = Decimal("0")
        futures_profit_loss = Decimal("0")

        total_positions = 0
        profitable_positions = 0
        loss_positions = 0
        break_even_positions = 0
        unpriced_positions = 0
        futures_positions = 0

        for position in positions:

            total_positions += 1

            summary = calculate_position_summary(position)

            if summary is None:
                unpriced_positions += 1
                continue

            profit_loss = summary["profit_loss"]

            if profit_loss > 0:
                profitable_positions += 1

            elif profit_loss < 0:
                loss_positions += 1

            else:
                break_even_positions += 1

            if summary.get("contract_type") == "FUT":
                futures_positions += 1
                futures_profit_loss += profit_loss
                continue

            total_invested += summary["invested_value"]
            total_current += summary["current_value"]

        investment_profit_loss = (
            total_current - total_invested
        )

        total_profit_loss = (
            investment_profit_loss + futures_profit_loss
        )

        return_percentage = None

        if total_invested > 0:
            return_percentage = (
                investment_profit_loss / total_invested
            ) * 100

        return {
            "total_positions": total_positions,
            "profitable_positions": profitable_positions,
            "loss_positions": loss_positions,
            "break_even_positions": break_even_positions,
            "unpriced_positions": unpriced_positions,
            "futures_positions": futures_positions,
            "total_invested": total_invested,
            "total_current": total_current,
            "investment_profit_loss": investment_profit_loss,
            "futures_profit_loss": futures_profit_loss,
            "total_profit_loss": total_profit_loss,
            "return_percentage": return_percentage
        }