import math
import re
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt

st.set_page_config(page_title="LTGP & CAC Calculator — B2B", page_icon="📈", layout="wide")

# ---------- Helpers ----------
def safe_div(n, d):
    try:
        if d == 0:
            return float("nan")
        return n / d
    except Exception:
        return float("nan")

def lifetime_from_annual_churn(churn_pct: float) -> float:
    """
    Annual churn a% => lifetime (years) ≈ 1 / (a/100).
    If churn = 0, default to 1 year (not infinity).
    """
    if churn_pct <= 0:
        return 1.0
    return 1.0 / (churn_pct / 100.0)

def fmt_money(x, currency="A$"):
    if x is None or pd.isna(x) or math.isinf(x):
        return "—"
    return f"{currency}{x:,.0f}"

def fmt_num(x, d=2):
    if x is None or pd.isna(x) or math.isinf(x):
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

# ---------- Comma-friendly input wrappers ----------
def _parse_commas_to_float(s: str) -> float:
    """Parse '4,000,000' or 'A$ 4,000,000' to float."""
    if s is None:
        return 0.0
    s = s.strip()
    if s == "":
        return 0.0
    s = s.replace(",", "").replace(" ", "")
    s = re.sub(r"^[^\d\-\.]+", "", s)  # strip currency symbols
    try:
        return float(s)
    except ValueError:
        return float("nan")

def _format_commas(n: float, decimals: int = 0) -> str:
    if n is None or pd.isna(n) or math.isinf(n):
        return ""
    if decimals <= 0:
        return f"{n:,.0f}"
    else:
        return f"{n:,.{decimals}f}"

def number_input_commas(label: str, default: float, key: str, help: str = None, decimals: int = 0):
    """
    Renders a text_input showing numbers with commas; returns parsed float.
    """
    default_str = _format_commas(default, decimals=decimals)
    s = st.text_input(label, value=default_str, key=key, help=help)
    val = _parse_commas_to_float(s)
    if pd.isna(val):
        st.caption("⚠️ Please enter a valid number (you can include commas).")
        return 0.0
    return val

# ---------- UI ----------
st.title("📈 LTGP & CAC Calculator — B2B Scaling")
st.caption("Lifetime is derived from Annual Churn %. Toggle LTGP basis (derived or direct), see LTGP/CAC, totals, and sensitivities.")

with st.sidebar:
    st.header("⚙️ Settings")
    currency = st.selectbox("Currency", ["A$", "$", "€", "£"], index=0)

    # Default target ratio 7:1
    ratio_target = st.number_input(
        "Target LTGP/CAC ratio",
        min_value=1.0,
        value=7.0,
        step=0.5,
        format="%.1f"
    )

    st.markdown("---")
    st.write("**Churn → Lifetime**")
    annual_churn_pct = st.number_input(
        "Annual churn (%)",
        min_value=0.0,
        value=10.0,
        step=0.1,
        format="%.1f",
        help="Annual logo churn. Lifetime (yrs) = 1 / (churn%). If set to 0%, we default to 1 year."
    )
    lifetime_years = lifetime_from_annual_churn(annual_churn_pct)
    st.caption(f"Calculated Lifetime: **{fmt_num(lifetime_years, 2)} years**")

st.subheader("1) Inputs")

# Layout: LTGP Basis | Acquisition | Notes
colA, colB, colC = st.columns([1.2, 1.2, 1])

with colA:
    st.markdown("**LTGP Basis (Annual Gross Profit per Customer)**")
    ltgp_basis = st.radio(
        "How should we determine **Annual GP per Customer**?",
        ["Derive from 12-month Revenue − COGS ÷ customers (default)", "Enter Individual Annual Gross Profit (per customer)"],
        index=0
    )

    # Customers count is needed in both modes (for totals and derived GP)
    customers_active = number_input_commas(
        "Active customers (for totals)",
        default=8.0,
        key="customers_active",
        help="How many active B2B customers (e.g., 6–10).",
        decimals=0,
    )

    if ltgp_basis.startswith("Derive"):
        period_revenue = number_input_commas(
            "Total Revenue (last 12 months)",
            default=4_000_000.0,
            key="period_revenue",
            help="Company-wide revenue for the last 12 months.",
            decimals=0,
        )
        period_cogs = number_input_commas(
            "Total COGS (last 12 months)",
            default=2_200_000.0,
            key="period_cogs",
            help="Company-wide COGS for the last 12 months.",
            decimals=0,
        )
        if customers_active <= 0:
            st.warning("Active customers must be > 0 to derive Annual GP per Customer.")
            annual_gp_per_customer = 0.0
        else:
            annual_gp_per_customer = max(0.0, period_revenue - period_cogs) / customers_active
        ltgp_basis_used = "Derived (12-mo Rev−COGS ÷ customers)"
    else:
        annual_gp_per_customer = number_input_commas(
            "Individual Annual Gross Profit (per customer)",
            default=110_000.0,
            key="individual_gp",
            help="Enter the annual **gross profit** contributed by a typical customer.",
            decimals=0,
        )
        ltgp_basis_used = "Direct (per-customer annual GP)"

with colB:
    st.markdown("**Customer Acquisition**")
    cac_mode = st.radio("CAC Input", ["Direct CAC per customer", "Derive from spend & acquisitions"], index=0)

    if cac_mode == "Direct CAC per customer":
        cac_per_customer = number_input_commas(
            "CAC per customer",
            default=60_000.0,
            key="cac_per_customer",
            help="Average cost to acquire one B2B customer.",
            decimals=0,
        )
        paid_share_pct = st.number_input(
            "Paid share of acquisitions (%)",
            min_value=0.0, max_value=100.0,
            value=70.0,
            step=1.0,
            format="%.0f",
            help="What % of new customers come from paid channels vs organic/referrals."
        )
    else:
        marketing_spend = number_input_commas(
            "Marketing spend (period)",
            default=420_000.0,
            key="marketing_spend",
            help="Ad + SDR + channel costs in the period.",
            decimals=0,
        )
        new_customers = number_input_commas(
            "New customers acquired (period)",
            default=7.0,
            key="new_customers",
            help="How many new customers in the period.",
            decimals=0,
        )
        cac_per_customer = safe_div(marketing_spend, new_customers)
        paid_share_pct = st.number_input(
            "Paid share of acquisitions (%)",
            min_value=0.0, max_value=100.0,
            value=70.0,
            step=1.0,
            format="%.0f"
        )

with colC:
    st.markdown("**Notes (optional)**")
    notes = st.text_area(
        "Assumptions / Notes",
        height=130,
        placeholder="e.g., Multi-year B2B contracts, low churn; CAC includes SDR + paid media."
    )

# ---------- Calculations (Per Customer) ----------
ltgp_per_customer = annual_gp_per_customer * lifetime_years
ltgp_cac_ratio = safe_div(ltgp_per_customer, cac_per_customer)
cac_ltgp_ratio = safe_div(cac_per_customer, ltgp_per_customer)
# Payback years: CAC / annual GP (independent of churn)
payback_years = safe_div(cac_per_customer, annual_gp_per_customer)

# ---------- Totals (Scaling with Customers) ----------
total_ltgp = ltgp_per_customer * customers_active
total_cac = cac_per_customer * customers_active
total_profit_after_cac = total_ltgp - total_cac

# ---------- Metrics ----------
k1, k2, k3, k4 = st.columns([1,1,1,1])
indicator = traffic_light(ltgp_cac_ratio, low_bad=1.0, high_good=ratio_target)

with k1:
    st.metric("LTGP per Customer", fmt_money(ltgp_per_customer, currency), help=f"Lifetime Gross Profit from one customer. Basis: {ltgp_basis_used}.")
with k2:
    st.metric("CAC per Customer", fmt_money(cac_per_customer, currency), help="Average cost to acquire one B2B customer.")
with k3:
    st.metric(f"LTGP/CAC {indicator}", fmt_num(ltgp_cac_ratio), help=f"Target ≥ {ratio_target:.1f}.")
with k4:
    st.metric("Payback (years)", fmt_num(payback_years, 2), help="Years of gross profit to recover CAC.")

st.markdown("---")
st.subheader("2) Scaling Totals")

colT1, colT2, colT3 = st.columns(3)
with colT1:
    st.metric("Total LTGP", fmt_money(total_ltgp, currency))
with colT2:
    st.metric("Total CAC", fmt_money(total_cac, currency))
with colT3:
    st.metric("Profit After CAC", fmt_money(total_profit_after_cac, currency))

st.caption("Totals scale linearly with the number of active customers — useful for headcount and capital planning.")

st.markdown("---")

# ---------- Sensitivity & Charts ----------
st.subheader("3) Sensitivity")

sens_col1, _ = st.columns([1.2, 1])
with sens_col1:
    sens_var = st.selectbox(
        "Sweep which variable?",
        ["Customers", "CAC per Customer", "Annual GP per Customer", "Annual Churn (%)"],
        index=0
    )

    if sens_var == "Customers":
        min_customers = number_input_commas("Min customers", max(1.0, customers_active - 5), key="sens_min_cust", decimals=0)
        max_customers = number_input_commas("Max customers", max(customers_active + 10, min_customers + 1), key="sens_max_cust", decimals=0)
        min_v, max_v = int(min_customers), int(max_customers)
        sweep = np.arange(min_v, max_v + 1, 1)
    elif sens_var == "CAC per Customer":
        min_cac = number_input_commas("Min CAC", max(0.0, cac_per_customer * 0.5), key="sens_min_cac", decimals=0)
        max_cac = number_input_commas("Max CAC", max(cac_per_customer * 1.5, min_cac + 1_000.0), key="sens_max_cac", decimals=0)
        sweep = np.linspace(min_cac, max_cac, 25)
    elif sens_var == "Annual GP per Customer":
        min_gp = number_input_commas("Min Annual GP per Customer", max(0.0, annual_gp_per_customer * 0.5), key="sens_min_gp", decimals=0)
        max_gp = number_input_commas("Max Annual GP per Customer", max(annual_gp_per_customer * 1.5, min_gp + 10_000.0), key="sens_max_gp", decimals=0)
        sweep = np.linspace(min_gp, max_gp, 25)
    else:  # Annual Churn (%)
        churn_min = st.number_input("Min annual churn (%)", 0.0, value=max(0.0, annual_churn_pct * 0.5), step=0.1, format="%.1f")
        churn_max = st.number_input("Max annual churn (%)", churn_min, value=max(annual_churn_pct * 1.5, churn_min + 0.1), step=0.1, format="%.1f")
        sweep = np.linspace(churn_min, churn_max, 25)

# Compute sensitivity arrays
ratio_values = []
profit_values = []
x_values = []

for v in sweep:
    c = customers_active
    cac = cac_per_customer
    gp_annual = annual_gp_per_customer
    churn = annual_churn_pct

    if sens_var == "Customers":
        c = v
        life = lifetime_years
        x_label_val = v
    elif sens_var == "CAC per Customer":
        cac = v
        life = lifetime_years
        x_label_val = v
    elif sens_var == "Annual GP per Customer":
        gp_annual = v
        life = lifetime_years
        x_label_val = v
    else:  # Annual Churn (%)
        churn = v
        life = lifetime_from_annual_churn(churn)
        x_label_val = v

    ltgp_cust = gp_annual * life
    ratio = safe_div(ltgp_cust, cac)
    total_ltgp_sens = ltgp_cust * c
    total_cac_sens = cac * c
    profit = total_ltgp_sens - total_cac_sens

    ratio_values.append(ratio)
    profit_values.append(profit)
    x_values.append(x_label_val)

# Chart 1: LTGP/CAC vs swept variable
fig1, ax1 = plt.subplots()
ax1.plot(x_values, ratio_values)
ax1.axhline(ratio_target, linestyle="--")
ax1.set_xlabel(sens_var)
ax1.set_ylabel("LTGP/CAC")
ax1.set_title("LTGP/CAC vs " + sens_var)
st.pyplot(fig1)

# Chart 2: Profit After CAC vs Customers (scaling)
cust_min = max(1, int(customers_active) - 10)
cust_max = max(cust_min + 1, int(customers_active) + 40)
cust_range = np.arange(cust_min, cust_max + 1, 1)
profit_scale = []
for n in cust_range:
    profit_scale.append((annual_gp_per_customer * lifetime_years - cac_per_customer) * n)

fig2, ax2 = plt.subplots()
ax2.plot(cust_range, profit_scale)
ax2.set_xlabel("Customers")
ax2.set_ylabel("Profit After CAC")
ax2.set_title("Profit After CAC vs Customers")
st.pyplot(fig2)

# ---------- Detail Table ----------
st.markdown("---")
if ltgp_basis.startswith("Derive"):
    ltgp_basis_note = "Derived: (12-mo Revenue − 12-mo COGS) ÷ Active Customers"
else:
    ltgp_basis_note = "Direct: Individual Annual GP per Customer (entered)"

detail = pd.DataFrame(
    {
        "Metric": [
            "LTGP Basis",
            "Annual GP per Customer",
            "Annual Churn (%)",
            "Lifetime (years) from churn",
            "LTGP per Customer",
            "CAC per Customer",
            "LTGP / CAC",
            "CAC / LTGP",
            "Payback (years)",
            "Active Customers (Totals)",
            "Total LTGP",
            "Total CAC",
            "Profit After CAC",
            "Paid Share of Acquisitions (%)",
            "Total Revenue (12m)",
            "Total COGS (12m)",
        ],
        "Value": [
            ltgp_basis_note,
            fmt_money(annual_gp_per_customer, currency),
            fmt_num(annual_churn_pct, 1),
            fmt_num(lifetime_years, 2),
            fmt_money(ltgp_per_customer, currency),
            fmt_money(cac_per_customer, currency),
            fmt_num(ltgp_cac_ratio, 2),
            fmt_num(cac_ltgp_ratio, 2),
            fmt_num(payback_years, 2),
            fmt_num(customers_active, 0),
            fmt_money(total_ltgp, currency),
            fmt_money(total_cac, currency),
            fmt_money(total_profit_after_cac, currency),
            fmt_num(paid_share_pct, 0),
            fmt_money(period_revenue, currency) if 'period_revenue' in locals() else "—",
            fmt_money(period_cogs, currency) if 'period_cogs' in locals() else "—",
        ],
        "Notes": [
            "Method for calculating Annual GP per Customer",
            "Derived or Direct based on toggle",
            "Input",
            "Calculated as 1/(churn%) with 0% → 1 year",
            "Annual GP × Lifetime",
            "Direct or Spend ÷ New Customers",
            "Higher is better (target ≥ {:.1f})".format(ratio_target),
            "Inverse of LTGP/CAC",
            "CAC ÷ Annual GP",
            "Used only for totals",
            "Per-customer LTGP × customers",
            "Per-customer CAC × customers",
            "Total LTGP − Total CAC",
            "Context for blended vs paid CAC",
            "Shown in Derived mode",
            "Shown in Derived mode",
        ],
    }
)
st.dataframe(detail, use_container_width=True)

st.download_button(
    "Download metrics as CSV",
    data=detail.to_csv(index=False).encode("utf-8"),
    file_name="b2b_ltgp_cac_metrics.csv",
    mime="text/csv",
)

# ---------- Definitions ----------
st.markdown("---")
st.subheader("Definitions")
st.markdown(
    """
- **Annual GP per Customer:** Either (a) **Derived** as *(12-month Revenue − 12-month COGS) ÷ Active Customers*, or (b) **Direct** per-customer annual gross profit input.
- **Annual Churn (%):** Percentage of customers that churn each year; drives **Lifetime (years) = 1 / (churn %)**, with **0% → 1 year** by default.
- **LTGP (Lifetime Gross Profit):** Annual GP per customer × Lifetime (years from churn).
- **CAC (Customer Acquisition Cost):** Cost to acquire **one** customer. Either direct, or Marketing Spend ÷ New Customers.
- **LTGP/CAC:** Core unit-economics ratio. Default target **≥ 7:1**; higher is better.
- **Payback (years):** CAC ÷ Annual GP per customer. Time to recover CAC via gross profit.
- **Paid Share of Acquisitions (%):** Portion of new customers from paid channels (vs. organic/referrals).
- **Totals:** Per-customer values scaled by the count of **active customers**.
"""
)

st.caption("Sensitivity includes Customers, CAC, Annual GP per Customer, and Annual Churn %. Lifetime is always derived from churn (0% → 1 year).")
