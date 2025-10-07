import math
import pandas as pd
import streamlit as st

st.set_page_config(page_title="LTGP & CAC Calculator", page_icon="📈", layout="wide")

# ---------- Helpers ----------
def safe_div(n, d):
    try:
        if d == 0:
            return float("nan")
        return n / d
    except Exception:
        return float("nan")

def months_to_years(months: float) -> float:
    return months / 12.0

def lifetime_from_churn(churn_value: float, period: str) -> float:
    """
    churn_value is in % for the chosen period.
    For monthly churn m, expected lifetime in years ≈ 1 / (m/100) months then divided by 12.
    For annual churn a, lifetime in years ≈ 1 / (a/100).
    """
    rate = churn_value / 100.0
    if rate <= 0:
        return float("inf")
    if period == "Monthly":
        lifetime_months = 1.0 / rate
        return months_to_years(lifetime_months)
    else:
        return 1.0 / rate

def payback_orders(cac, aov, gm):
    gp_per_order = aov * gm
    return cac / gp_per_order if gp_per_order > 0 else float("nan")

def fmt_money(x, currency="A$"):
    if pd.isna(x) or math.isinf(x):
        return "—"
    return f"{currency}{x:,.2f}"

def fmt_num(x, d=2):
    if pd.isna(x) or math.isinf(x):
        return "—"
    return f"{x:,.{d}f}"

def traffic_light(value, low_bad, high_good):
    if pd.isna(value):
        return "⚪"
    if value < low_bad:
        return "🔴"
    if value >= high_good:
        return "🟢"
    return "🟠"

# ---------- UI ----------
st.title("📈 LTGP & CAC Calculator")
st.caption("Calculate Lifetime Gross Profit (LTGP), Customer Acquisition Cost (CAC), and their ratio to assess unit economics.")

with st.sidebar:
    st.header("⚙️ Settings")
    currency = st.selectbox("Currency", ["A$", "$", "€", "£"], index=0)
    ratio_target = st.number_input("Target LTGP/CAC ratio", min_value=0.0, value=3.0, step=0.5)
    st.markdown("---")
    st.write("**Input Mode**")
    input_mode = st.radio(
        "How do you want to enter revenue & margin?",
        ["Period totals (Revenue & COGS)", "Direct margin & AOV"],
        index=0,
    )

    st.markdown("---")
    st.write("**Lifetime Options**")
    lifetime_mode = st.radio(
        "How to set customer lifetime",
        ["Use churn rate", "Enter lifetime (years)"],
        index=0,
    )
    churn_period = st.radio("Churn period", ["Monthly", "Annual"], index=0)
    if lifetime_mode == "Use churn rate":
        churn_pct = st.number_input(f"{churn_period} churn rate (%)", min_value=0.0, value=5.0, step=0.1)
        lifetime_years = lifetime_from_churn(churn_pct, churn_period)
    else:
        lifetime_years = st.number_input("Customer lifetime (years)", min_value=0.0, value=3.0, step=0.25)

st.subheader("1) Inputs")

colA, colB, colC = st.columns([1.2, 1.2, 1])

with colA:
    st.markdown("**Revenue & Margin**")
    if input_mode == "Period totals (Revenue & COGS)":
        period_revenue = st.number_input("Revenue for period", min_value=0.0, value=500_000.0, step=10_000.0)
        period_cogs = st.number_input("COGS for period", min_value=0.0, value=300_000.0, step=10_000.0)
        gross_margin_pct = (safe_div((period_revenue - period_cogs), period_revenue) if period_revenue > 0 else float("nan"))
        # For frequency we still need per-customer assumptions
        customers_in_period = st.number_input("Customers purchasing in period", min_value=0.0, value=5_000.0, step=100.0)
        orders_in_period = st.number_input("Total orders in period", min_value=0.0, value=8_000.0, step=100.0)
        aov = safe_div(period_revenue, orders_in_period) if orders_in_period > 0 else 0.0
        purchase_freq_per_year = st.number_input("Purchase frequency per customer (orders/year)", min_value=0.0, value=2.0, step=0.1)
    else:
        gross_margin_pct = st.number_input("Gross Margin (%)", min_value=0.0, max_value=100.0, value=40.0, step=0.5) / 100.0
        aov = st.number_input("Average Order Value (AOV)", min_value=0.0, value=100.0, step=1.0)
        purchase_freq_per_year = st.number_input("Purchase frequency per customer (orders/year)", min_value=0.0, value=3.0, step=0.1)
        customers_in_period = st.number_input("Active customers (for reference)", min_value=0.0, value=2_000.0, step=100.0)

with colB:
    st.markdown("**CAC**")
    cac_mode = st.radio("How to provide CAC", ["Direct CAC per customer", "Derive from spend & acquisitions"], index=1)
    if cac_mode == "Direct CAC per customer":
        cac_per_customer = st.number_input("CAC per customer", min_value=0.0, value=60.0, step=1.0)
        paid_share_pct = st.number_input("Paid share of acquisitions (%)", min_value=0.0, max_value=100.0, value=100.0, step=1.0)
    else:
        marketing_spend = st.number_input("Marketing spend for period", min_value=0.0, value=120_000.0, step=5_000.0)
        new_customers = st.number_input("New customers acquired (period)", min_value=0.0, value=1_500.0, step=50.0)
        cac_per_customer = safe_div(marketing_spend, new_customers) if new_customers > 0 else float("nan")
        paid_share_pct = st.number_input("Paid share of acquisitions (%)", min_value=0.0, max_value=100.0, value=70.0, step=1.0)

with colC:
    st.markdown("**Notes (optional)**")
    notes = st.text_area("Assumptions / Notes", height=130, placeholder="e.g., Frequency based on last 12 months; CAC is blended; seasonality ignored.")

st.subheader("2) Calculations")

# Normalize gross margin if it came from totals mode
if input_mode == "Period totals (Revenue & COGS)":
    gm = gross_margin_pct if not pd.isna(gross_margin_pct) else float("nan")
else:
    gm = gross_margin_pct

annual_gp_per_cust = aov * gm * purchase_freq_per_year
ltgp_per_customer = annual_gp_per_cust * lifetime_years

ltgp_cac_ratio = safe_div(ltgp_per_customer, cac_per_customer)
cac_ltgp_ratio = safe_div(cac_per_customer, ltgp_per_customer)
orders_to_payback = payback_orders(cac_per_customer, aov, gm)

k1, k2, k3, k4 = st.columns([1,1,1,1])

with k1:
    st.metric(
        label="LTGP per Customer",
        value=fmt_money(ltgp_per_customer, currency),
        help="Lifetime Gross Profit generated by a typical customer."
    )
with k2:
    st.metric(
        label="CAC per Customer",
        value=fmt_money(cac_per_customer, currency),
        help="Average cost to acquire one customer."
    )
with k3:
    indicator = traffic_light(ltgp_cac_ratio, low_bad=1.0, high_good=ratio_target)
    st.metric(
        label=f"LTGP / CAC  {indicator}",
        value=fmt_num(ltgp_cac_ratio),
        help=">1 means profitable on a lifetime basis; many teams target ≥3."
    )
with k4:
    st.metric(
        label="Payback (orders)",
        value=fmt_num(orders_to_payback, d=1),
        help="Number of orders needed (at current margin) to recover CAC."
    )

st.markdown("---")

# Detail table
detail = pd.DataFrame(
    {
        "Metric": [
            "Average Order Value (AOV)",
            "Gross Margin (%)",
            "Purchase Frequency (/yr)",
            "Annual GP per Customer",
            "Lifetime (years)",
            "LTGP per Customer",
            "CAC per Customer",
            "LTGP / CAC",
            "CAC / LTGP",
            "Payback (orders)",
            "Paid Share of Acquisitions (%)",
        ],
        "Value": [
            fmt_money(aov, currency),
            fmt_num(gm * 100, 1) if not pd.isna(gm) else "—",
            fmt_num(purchase_freq_per_year, 2),
            fmt_money(annual_gp_per_cust, currency),
            "∞" if math.isinf(lifetime_years) else fmt_num(lifetime_years, 2),
            fmt_money(ltgp_per_customer, currency),
            fmt_money(cac_per_customer, currency),
            fmt_num(ltgp_cac_ratio, 2),
            fmt_num(cac_ltgp_ratio, 2),
            fmt_num(orders_to_payback, 1),
            fmt_num(paid_share_pct, 1),
        ],
        "Notes": [
            "Input",
            "From totals or entered directly",
            "Input",
            "AOV × GM × Freq",
            "From churn or entered directly",
            "Annual GP × Lifetime",
            "Input or Spend/New Customers",
            "Health of unit economics",
            "Inverse of LTGP/CAC",
            "CAC / (AOV × GM)",
            "Context for blended vs paid CAC",
        ],
    }
)

st.dataframe(detail, use_container_width=True)

# Download
csv = detail.to_csv(index=False).encode("utf-8")
st.download_button(
    "Download metrics as CSV",
    data=csv,
    file_name="ltgp_cac_metrics.csv",
    mime="text/csv",
)

st.markdown("#### Quick Guidance")
st.markdown(
    f"""
- **Aim for LTGP/CAC ≥ {ratio_target:.1f}** (green). Between **1.0–{ratio_target:.1f}** is workable but watch cash; **<1.0** is value-destructive.
- **Payback (orders)** helps you sanity-check cash flow: the fewer orders to breakeven, the better.
- Use **Monthly churn** if you have it; it gives a more granular, realistic lifetime than a guess.
- To pressure-test, tweak **frequency, margin, churn, and CAC**—these dominate the ratio.
"""
)

st.markdown("—")
st.caption("Tip: Screenshot the metric cards for your deck. Need XLSX export or sensitivity charts? Ask and we’ll add them.")
