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
    return f"{currency}{x:,.0f}"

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
st.title("📈 LTGP & CAC Calculator — B2B Scaling View")
st.caption("Estimate Lifetime Gross Profit (LTGP), Customer Acquisition Cost (CAC), and their ratio for scalable B2B models.")

with st.sidebar:
    st.header("⚙️ Settings")
    currency = st.selectbox("Currency", ["A$", "$", "€", "£"], index=0)
    ratio_target = st.number_input("Target LTGP/CAC ratio", min_value=1.0, value=10.0, step=0.5)
    st.markdown("---")

    input_mode = st.radio("Revenue Input Mode", ["Period totals (Revenue & COGS)", "Direct margin & AOV"], index=1)

    st.markdown("---")
    lifetime_mode = st.radio("Lifetime Mode", ["Use churn rate", "Enter lifetime (years)"], index=1)
    churn_period = st.radio("Churn period", ["Monthly", "Annual"], index=1)
    if lifetime_mode == "Use churn rate":
        churn_pct = st.number_input(f"{churn_period} churn rate (%)", min_value=0.0, value=5.0, step=0.1)
        lifetime_years = lifetime_from_churn(churn_pct, churn_period)
    else:
        lifetime_years = st.number_input("Customer lifetime (years)", min_value=0.0, value=8.0, step=0.5)

st.subheader("1) Inputs")

colA, colB, colC = st.columns([1.2, 1.2, 1])

with colA:
    st.markdown("**Revenue & Margin**")
    if input_mode == "Period totals (Revenue & COGS)":
        period_revenue = st.number_input("Revenue for period", min_value=0.0, value=2_000_000.0, step=100_000.0)
        period_cogs = st.number_input("COGS for period", min_value=0.0, value=1_200_000.0, step=50_000.0)
        gross_margin_pct = (safe_div((period_revenue - period_cogs), period_revenue) if period_revenue > 0 else float("nan"))
        aov = safe_div(period_revenue, 100)  # placeholder, can adjust
        purchase_freq_per_year = st.number_input("Purchase frequency (/yr)", min_value=0.0, value=4.0, step=0.1)
    else:
        gross_margin_pct = st.number_input("Gross Margin (%)", min_value=0.0, max_value=100.0, value=45.0, step=0.5) / 100.0
        aov = st.number_input("Average Order Value (AOV)", min_value=0.0, value=50_000.0, step=1_000.0)
        purchase_freq_per_year = st.number_input("Purchase frequency (/yr)", min_value=0.0, value=2.0, step=0.1)

    customers_in_period = st.number_input("Active customers", min_value=0.0, value=100.0, step=10.0)

with colB:
    st.markdown("**Customer Acquisition**")
    cac_mode = st.radio("CAC Input", ["Direct CAC per customer", "Derive from spend & acquisitions"], index=0)
    if cac_mode == "Direct CAC per customer":
        cac_per_customer = st.number_input("CAC per customer", min_value=0.0, value=20_000.0, step=500.0)
        paid_share_pct = st.number_input("Paid share of acquisitions (%)", min_value=0.0, max_value=100.0, value=70.0, step=1.0)
    else:
        marketing_spend = st.number_input("Marketing spend (period)", min_value=0.0, value=500_000.0, step=10_000.0)
        new_customers = st.number_input("New customers acquired", min_value=0.0, value=25.0, step=1.0)
        cac_per_customer = safe_div(marketing_spend, new_customers)
        paid_share_pct = st.number_input("Paid share of acquisitions (%)", min_value=0.0, max_value=100.0, value=70.0, step=1.0)

with colC:
    st.markdown("**Notes (optional)**")
    notes = st.text_area("Assumptions / Notes", height=130, placeholder="e.g. B2B clients with multi-year contracts, low churn, enterprise-level sales.")

# ---------- Calculations ----------
gm = gross_margin_pct
annual_gp_per_cust = aov * gm * purchase_freq_per_year
ltgp_per_customer = annual_gp_per_cust * lifetime_years
ltgp_cac_ratio = safe_div(ltgp_per_customer, cac_per_customer)
cac_ltgp_ratio = safe_div(cac_per_customer, ltgp_per_customer)
orders_to_payback = payback_orders(cac_per_customer, aov, gm)

# Scaling totals
total_ltgp = ltgp_per_customer * customers_in_period
total_cac = cac_per_customer * customers_in_period
total_profit_after_cac = total_ltgp - total_cac

# ---------- Metrics ----------
k1, k2, k3, k4 = st.columns([1,1,1,1])
indicator = traffic_light(ltgp_cac_ratio, low_bad=1.0, high_good=ratio_target)

with k1:
    st.metric("LTGP per Customer", fmt_money(ltgp_per_customer, currency))
with k2:
    st.metric("CAC per Customer", fmt_money(cac_per_customer, currency))
with k3:
    st.metric(f"LTGP/CAC {indicator}", fmt_num(ltgp_cac_ratio))
with k4:
    st.metric("Payback (orders)", fmt_num(orders_to_payback, 1))

st.markdown("---")
st.subheader("2) Scaling Totals")

colT1, colT2, colT3 = st.columns(3)
with colT1:
    st.metric("Total LTGP", fmt_money(total_ltgp, currency))
with colT2:
    st.metric("Total CAC", fmt_money(total_cac, currency))
with colT3:
    st.metric("Profit After CAC", fmt_money(total_profit_after_cac, currency))

st.caption("These totals scale with customer count — ideal for B2B models with long lifetime and high deal value.")

st.markdown("---")

st.markdown(f"**Target Ratio:** {ratio_target}:1 — aim for 🟢 above this threshold for sustainable scaling.")
st.markdown("Tip: Test CAC sensitivity to see how margins hold under growth pressure.")
