"""Fee calculation service using fee_rules table."""
from datetime import datetime
from app.database import execute_query


def calculate_fee(conn, year_of_passing: str, request_type: str) -> dict:
    """Calculate fee based on year of passing and request type.

    Returns dict with base_amount, gst_amount, amount_payable.
    """
    # Government requests are free
    if request_type.lower() == "government":
        return {"base_amount": 0, "gst_amount": 0, "amount_payable": 0}

    # Handle "Pursuing" case
    if year_of_passing.lower() == "pursuing":
        years_ago = 0
    else:
        try:
            years_ago = datetime.now().year - int(year_of_passing)
            if years_ago < 0:
                years_ago = 0
        except (ValueError, TypeError):
            years_ago = 0

    if request_type.lower() == "urgent":
        rule = execute_query(
            conn,
            "SELECT * FROM fee_rules WHERE request_type = 'Urgent' AND is_active = TRUE LIMIT 1",
            fetch_one=True,
        )
    else:
        rule = execute_query(
            conn,
            """SELECT * FROM fee_rules
               WHERE request_type = 'Regular' AND is_active = TRUE
                 AND min_years_ago <= %s
                 AND (max_years_ago >= %s OR max_years_ago IS NULL)
               ORDER BY min_years_ago ASC LIMIT 1""",
            (years_ago, years_ago),
            fetch_one=True,
        )

    if not rule:
        # Fallback to max regular rule
        rule = execute_query(
            conn,
            "SELECT * FROM fee_rules WHERE request_type = 'Regular' AND is_active = TRUE ORDER BY base_amount DESC LIMIT 1",
            fetch_one=True,
        )

    if not rule:
        return {"base_amount": 2000, "gst_amount": 360, "amount_payable": 2360}

    base_amount = float(rule["base_amount"])
    gst_pct = float(rule["gst_percentage"])
    gst_amount = round(base_amount * gst_pct / 100, 2)
    amount_payable = round(base_amount + gst_amount, 2)

    return {
        "base_amount": base_amount,
        "gst_amount": gst_amount,
        "amount_payable": amount_payable,
    }
