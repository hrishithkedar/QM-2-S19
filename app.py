import io
import hashlib

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st


st.set_page_config(page_title="Commerce Profitability Lab", page_icon="◈", layout="wide")

REQUIRED = {
    "Net_Sales_INR": "net sales",
    "Gross_Sales_INR": "gross sales",
    "Units": "units",
    "Unit_Cost_INR": "unit cost",
    "Delivery_Cost_INR": "delivery cost",
    "Return_Handling_Cost_INR": "return handling cost",
    "Returned": "return status",
}
SEGMENTS = ["Category", "Campaign", "City", "Product", "Sales_Channel"]
MONEY = ["Gross_Sales_INR", "Net_Sales_INR", "Unit_Cost_INR", "Delivery_Cost_INR", "Return_Handling_Cost_INR"]


def parse_orders(raw: pd.DataFrame) -> pd.DataFrame:
    missing = [f"{column} ({label})" for column, label in REQUIRED.items() if column not in raw.columns]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))
    df = raw.copy()
    for col in [*MONEY, "Units", "Customer_Rating", "Actual_Delivery_Hours", "Promised_Delivery_Hours"]:
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df["Returned"] = df["Returned"].astype("string").str.strip().str.casefold().map(
        {"yes": True, "true": True, "1": True, "no": False, "false": False, "0": False}
    )
    needed = list(REQUIRED)
    df = df.dropna(subset=needed)
    for col in ["Units", *MONEY]:
        df = df[df[col] >= 0]
    if df.empty:
        raise ValueError("No valid orders remain after removing rows with missing or invalid required values.")
    # Reconcile profit from its components. Returns retain net sales as recorded; their costs are explicitly included.
    df["Contribution"] = df["Net_Sales_INR"] - df["Unit_Cost_INR"] * df["Units"] - df["Delivery_Cost_INR"] - df["Return_Handling_Cost_INR"]
    df["Discount"] = (df["Gross_Sales_INR"] - df["Net_Sales_INR"]).clip(lower=0)
    df["Late"] = df["Actual_Delivery_Hours"] > df["Promised_Delivery_Hours"] if {"Actual_Delivery_Hours", "Promised_Delivery_Hours"}.issubset(df.columns) else False
    return df


def money(value):
    return f"₹{value:,.0f}"


def clear_analysis_state():
    for key in list(st.session_state.keys()):
        if key.startswith("filter_") or key in {
            "parsed_data", "upload_digest", "segment_dimension", "order_date_range",
            "discount_cut_pp", "return_cut_pp", "delivery_saving_pct", "goal_kind", "goal_target",
        }:
            st.session_state.pop(key, None)


def scenario(df, discount_cut_pp, return_reduction_pp, delivery_saving_pct):
    base = df["Contribution"].sum()
    discount_benefit = np.minimum(df["Gross_Sales_INR"] * discount_cut_pp / 100, df["Discount"]).sum()
    returned = df["Returned"]
    reduction = min(return_reduction_pp / 100, returned.mean() if len(df) else 0)
    handling_per_return = df.loc[returned, "Return_Handling_Cost_INR"].mean() if returned.any() else 0
    return_benefit = reduction * len(df) * handling_per_return
    delivery_benefit = df["Delivery_Cost_INR"].sum() * delivery_saving_pct / 100
    scenario_sales = df["Net_Sales_INR"].sum() + discount_benefit
    return base + discount_benefit + return_benefit + delivery_benefit, scenario_sales, {
        "Discount reduction": discount_benefit,
        "Fewer returns (estimated)": return_benefit,
        "Delivery cost reduction": delivery_benefit,
    }


st.markdown("<style>.block-container{max-width:1450px;padding-top:2rem}.hero{padding:1.6rem 2rem;border-radius:18px;background:linear-gradient(120deg,#101d35,#19445a);color:white;margin-bottom:1rem}.hero p{color:#c4d5e6;margin-bottom:0}.note{padding:12px 16px;background:#fff8e6;border-left:4px solid #e8a838;border-radius:8px}</style>", unsafe_allow_html=True)
st.markdown('<div class="hero"><h1>Commerce Profitability Lab</h1><p>Understand contribution economics. Test management levers. Make better-informed decisions.</p></div>', unsafe_allow_html=True)
st.markdown('<div class="note">Upload notice: this classroom application is not designed for confidential or personal data. Upload only data you are permitted to use.</div>', unsafe_allow_html=True)
uploaded = st.file_uploader("Upload a compatible order CSV", type=["csv"], help="Required financial fields: Net_Sales_INR, Gross_Sales_INR, Units, Unit_Cost_INR, Delivery_Cost_INR, Return_Handling_Cost_INR, Returned. Optional dimensions and satisfaction/delivery measures enrich analysis.")
if not uploaded:
    clear_analysis_state()
    st.info("Upload a CSV to begin. Data is processed in memory for this session and is not written to disk or sent to external services.")
    st.stop()

try:
    # Content held only in this session; do not cache or persist uploaded data.
    contents = uploaded.getvalue()
    digest = hashlib.sha256(contents).hexdigest()
    if st.session_state.get("upload_digest") != digest:
        clear_analysis_state()
        raw = pd.read_csv(io.BytesIO(contents))
        st.session_state["parsed_data"] = parse_orders(raw)
        st.session_state["upload_digest"] = digest
    data = st.session_state["parsed_data"].copy()
except (ValueError, pd.errors.ParserError, UnicodeDecodeError) as exc:
    st.session_state.pop("parsed_data", None)
    st.error(f"Could not analyse this file: {exc}")
    st.stop()

with st.sidebar:
    st.header("Explore the business")
    filtered = data.copy()
    for col in SEGMENTS:
        if col in data:
            choices = sorted(data[col].dropna().astype(str).unique())
            selected = st.multiselect(col.replace("_", " "), choices, default=choices, key=f"filter_{col}")
            filtered = filtered[filtered[col].astype(str).isin(selected)]
    if "Order_Date" in data:
        dates = pd.to_datetime(data["Order_Date"], errors="coerce")
        if dates.notna().any():
            lo, hi = dates.min().date(), dates.max().date()
            dr = st.date_input("Order date range", value=(lo, hi), key="order_date_range")
            if isinstance(dr, tuple) and len(dr) == 2:
                parsed = pd.to_datetime(filtered["Order_Date"], errors="coerce")
                filtered = filtered[(parsed.dt.date >= dr[0]) & (parsed.dt.date <= dr[1])]

if filtered.empty:
    st.warning("No orders match these filters. Adjust one or more selections.")
    st.stop()

sales = filtered["Net_Sales_INR"].sum()
profit = filtered["Contribution"].sum()
returns = filtered["Returned"].mean()
rating = filtered["Customer_Rating"].mean() if "Customer_Rating" in filtered else np.nan
late_rate = filtered["Late"].mean() if isinstance(filtered["Late"], pd.Series) else np.nan
st.caption(f"{len(filtered):,} valid orders in current view · Actual historical results · Source file: {uploaded.name}")
cards = st.columns(5)
for col, label, value in zip(cards, ["Net sales", "Contribution profit", "Contribution margin", "Return rate", "Avg. rating"], [money(sales), money(profit), f"{profit/sales:.1%}" if sales else "—", f"{returns:.1%}", f"{rating:.2f} / 5" if pd.notna(rating) else "Not provided"]):
    col.metric(label, value)
if pd.notna(late_rate):
    st.metric("Orders delivered late", f"{late_rate:.1%}")

st.caption("Definitions: Net sales and gross sales are taken from the supplied fields; discount = gross − net (floored at zero). Contribution profit = net sales − units × unit cost − delivery cost − return-handling cost. Margin denominator is net sales. No separate refund or payment costs are inferred. The supplied Contribution_Profit_INR is not used because component reconciliation is explicit; check it against this calculation in your source system.")

left, right = st.columns(2)
with left:
    st.subheader("Profitability by business segment")
    dims = [d for d in SEGMENTS if d in filtered]
    dim = st.selectbox("Compare by", dims, key="segment_dimension") if dims else None
    if dim:
        agg = filtered.groupby(dim, dropna=False).agg(Sales=("Net_Sales_INR", "sum"), Profit=("Contribution", "sum"), Orders=("Contribution", "size"), Returns=("Returned", "mean")).reset_index()
        st.plotly_chart(px.bar(agg, x=dim, y="Profit", color="Profit", color_continuous_scale="Teal", hover_data=["Sales", "Orders", "Returns"]), width="stretch")
with right:
    st.subheader("Where contribution goes")
    costs = pd.DataFrame({"Component": ["Net sales", "Product cost", "Delivery cost", "Return handling", "Contribution"], "Amount": [sales, -filtered["Unit_Cost_INR"].mul(filtered["Units"]).sum(), -filtered["Delivery_Cost_INR"].sum(), -filtered["Return_Handling_Cost_INR"].sum(), profit]})
    st.plotly_chart(px.bar(costs, x="Component", y="Amount", color="Amount", color_continuous_scale="RdYlGn"), width="stretch")

st.subheader("Management Insights")
if dim:
    agg = filtered.groupby(dim).agg(Profit=("Contribution", "sum"), Sales=("Net_Sales_INR", "sum"), Returns=("Returned", "mean")).reset_index()
    weakest = agg.sort_values("Profit").iloc[0]
    strongest = agg.sort_values("Profit").iloc[-1]
    st.write(f"**Segment spread:** {weakest[dim]} has the lowest total contribution ({money(weakest.Profit)}); {strongest[dim]} has the highest ({money(strongest.Profit)}). These are descriptive differences, not evidence that the segment label causes the result.")
st.write(f"**Returns:** {returns:.1%} of included orders are marked returned. Return handling expense totals {money(filtered['Return_Handling_Cost_INR'].sum())}; returned-order net sales remain as provided, so any refunds not represented in Net_Sales_INR are not inferred.")
if pd.notna(rating):
    st.write(f"**Customer experience:** Average available rating is {rating:.2f}/5. " + (f"Late delivery rate is {late_rate:.1%}." if pd.notna(late_rate) else "Delivery timing fields are unavailable."))
else:
    st.write("Customer rating is not available in this dataset.")

st.divider()
st.header("What-if decision studio")
st.write("Explore hypothetical levers against the selected historical baseline. Results are estimates, not guaranteed outcomes. Discount changes are capped at each record’s observed discount and assume volume/mix unchanged. Return-rate reduction estimates only avoided return-handling cost; refunds, recovered inventory value and changed customer demand are not modelled. Delivery savings apply to recorded delivery expense. These assumptions avoid counting the same expense twice, but real interventions may interact.")
control1, control2, control3 = st.columns(3)
with control1: discount_cut = st.slider("Discount reduction (percentage points)", 0.0, 20.0, 0.0, 0.5, key="discount_cut_pp")
with control2: return_cut = st.slider("Return-rate reduction (percentage points)", 0.0, float(max(0.5, returns * 100)), 0.0, 0.5, key="return_cut_pp")
with control3: delivery_cut = st.slider("Delivery cost reduction (%)", 0.0, 50.0, 0.0, 1.0, key="delivery_saving_pct")
scenario_profit, scenario_sales, benefits = scenario(filtered, discount_cut, return_cut, delivery_cut)
cols = st.columns(3)
cols[0].metric("Scenario contribution", money(scenario_profit), delta=money(scenario_profit-profit))
cols[1].metric("Scenario net sales", money(scenario_sales), delta=money(scenario_sales-sales))
cols[2].metric("Scenario margin", f"{scenario_profit/scenario_sales:.1%}" if scenario_sales else "—")
st.plotly_chart(px.bar(pd.DataFrame({"Lever": list(benefits), "Estimated contribution uplift": list(benefits.values())}), x="Lever", y="Estimated contribution uplift", color="Lever"), width="stretch")

st.subheader("Goal seeking")
goal_kind = st.radio("Set goal as", ["Contribution profit (₹)", "Contribution margin (%)"], horizontal=True, key="goal_kind")
target = st.number_input("Target", min_value=0.0, value=float(max(0, profit)) if goal_kind.startswith("Contribution profit") else (profit/sales*100 if sales else 0.0), step=100.0 if goal_kind.startswith("Contribution profit") else 1.0, key="goal_target")
if goal_kind.startswith("Contribution profit"):
    gap = target - profit
else:
    gap = target/100*scenario_sales-profit
max_lift = scenario(filtered, 100, returns*100, 100)[0] - profit
if gap <= 0:
    st.success("Current selected baseline already meets this target.")
elif gap <= max_lift and max_lift > 0:
    st.info(f"A target-sized change is within this model's combined intervention bounds. Estimated required realization: {gap/max_lift:.1%} of the maximum combined modelled uplift, assuming proportional scaling of all levers. This is a feasibility indication, not an optimized or causal plan.")
else:
    st.warning(f"This search did not find a solution within the chosen model bounds (maximum estimated uplift {money(max_lift)}). This is not proof that the target is unattainable; unmodelled actions, volume responses, and different assumptions may change feasibility.")

with st.expander("Data quality and reconciliation"):
    st.write(f"Rows received: {len(raw) if 'raw' in locals() else len(data):,}. Rows retained after required-field and nonnegative-cost/units checks: {len(data):,}.")
    st.write("Numeric fields are parsed coercively; invalid or missing required financial fields and return flags are excluded. Optional values remain available where present. Duplicate order IDs are not automatically dropped because the file may be at line-item grain; confirm the source grain before interpreting row count as unique orders.")
    if "Contribution_Profit_INR" in data:
        supplied = pd.to_numeric(data["Contribution_Profit_INR"], errors="coerce")
        diff = (supplied-data["Contribution"]).dropna()
        st.write(f"Provided contribution-profit field vs reconciled measure: mean absolute difference {money(diff.abs().mean())} across {len(diff):,} rows.")
