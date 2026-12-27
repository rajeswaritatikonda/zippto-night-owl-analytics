from pathlib import Path
import json
import re
import gdown
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

BRIGHT_PALETTE = ["#00D9FF", "#FF4FA3", "#FFD166", "#7CFF6B", "#B69CFF", "#FF914D", "#35E0C1", "#FF6666"]
px.defaults.color_discrete_sequence = BRIGHT_PALETTE
px.defaults.template = "plotly_dark"

# ============================================================
# ZIPTTO | NIGHT OWL ANALYTICS
# Competition dashboard | Data source: supplied v1.1 files
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
LAUNCH_DATE = pd.Timestamp("2026-09-28", tz="Asia/Kolkata")
PAGE_NAMES = [
    "Executive Overview",
    "Day vs Night",
    "City Performance",
    "Delivery Performance",
    "Experiment & Actions",
    "Data Quality",
]

st.set_page_config(
    page_title="ZIPTTO | Night Owl Analytics",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ----------------------------- DESIGN -----------------------------
st.markdown(
    """
    <style>
    html, body, [class*="css"] { font-family: Arial, sans-serif; }
    .stApp { background: linear-gradient(135deg,#071426 0%,#10223b 55%,#142b46 100%); color: #ffffff; }
    [data-testid="stSidebar"] { background: #0d1b30; border-right: 2px solid #00d9ff; }
    [data-testid="stSidebar"] * { color: #ffffff !important; }
    h1, h2, h3 { font-family: Arial, sans-serif !important; letter-spacing: -0.4px; color:#ffffff !important; }
    p, label, span { color: #edf6ff; }
    [data-testid="stMetric"] { background: linear-gradient(135deg,#163657,#20496b); border: 1px solid #00d9ff; padding: 15px 17px; border-radius: 14px; }
    [data-testid="stMetricLabel"] { color: #bdefff !important; }
    [data-testid="stMetricValue"] { color: #ffffff !important; font-weight:800 !important; }
    div[data-testid="stPlotlyChart"] { background: #101f35; border: 1px solid #00d9ff; border-radius: 14px; padding: 8px; }
    div[data-testid="stDataFrame"] { border: 1px solid #00d9ff; border-radius: 12px; background:#13243b; }
    [data-testid="stDataFrame"] * { color:#ffffff !important; }
    [data-testid="stMultiSelect"] [data-baseweb="tag"] { background:#075d78 !important; color:#ffffff !important; }
    [data-testid="stSelectbox"] label, [data-testid="stMultiSelect"] label { color:#ffffff !important; font-weight:700; }
    .hero { padding: 24px 26px; border-radius: 18px; background: linear-gradient(115deg,#102943 0%,#123b4a 58%,#123344 100%); border: 1px solid #28536b; margin-bottom: 18px; }
    .eyebrow { color:#65e6d0; font-size:12px; font-weight:700; letter-spacing:2px; text-transform:uppercase; }
    .hero-title { font-family:Arial,sans-serif; color:#ffffff; font-size:31px; font-weight:700; margin:7px 0 5px; }
    .hero-sub { color:#bdd1e3; font-size:14px; }
    .kpi { background:#101f33; border:1px solid #203a56; border-radius:14px; padding:16px 17px; min-height:104px; }
    .kpi-label { color:#9fb2c9; font-size:12px; font-weight:600; letter-spacing:.5px; text-transform:uppercase; }
    .kpi-value { color:#f4f8ff; font-family:Arial,sans-serif; font-size:27px; font-weight:700; margin-top:7px; }
    .kpi-note { color:#7f9ab5; font-size:11px; margin-top:3px; }
    .insight { background:#10283a; border-left:4px solid #4ed9c5; padding:13px 16px; border-radius:8px; margin:8px 0 14px; color:#dceaf6; }
    .warning { background:#332719; border-left:4px solid #f4b75e; padding:13px 16px; border-radius:8px; margin:8px 0 14px; color:#f7e4c3; }
    .section-note { color:#91a8c0; font-size:12px; }
    .smallcaps { color:#64dfce; font-size:11px; font-weight:700; letter-spacing:1.5px; text-transform:uppercase; }
    hr { border-color:#20364d !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ----------------------------- DATA LOADING -----------------------------
REQUIRED_FILES = [
    "orders.csv", "customers.csv", "stores.csv", "riders.csv",
    "experiment_assignment.csv", "cost_rider_by_hour.csv", "cost_sheet.json"
]

def locate_file(filename: str) -> Path:
    direct = BASE_DIR / filename
    if direct.exists():
        return direct
    matches = list(BASE_DIR.rglob(filename))
    if matches:
        return matches[0]

    # The large orders.csv is hosted on Google Drive because GitHub's
    # browser uploader does not accept files above its size limit.
    if filename == "orders.csv":
        drive_file_id = "1tbCQ-xcIshD26jT8DJVzWlY6TPRv-IBD"
        st.info("Downloading the ZIPTTO orders dataset from Google Drive...")
        downloaded = gdown.download(
            id=drive_file_id,
            output=str(direct),
            quiet=False,
            fuzzy=True,
        )
        if downloaded and direct.exists() and direct.stat().st_size > 0:
            return direct
        raise FileNotFoundError(
            "Could not download orders.csv from Google Drive. "
            "Open the Drive file sharing settings and set General access to "
            "Anyone with the link (Viewer), then reload this app."
        )

    raise FileNotFoundError(
        f"Could not find {filename}. Keep all supplied ZIPTTO CSV/JSON files "
        f"in the same folder as app.py."
    )

@st.cache_data(show_spinner="Loading and validating ZIPTTO data...")
def load_and_prepare():
    orders_path = locate_file("orders.csv")
    customers_path = locate_file("customers.csv")
    stores_path = locate_file("stores.csv")
    riders_path = locate_file("riders.csv")
    experiment_path = locate_file("experiment_assignment.csv")
    rider_cost_path = locate_file("cost_rider_by_hour.csv")
    cost_sheet_path = locate_file("cost_sheet.json")

    raw = pd.read_csv(orders_path, low_memory=False)
    customers = pd.read_csv(customers_path)
    stores = pd.read_csv(stores_path)
    riders = pd.read_csv(riders_path)
    experiment = pd.read_csv(experiment_path)
    rider_cost = pd.read_csv(rider_cost_path)
    with open(cost_sheet_path, "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    required_order_cols = {
        "order_id", "customer_id", "store_id", "rider_id", "city",
        "created_at", "source_system", "status", "gmv", "discount",
        "delivery_fee", "promised_minutes", "delivered_minutes", "is_test"
    }
    missing = required_order_cols - set(raw.columns)
    if missing:
        raise ValueError(f"orders.csv is missing required columns: {sorted(missing)}")

    raw["created_at_raw"] = raw["created_at"].astype(str).str.strip()
    raw["timestamp_is_utc"] = raw["created_at_raw"].str.endswith("Z", na=False)

    # UTC-stamped records are converted to IST. Naive timestamps are already IST.
    raw["created_at_ist"] = pd.Series(pd.NaT, index=raw.index, dtype="datetime64[ns, Asia/Kolkata]")
    utc_mask = raw["timestamp_is_utc"]
    if utc_mask.any():
        raw.loc[utc_mask, "created_at_ist"] = (
            pd.to_datetime(raw.loc[utc_mask, "created_at_raw"], utc=True, errors="coerce")
              .dt.tz_convert("Asia/Kolkata")
        )
    local_mask = ~utc_mask
    if local_mask.any():
        local_dt = pd.to_datetime(
            raw.loc[local_mask, "created_at_raw"], format="mixed", errors="coerce"
        )
        raw.loc[local_mask, "created_at_ist"] = local_dt.dt.tz_localize(
            "Asia/Kolkata", ambiguous="NaT", nonexistent="shift_forward"
        )

    def as_bool(series):
        return series.astype(str).str.strip().str.lower().isin(["true", "1", "yes", "y"])

    raw["is_test_clean"] = as_bool(raw["is_test"])
    raw["city_clean"] = raw["city"].astype(str).str.strip().str.lower()
    city_map = {
        "bombay": "Mumbai", "mumbai": "Mumbai",
        "bangalore": "Bengaluru", "blr": "Bengaluru", "bengaluru": "Bengaluru",
        "gurgaon": "Gurugram", "gurugram": "Gurugram",
        "hyd": "Hyderabad", "hyderabad": "Hyderabad",
    }
    raw["city_clean"] = raw["city_clean"].map(
        lambda x: city_map.get(x, x.title() if x and x != "nan" else "Unknown")
    )

    # Remove test rows first. Duplicate order IDs represent repeated source-system
    # records; refund rows have their own "-R" IDs and must remain separate.
    non_test = raw.loc[~raw["is_test_clean"]].copy()
    duplicate_rows_removed = int(non_test["order_id"].duplicated(keep="first").sum())
    non_test = non_test.sort_values(
        ["order_id", "source_system"], kind="stable"
    ).drop_duplicates(subset=["order_id"], keep="first").copy()

    non_test = non_test.loc[non_test["created_at_ist"].notna()].copy()
    non_test["hour"] = non_test["created_at_ist"].dt.hour
    non_test["local_date"] = non_test["created_at_ist"].dt.date
    non_test["period"] = non_test["hour"].between(0, 3).map(
        {True: "Night", False: "Day"}
    )
    non_test["gmv"] = pd.to_numeric(non_test["gmv"], errors="coerce").fillna(0)
    non_test["discount"] = pd.to_numeric(non_test["discount"], errors="coerce").fillna(0)
    non_test["delivery_fee"] = pd.to_numeric(non_test["delivery_fee"], errors="coerce").fillna(0)
    non_test["promised_minutes"] = pd.to_numeric(non_test["promised_minutes"], errors="coerce")
    non_test["delivered_minutes"] = pd.to_numeric(non_test["delivered_minutes"], errors="coerce")

    # Refund rows are negative transactions with a separate ID ending in "-R".
    refund_rows = non_test.loc[non_test["status"].eq("REFUNDED")].copy()
    refund_rows["original_order_id"] = refund_rows["order_id"].astype(str).str.replace(
        r"-R$", "", regex=True
    )
    refund_by_order = refund_rows.groupby("original_order_id")["gmv"].sum().abs()

    delivered = non_test.loc[non_test["status"].eq("DELIVERED")].copy()
    delivered["refund_gmv"] = delivered["order_id"].map(refund_by_order).fillna(0.0)
    delivered["net_gmv"] = delivered["gmv"] - delivered["refund_gmv"]

    stores["night_enabled_clean"] = as_bool(stores["night_enabled"])
    stores["city_clean"] = stores["city"].astype(str).str.strip().str.lower().map(
        lambda x: city_map.get(x, x.title())
    )
    delivered = delivered.merge(
        stores[["store_id", "night_enabled_clean", "city_clean"]].rename(
            columns={"city_clean": "store_city"}
        ),
        on="store_id", how="left"
    )
    delivered["city_clean"] = delivered["store_city"].fillna(delivered["city_clean"])

    rider_cost["hour"] = pd.to_numeric(rider_cost["hour"], errors="coerce")
    rider_cost["rider_cost_per_order"] = pd.to_numeric(
        rider_cost["rider_cost_per_order"], errors="coerce"
    )
    rider_cost_map = rider_cost.set_index("hour")["rider_cost_per_order"].to_dict()
    delivered["rider_cost"] = delivered["hour"].map(rider_cost_map)
    if delivered["rider_cost"].isna().any():
        raise ValueError("Some delivered-order hours do not have a rider cost in cost_rider_by_hour.csv.")

    gross_margin = float(cost_sheet["gross_margin_on_goods"])
    packaging_cost = float(cost_sheet["packaging_cost_per_order"])
    night_store_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    delivered["net_revenue"] = (
        gross_margin * (delivered["gmv"] - delivered["discount"])
        + delivered["delivery_fee"]
    )
    delivered["cm_before_night_store"] = (
        delivered["net_revenue"] - delivered["rider_cost"] - packaging_cost
    )

    since_launch_all = non_test.loc[non_test["created_at_ist"] >= LAUNCH_DATE].copy()
    since_launch_delivered = delivered.loc[
        delivered["created_at_ist"] >= LAUNCH_DATE
    ].copy()

    experiment["experiment_group"] = experiment["experiment_group"].astype(str).str.strip().str.lower()
    if experiment["customer_id"].duplicated().any():
        raise ValueError("experiment_assignment.csv contains more than one assignment for a customer_id.")
    experiment_map = experiment.set_index("customer_id")["experiment_group"]
    delivered["experiment_group"] = delivered["customer_id"].map(experiment_map).fillna("unassigned")
    since_launch_delivered = delivered.loc[
        delivered["created_at_ist"] >= LAUNCH_DATE
    ].copy()
    return {
        "raw": raw,
        "clean": non_test,
        "delivered": delivered,
        "since_all": since_launch_all,
        "since_delivered": since_launch_delivered,
        "customers": customers,
        "stores": stores,
        "riders": riders,
        "experiment": experiment,
        "rider_cost": rider_cost,
        "cost_sheet": cost_sheet,
        "duplicate_rows_removed": duplicate_rows_removed,
        "utc_raw_rows": int(raw["timestamp_is_utc"].sum()),
        "test_rows_removed": int(raw["is_test_clean"].sum()),
        "refund_rows": refund_rows,
        "launch_max_date": since_launch_all["created_at_ist"].max().date(),
    }

try:
    DATA = load_and_prepare()
except Exception as exc:
    st.error(f"Data loading stopped: {exc}")
    st.info(
        "Place these files beside app.py: orders.csv, customers.csv, stores.csv, "
        "riders.csv, experiment_assignment.csv, cost_rider_by_hour.csv and cost_sheet.json."
    )
    st.stop()

# ----------------------------- HELPERS -----------------------------
def inr(value, decimals=0):
    if pd.isna(value):
        return "—"
    return f"₹{value:,.{decimals}f}"

def pct(value, decimals=1):
    if pd.isna(value):
        return "—"
    return f"{value:.{decimals}f}%"

def kpi_card(label, value, note=""):
    st.markdown(
        f'<div class="kpi"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div><div class="kpi-note">{note}</div></div>',
        unsafe_allow_html=True,
    )

def insight(message, warning=False):
    css = "warning" if warning else "insight"
    st.markdown(f'<div class="{css}">{message}</div>', unsafe_allow_html=True)

def style_fig(fig, height=360):
    """Apply a consistent high-contrast theme and vivid colours to every chart."""
    bright = ["#00D9FF", "#FF4FA3", "#FFD166", "#7CFF6B", "#B69CFF", "#FF914D", "#35E0C1", "#FF6666"]
    fig.update_layout(
        height=height,
        paper_bgcolor="#0B1728",
        plot_bgcolor="#101F35",
        font=dict(color="#F4F8FF", family="Arial", size=13),
        margin=dict(l=48, r=28, t=68, b=55),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
                    font=dict(color="#FFFFFF", size=12), bgcolor="rgba(0,0,0,0)"),
        title_font=dict(size=19, color="#FFFFFF"),
        xaxis=dict(gridcolor="#29435F", zerolinecolor="#49627D",
                   tickfont=dict(color="#F4F8FF", size=12), title_font=dict(color="#FFFFFF")),
        yaxis=dict(gridcolor="#29435F", zerolinecolor="#49627D",
                   tickfont=dict(color="#F4F8FF", size=12), title_font=dict(color="#FFFFFF")),
        hoverlabel=dict(bgcolor="#FFFFFF", font_color="#101828", font_size=13),
    )
    for i, trace in enumerate(fig.data):
        vivid = bright[i % len(bright)]
        if getattr(trace, "type", "") in ("bar", "histogram", "box", "violin", "scatter", "funnel"):
            if getattr(trace, "marker", None) is not None:
                trace.marker.line = dict(color="#FFFFFF", width=0.7)
                # Each plotted series receives a vivid, high-contrast colour.
                trace.marker.color = vivid
            if getattr(trace, "mode", None) and "lines" in trace.mode:
                trace.line.color = vivid
        if getattr(trace, "type", "") == "pie":
            trace.marker.line = dict(color="#0B1728", width=2)
        if getattr(trace, "text", None) is not None:
            trace.textfont = dict(color="#FFFFFF", size=12)
    return fig

def filtered_delivered(start_date, end_date, selected_cities,
                       selected_weeks=None, selected_hours=None, selected_groups=None):
    df = DATA["since_delivered"].copy()
    df = df.loc[
        (df["created_at_ist"].dt.date >= start_date)
        & (df["created_at_ist"].dt.date <= end_date)
    ].copy()
    if selected_cities is not None:
        df = df.loc[df["city_clean"].isin(selected_cities)]
    if selected_weeks is not None:
        week_values = df["created_at_ist"].dt.strftime("%G-W%V")
        df = df.loc[week_values.isin(selected_weeks)]
    if selected_hours is not None:
        hour_values = df["hour"].map(lambda h: f"{int(h):02d}:00–{int(h):02d}:59")
        df = df.loc[hour_values.isin(selected_hours)]
    if selected_groups is not None:
        df = df.loc[df["experiment_group"].isin(selected_groups)]
    return df.copy()

def store_night_costs(start_date, end_date, selected_cities, selected_weeks=None):
    stores = DATA["stores"].copy()
    stores = stores.loc[stores["night_enabled_clean"]]
    if selected_cities is not None:
        stores = stores.loc[stores["city_clean"].isin(selected_cities)]
    nights = pd.date_range(
        pd.Timestamp(start_date), pd.Timestamp(end_date), freq="D"
    )
    if selected_weeks is not None:
        nights = nights[nights.strftime("%G-W%V").isin(selected_weeks)]
    if len(stores) == 0 or len(nights) == 0:
        return pd.DataFrame(columns=["city_clean", "store_id", "store_cost"])
    grid = pd.MultiIndex.from_product(
        [stores["store_id"].tolist(), nights.date],
        names=["store_id", "local_date"],
    ).to_frame(index=False)
    grid = grid.merge(
        stores[["store_id", "city_clean"]], on="store_id", how="left"
    )
    grid["store_cost"] = float(DATA["cost_sheet"]["night_store_cost_per_store_per_night_inr"])
    return grid

def contribution_summary(df, start_date, end_date, selected_cities, selected_weeks=None):
    fixed_grid = store_night_costs(start_date, end_date, selected_cities, selected_weeks)
    total_fixed = float(fixed_grid["store_cost"].sum()) if not fixed_grid.empty else 0.0

    day = df.loc[df["period"].eq("Day")].copy() if not df.empty else df.copy()
    night = df.loc[df["period"].eq("Night")].copy() if not df.empty else df.copy()
    day_cm = day["cm_before_night_store"].mean() if len(day) else float("nan")
    night_cm = (
        (night["cm_before_night_store"].sum() - total_fixed) / len(night)
        if len(night) else float("nan")
    )
    summary = pd.DataFrame({
        "Period": ["Day", "Night"],
        "Contribution margin / order (₹)": [day_cm, night_cm],
        "Delivered orders": [len(day), len(night)],
    })

    city_orders = (
        night.groupby("city_clean")["cm_before_night_store"].agg(["sum", "count"])
        if len(night) else pd.DataFrame(columns=["sum", "count"])
    )
    city_cost = (
        fixed_grid.groupby("city_clean")["store_cost"].sum()
        if not fixed_grid.empty else pd.Series(dtype=float)
    )
    all_cities = sorted(set(city_orders.index.tolist()) | set(city_cost.index.tolist()))
    city_rows = []
    for city in all_cities:
        order_count = int(city_orders.loc[city, "count"]) if city in city_orders.index else 0
        contribution_sum = float(city_orders.loc[city, "sum"]) if city in city_orders.index else 0.0
        cost = float(city_cost.get(city, 0.0))
        city_rows.append({
            "City": city,
            "Night orders": order_count,
            "Night store cost (₹)": cost,
            "Contribution margin / night order (₹)": (
                (contribution_sum - cost) / order_count if order_count else float("nan")
            ),
            "Unabsorbed night store cost (₹)": cost if order_count == 0 else 0.0,
        })
    city_summary = pd.DataFrame(city_rows, columns=[
        "City", "Night orders", "Night store cost (₹)",
        "Contribution margin / night order (₹)", "Unabsorbed night store cost (₹)"
    ])
    if not city_summary.empty:
        city_summary = city_summary.sort_values(
            "Contribution margin / night order (₹)", ascending=True, na_position="last"
        )
    return summary, city_summary, total_fixed

def refund_summary(df):
    if df.empty:
        return pd.DataFrame(columns=["Period", "Refund rate (%)"])
    out = df.groupby("period").agg(
        refunded_gmv=("refund_gmv", "sum"),
        gross_gmv=("gmv", "sum"),
    ).reset_index()
    out["Refund rate (%)"] = out["refunded_gmv"] / out["gross_gmv"] * 100
    return out.rename(columns={"period": "Period"})[["Period", "Refund rate (%)"]]

def on_time_summary(df):
    if df.empty:
        return pd.DataFrame(columns=["Period", "On-time delivery (%)"])
    valid = df.dropna(subset=["promised_minutes", "delivered_minutes"]).copy()
    valid["on_time"] = valid["delivered_minutes"] <= valid["promised_minutes"]
    return (
        valid.groupby("period")["on_time"].mean().mul(100)
        .rename("On-time delivery (%)").rename_axis("Period").reset_index()
    )

# ----------------------------- SIDEBAR -----------------------------
st.sidebar.markdown(
    '<div class="smallcaps">India AI Open Challenge · Round 2</div>'
    '<h2 style="margin:4px 0 0;color:#fff">🌙 ZIPTTO</h2>'
    '<div style="color:#8fa9c2;font-size:12px;margin-bottom:18px">NIGHT OWL ANALYTICS</div>',
    unsafe_allow_html=True,
)
page = st.sidebar.radio("DASHBOARD", PAGE_NAMES, index=0, key="main_navigation")
st.sidebar.markdown("---")
st.sidebar.markdown("**Analysis filters**")
if st.sidebar.button("↺ Reset all filters", use_container_width=True):
    for filter_key in ["filter_week", "filter_cities", "filter_hours", "filter_groups"]:
        st.session_state.pop(filter_key, None)
    st.rerun()
min_date = DATA["since_all"]["created_at_ist"].dt.date.min()
max_date = DATA["since_all"]["created_at_ist"].dt.date.max()
date_range = st.sidebar.date_input(
    "Date range (IST)",
    value=(max(LAUNCH_DATE.date(), min_date), max_date),
    min_value=min_date,
    max_value=max_date,
)
if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date = end_date = date_range
if start_date > end_date:
    start_date, end_date = end_date, start_date

week_source = DATA["since_delivered"].copy()
week_source["week_key"] = week_source["created_at_ist"].dt.strftime("%G-W%V")
week_options = sorted(week_source["week_key"].dropna().unique().tolist())
selected_weeks = st.sidebar.multiselect("Week (ISO)", week_options, default=week_options, key="filter_week")

available_cities = sorted(DATA["since_delivered"]["city_clean"].dropna().unique().tolist())
selected_cities = st.sidebar.multiselect(
    "Cities", options=available_cities, default=available_cities, key="filter_cities"
)

hour_options = [f"{h:02d}:00–{h:02d}:59" for h in range(24)]
selected_hours = st.sidebar.multiselect("Hour band (IST)", hour_options, default=hour_options, key="filter_hours")

group_options = sorted(DATA["since_delivered"]["experiment_group"].dropna().unique().tolist())
selected_groups = st.sidebar.multiselect("Experiment group", group_options, default=group_options, key="filter_groups")

st.sidebar.markdown("---")
st.sidebar.caption("Night = 00:00 inclusive to 04:00 exclusive IST · Launch = 28 Sep 2026")
st.sidebar.caption("Source: supplied ZIPTTO v1.1 challenge dataset")

analysis_df = filtered_delivered(
    start_date, end_date, selected_cities, selected_weeks, selected_hours, selected_groups
)
# Fixed night-store costs are allocated across ALL night orders in the selected
# date/week/city window, not just a selected hour or experiment subgroup.
cm_base_df = filtered_delivered(
    start_date, end_date, selected_cities, selected_weeks,
    hour_options, group_options
)
cm_period, cm_city, fixed_cost_total = contribution_summary(
    cm_base_df, start_date, end_date, selected_cities, selected_weeks
)
refund_df = refund_summary(analysis_df)
ontime_df = on_time_summary(analysis_df)
night_df = analysis_df.loc[analysis_df["period"].eq("Night")].copy()
day_df = analysis_df.loc[analysis_df["period"].eq("Day")].copy()

# ----------------------------- HEADER -----------------------------
st.markdown(
    """
    <div class="hero">
      <div class="eyebrow">India AI Open Challenge · Round 2 · Data Analyst Build</div>
      <div class="hero-title">ZIPTTO | NIGHT OWL ANALYTICS</div>
      <div class="hero-sub">A decision dashboard for profitable late-night delivery growth — demand, service quality, city economics and experiment impact.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ----------------------------- PAGE 1 -----------------------------
if page == "Executive Overview":
    st.subheader("Business Performance at a Glance")
    st.caption("Verified challenge-wide dataset checks. These headline values remain fixed when analysis filters change.")
    c = st.columns(4)
    headline = [
        ("Raw order rows", f'{len(DATA["raw"]):,}', "Original source records"),
        ("Customers", f'{DATA["customers"]["customer_id"].nunique():,}', "Customer dimension"),
        ("Stores", f'{DATA["stores"]["store_id"].nunique():,}', "Store dimension"),
        ("Riders", f'{DATA["riders"]["rider_id"].nunique():,}', "Rider dimension"),
    ]
    for col, (label, value, note) in zip(c, headline):
        with col:
            kpi_card(label, value, note)

    st.markdown("### Cleaned Order Overview")
    c = st.columns(3)
    overview = [
        ("Unique orders", f'{DATA["clean"]["order_id"].nunique():,}', "After test removal and order-ID deduplication"),
        ("Since launch", f'{len(DATA["since_all"]):,}', "From 28 Sep 2026 · all statuses"),
        ("Delivered since launch", f'{len(DATA["since_delivered"]):,}', "Delivered orders only"),
    ]
    for col, (label, value, note) in zip(c, overview):
        with col:
            kpi_card(label, value, note)

    st.markdown("### What the business data says")
    all_launch = DATA["since_delivered"]
    n_orders = len(all_launch)
    n_night = int(all_launch["period"].eq("Night").sum())
    night_share = n_night / n_orders * 100 if n_orders else 0
    aov_night = all_launch.loc[all_launch.period.eq("Night"), "gmv"].mean()
    aov_day = all_launch.loc[all_launch.period.eq("Day"), "gmv"].mean()
    ontime_all = on_time_summary(all_launch).set_index("Period")["On-time delivery (%)"].to_dict()
    ref_all = refund_summary(all_launch).set_index("Period")["Refund rate (%)"].to_dict()
    cm_all, city_cm_all, fixed_all = contribution_summary(
        all_launch,
        LAUNCH_DATE.date(),
        DATA["launch_max_date"],
        available_cities,
    )
    cm_vals = cm_all.set_index("Period")["Contribution margin / order (₹)"].to_dict()
    c = st.columns(4)
    summary_cards = [
        ("Night order share", pct(night_share), "Share of delivered orders since launch"),
        ("Night AOV", inr(aov_night), f"Day AOV: {inr(aov_day)}"),
        ("Night on-time", pct(ontime_all.get("Night")), f"Day on-time: {pct(ontime_all.get('Day'))}"),
        ("Night contribution / order", inr(cm_vals.get("Night"), 2), f"Day: {inr(cm_vals.get('Day'), 2)}"),
    ]
    for col, (label, value, note) in zip(c, summary_cards):
        with col:
            kpi_card(label, value, note)

    if n_orders:
        insight(
            f"<b>Executive readout:</b> Night operations contribute <b>{night_share:.1f}%</b> "
            f"of delivered orders. Night AOV is {inr(aov_night)}, versus {inr(aov_day)} during "
            f"the day. The key decision is not demand alone: compare night service quality "
            f"with its fully loaded contribution margin before expanding capacity."
        )

    st.markdown("### Demand trend")
    weekly = all_launch.copy()
    weekly["week"] = weekly["created_at_ist"].dt.to_period("W").astype(str)
    weekly_chart = weekly.groupby(["week", "period"]).size().reset_index(name="Delivered orders")
    if not weekly_chart.empty:
        fig = px.line(
            weekly_chart, x="week", y="Delivered orders", color="period",
            markers=True, color_discrete_map={"Day": "#4f9de8", "Night": "#4ed9c5"},
            title="Weekly delivered orders · day vs night",
        )
        st.plotly_chart(style_fig(fig, 390), use_container_width=True)
    st.markdown("### Filtered analysis snapshot")
    st.caption(f"Current filters: {start_date} to {end_date} · {len(selected_weeks)} weeks · {len(selected_cities)} cities · {len(selected_hours)} hour bands · {len(selected_groups)} experiment groups")
    if analysis_df.empty:
        st.warning("No delivered orders match the selected filters.")
    else:
        f1, f2, f3, f4 = st.columns(4)
        for col, (label, value, note) in zip([f1, f2, f3, f4], [
            ("Filtered delivered orders", f"{len(analysis_df):,}", "Current filters"),
            ("Night orders", f"{len(night_df):,}", "Current filters"),
            ("Night share", pct(len(night_df) / len(analysis_df) * 100), "Current filters"),
            ("Cities in view", f"{analysis_df['city_clean'].nunique():,}", "Current filters"),
        ]):
            with col:
                kpi_card(label, value, note)

# ----------------------------- PAGE 2 -----------------------------
elif page == "Day vs Night":
    st.subheader("Day vs Night: demand, revenue and unit economics")
    st.caption("Demand and service metrics use all sidebar filters. Fully loaded contribution margin uses all hours and experiment groups in the selected date, week and city window so fixed night-store costs are not misallocated.")
    if analysis_df.empty:
        st.warning("No delivered orders match the selected filters.")
    else:
        day_night = analysis_df.groupby("period").agg(
            orders=("order_id", "nunique"),
            avg_order_value=("gmv", "mean"),
            gross_gmv=("gmv", "sum"),
        ).reindex(["Day", "Night"]).reset_index()
        c = st.columns(3)
        for col, row in zip(c, day_night.to_dict("records")):
            with col:
                kpi_card(
                    f'{row["period"]} delivered orders',
                    f'{int(row["orders"]):,}',
                    f'AOV {inr(row["avg_order_value"])}',
                )
        left, right = st.columns(2)
        with left:
            fig = px.pie(
                day_night, names="period", values="orders", hole=.62,
                color="period", color_discrete_map={"Day": "#4f9de8", "Night": "#4ed9c5"},
                title="Delivered order mix",
            )
            fig.update_traces(textposition="inside", textinfo="percent+label")
            st.plotly_chart(style_fig(fig, 340), use_container_width=True)
        with right:
            fig = px.bar(
                day_night, x="period", y="avg_order_value", text_auto=".0f",
                color="period", color_discrete_map={"Day": "#4f9de8", "Night": "#4ed9c5"},
                title="Average order value (₹)",
            )
            st.plotly_chart(style_fig(fig, 340), use_container_width=True)

        st.markdown("### Unit economics")
        left, right = st.columns(2)
        with left:
            if not cm_period.empty:
                fig = px.bar(
                    cm_period, x="Period", y="Contribution margin / order (₹)",
                    text_auto=".2f", color="Period",
                    color_discrete_map={"Day": "#4f9de8", "Night": "#4ed9c5"},
                    title="Contribution margin per delivered order (₹)",
                )
                fig.add_hline(y=0, line_dash="dash", line_color="#f4b75e")
                st.plotly_chart(style_fig(fig, 350), use_container_width=True)
        with right:
            if not refund_df.empty:
                fig = px.bar(
                    refund_df, x="Period", y="Refund rate (%)", text_auto=".2f",
                    color="Period",
                    color_discrete_map={"Day": "#4f9de8", "Night": "#4ed9c5"},
                    title="Refunded GMV as % of GMV",
                )
                st.plotly_chart(style_fig(fig, 350), use_container_width=True)
        st.markdown("### Metric detail")
        detail = day_night.merge(cm_period, left_on="period", right_on="Period", how="left")
        detail = detail.merge(refund_df, left_on="period", right_on="Period", how="left")
        detail = detail.merge(ontime_df, left_on="period", right_on="Period", how="left")
        display_cols = [
            "period", "orders", "avg_order_value",
            "Contribution margin / order (₹)", "Refund rate (%)", "On-time delivery (%)"
        ]
        detail = detail[[c for c in display_cols if c in detail.columns]].rename(
            columns={"period": "Period", "orders": "Delivered orders", "avg_order_value": "AOV (₹)"}
        )
        st.dataframe(detail, use_container_width=True, hide_index=True)
        st.caption(
            f"Night store fixed costs included: {inr(fixed_cost_total)} for the selected "
            f"date range and selected cities, including enabled store-nights with zero orders."
        )
        if len(night_df) and len(day_df):
            night_refund = float(refund_df.loc[refund_df.Period.eq("Night"), "Refund rate (%)"].iloc[0]) if (refund_df.Period == "Night").any() else 0
            day_refund = float(refund_df.loc[refund_df.Period.eq("Day"), "Refund rate (%)"].iloc[0]) if (refund_df.Period == "Day").any() else 0
            insight(
                f"Night refund rate is {night_refund:.2f}% versus {day_refund:.2f}% by day. "
                "Monitor refund reasons alongside AOV and contribution margin; higher night demand "
                "does not automatically mean healthier economics.",
                warning=night_refund > day_refund,
            )

# ----------------------------- PAGE 3 -----------------------------
elif page == "City Performance":
    st.subheader("City Performance: where night growth is strongest")
    st.caption("City names are standardized across source spellings before aggregation.")
    if analysis_df.empty:
        st.warning("No delivered orders match the selected filters.")
    else:
        city = analysis_df.groupby("city_clean").agg(
            delivered_orders=("order_id", "nunique"),
            gross_gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            night_orders=("period", lambda s: int((s == "Night").sum())),
        ).reset_index()
        city["net_gmv"] = city["gross_gmv"] - city["refund_gmv"]
        city["night_share_pct"] = city["night_orders"] / city["delivered_orders"] * 100
        city = city.sort_values("net_gmv", ascending=False)
        left, right = st.columns(2)
        with left:
            fig = px.bar(
                city.sort_values("net_gmv"), x="net_gmv", y="city_clean",
                orientation="h", text_auto=",.0f",
                color="net_gmv", color_continuous_scale=["#244b68", "#4ed9c5"],
                title="Net GMV by city (₹)",
            )
            fig.update_layout(coloraxis_showscale=False)
            st.plotly_chart(style_fig(fig, 360), use_container_width=True)
        with right:
            fig = px.bar(
                city, x="city_clean", y="night_share_pct", text_auto=".1f",
                color="night_share_pct", color_continuous_scale=["#244b68", "#4ed9c5"],
                title="Night share of delivered orders (%)",
            )
            fig.update_layout(coloraxis_showscale=False)
            st.plotly_chart(style_fig(fig, 360), use_container_width=True)

        valid_city_cm = cm_city.dropna(subset=["Contribution margin / night order (₹)"]) if not cm_city.empty else cm_city
        if not valid_city_cm.empty:
            st.markdown("### Night contribution margin by city")
            st.caption("Cost allocation uses every night order in the selected date/week/city window, independent of hour-band and experiment-group filters.")
            fig = px.bar(
                valid_city_cm.sort_values("Contribution margin / night order (₹)"),
                x="Contribution margin / night order (₹)", y="City",
                orientation="h", text_auto=".2f",
                color="Contribution margin / night order (₹)",
                color_continuous_scale=["#e08b66", "#244b68", "#4ed9c5"],
                title="Fully loaded night contribution margin per order (₹)",
            )
            fig.add_vline(x=0, line_dash="dash", line_color="#f4b75e")
            fig.update_layout(coloraxis_showscale=False)
            st.plotly_chart(style_fig(fig, 360), use_container_width=True)
            worst = valid_city_cm.iloc[0]
            insight(
                f"<b>Priority city:</b> {worst['City']} has the weakest fully loaded night "
                f"contribution at {inr(worst['Contribution margin / night order (₹)'], 2)} "
                "per night order. Review store utilization, rider cost and night demand density "
                "before adding more capacity.",
                warning=worst["Contribution margin / night order (₹)"] < 0,
            )
        elif not cm_city.empty and cm_city["Unabsorbed night store cost (₹)"].sum() > 0:
            st.info("Selected window has enabled night-store costs but no night delivered orders in those cities; per-order contribution margin is not defined.")
        st.markdown("### City scorecard")
        scorecard = city.merge(
            cm_city[["City", "Night store cost (₹)",
                    "Contribution margin / night order (₹)",
                    "Unabsorbed night store cost (₹)"]],
            left_on="city_clean", right_on="City", how="left"
        )
        scorecard = scorecard[[
            "city_clean", "delivered_orders", "night_orders", "night_share_pct",
            "gross_gmv", "refund_gmv", "net_gmv", "Night store cost (₹)",
            "Contribution margin / night order (₹)", "Unabsorbed night store cost (₹)"
        ]].rename(columns={
            "city_clean": "City", "delivered_orders": "Delivered orders",
            "night_orders": "Night orders", "night_share_pct": "Night share (%)",
            "gross_gmv": "Gross GMV (₹)", "refund_gmv": "Refunded GMV (₹)",
            "net_gmv": "Net GMV (₹)",
        })
        st.dataframe(scorecard, use_container_width=True, hide_index=True)
        zero_order_cost = float(cm_city.loc[cm_city["Night orders"].eq(0), "Night store cost (₹)"].sum()) if not cm_city.empty else 0.0
        if zero_order_cost:
            st.warning(f"{inr(zero_order_cost)} in fixed night-store cost belongs to enabled store-nights in cities with zero night orders. It is shown separately and is not divided by zero.")

# ----------------------------- PAGE 4 -----------------------------
elif page == "Delivery Performance":
    st.subheader("Delivery Performance: reliability during the night")
    if analysis_df.empty:
        st.warning("No delivered orders match the selected filters.")
    else:
        valid = analysis_df.dropna(subset=["promised_minutes", "delivered_minutes"]).copy()
        valid["delay_minutes"] = valid["delivered_minutes"] - valid["promised_minutes"]
        valid["on_time"] = valid["delay_minutes"] <= 0
        summary = on_time_summary(valid)
        left, right = st.columns(2)
        with left:
            fig = px.bar(
                summary, x="Period", y="On-time delivery (%)", text_auto=".1f",
                color="Period",
                color_discrete_map={"Day": "#4f9de8", "Night": "#4ed9c5"},
                title="On-time delivery rate (%)",
            )
            st.plotly_chart(style_fig(fig, 350), use_container_width=True)
        with right:
            fig = px.box(
                valid, x="period", y="delay_minutes", color="period",
                color_discrete_map={"Day": "#4f9de8", "Night": "#4ed9c5"},
                points=False, title="Delivery time variance vs promise (minutes)",
            )
            fig.add_hline(y=0, line_dash="dash", line_color="#f4b75e")
            st.plotly_chart(style_fig(fig, 350), use_container_width=True)
        by_city = valid.groupby(["city_clean", "period"])["on_time"].mean().mul(100).reset_index(name="On-time (%)")
        fig = px.bar(
            by_city, x="city_clean", y="On-time (%)", color="period", barmode="group",
            color_discrete_map={"Day": "#4f9de8", "Night": "#4ed9c5"},
            title="On-time delivery by city · day vs night",
        )
        st.plotly_chart(style_fig(fig, 370), use_container_width=True)
        st.markdown("### Delivery scorecard")
        st.dataframe(summary, use_container_width=True, hide_index=True)
        if len(summary) == 2:
            values = summary.set_index("Period")["On-time delivery (%)"]
            diff = values.get("Night", 0) - values.get("Day", 0)
            insight(
                f"Night on-time performance is {abs(diff):.1f} percentage points "
                f"{'higher' if diff >= 0 else 'lower'} than daytime performance. "
                "Use this as an operations strength only if contribution margin remains sustainable."
            )

# ----------------------------- PAGE 5 -----------------------------
elif page == "Experiment & Actions":
    st.subheader("Night free-delivery experiment")
    st.caption("Full experiment population since launch. This comparison intentionally uses both assigned groups and is not narrowed by the exploratory hour-band or group filters.")
    exp = DATA["experiment"].copy()
    exp_counts = exp.groupby("experiment_group")["customer_id"].nunique()
    # The assignment group is already mapped onto since_delivered during
    # load_and_prepare(). Do NOT merge it a second time: that creates
    # experiment_group_x / experiment_group_y and causes a KeyError.
    night_experiment_orders = DATA["since_delivered"].loc[
        DATA["since_delivered"]["period"].eq("Night")
        & DATA["since_delivered"]["experiment_group"].isin(["control", "free_delivery"])
    ].copy()
    exp_orders = night_experiment_orders.groupby("experiment_group")["order_id"].nunique()
    exp_table = pd.DataFrame({"experiment_group": ["control", "free_delivery"]})
    exp_table["assigned_users"] = exp_table["experiment_group"].map(exp_counts).fillna(0).astype(int)
    exp_table["night_delivered_orders"] = exp_table["experiment_group"].map(exp_orders).fillna(0).astype(int)
    exp_table["night_orders_per_assigned_user"] = (
        exp_table["night_delivered_orders"] / exp_table["assigned_users"].replace(0, pd.NA)
    )
    control_rate = exp_table.loc[exp_table.experiment_group.eq("control"), "night_orders_per_assigned_user"].iloc[0]
    free_rate = exp_table.loc[exp_table.experiment_group.eq("free_delivery"), "night_orders_per_assigned_user"].iloc[0]
    lift = (free_rate / control_rate - 1) * 100 if pd.notna(control_rate) and control_rate else float("nan")

    c = st.columns(3)
    exp_cards = [
        ("Control · night orders / user", f"{control_rate:.3f}" if pd.notna(control_rate) else "—", "Control group"),
        ("Free delivery · night orders / user", f"{free_rate:.3f}" if pd.notna(free_rate) else "—", "Treatment group"),
        ("Observed lift", pct(lift, 2), "Relative change vs control"),
    ]
    for col, (label, value, note) in zip(c, exp_cards):
        with col:
            kpi_card(label, value, note)
    plot_exp = exp_table.copy()
    plot_exp["Group"] = plot_exp["experiment_group"].map(
        {"control": "Control", "free_delivery": "Free delivery"}
    )
    fig = px.bar(
        plot_exp, x="Group", y="night_orders_per_assigned_user",
        text_auto=".3f", color="Group",
        color_discrete_map={"Control": "#4f9de8", "Free delivery": "#4ed9c5"},
        title="Night delivered orders per assigned user",
    )
    st.plotly_chart(style_fig(fig, 350), use_container_width=True)
    st.dataframe(
        exp_table.rename(columns={
            "experiment_group": "Experiment group",
            "assigned_users": "Assigned users",
            "night_delivered_orders": "Night delivered orders",
            "night_orders_per_assigned_user": "Night orders per assigned user",
        }),
        use_container_width=True, hide_index=True,
    )

    st.markdown("### Recommended business actions")
    if pd.notna(lift) and lift > 0:
        insight(
            f"<b>1 · Growth signal:</b> Free delivery is associated with a {lift:.2f}% "
            "increase in night delivered orders per assigned user in this experiment. "
            "Validate incremental contribution margin before scaling the offer."
        )
    else:
        insight(
            "<b>1 · Growth signal:</b> The observed free-delivery group did not outperform "
            "control on night orders per assigned user. Revisit offer design and targeting.",
            warning=True,
        )
    if not cm_city.empty:
        worst = cm_city.iloc[0]
        insight(
            f"<b>2 · Profitability:</b> Prioritize a store-utilization and rider-cost review "
            f"in {worst['City']}, the weakest city on fully loaded night contribution per order."
        )
    if not refund_df.empty:
        night_rate = refund_df.loc[refund_df.Period.eq("Night"), "Refund rate (%)"]
        day_rate = refund_df.loc[refund_df.Period.eq("Day"), "Refund rate (%)"]
        if len(night_rate) and len(day_rate) and float(night_rate.iloc[0]) > float(day_rate.iloc[0]):
            insight(
                "<b>3 · Customer experience:</b> Night refund rate is above daytime refund rate. "
                "Audit late-night order accuracy, packaging and store readiness.",
                warning=True,
            )
    st.markdown("### How to explain this in the AI interview")
    st.write(
        "“I evaluated night growth using delivered orders, not raw order rows. I cleaned "
        "duplicate source records, excluded test orders, converted UTC timestamps to IST, "
        "and retained refund transactions for refund and net-GMV calculations. I compared "
        "demand, AOV, on-time delivery, refunds and fully loaded contribution margin. "
        "The free-delivery result is an observed experiment lift, but I would scale it only "
        "after confirming incremental profit, not just order growth.”"
    )

# ----------------------------- PAGE 6 -----------------------------
elif page == "Data Quality":
    st.subheader("Data Quality & Methodology")
    st.caption("Transparent cleaning decisions and calculation rules used by this dashboard.")
    raw_count = len(DATA["raw"])
    cleaned_count = DATA["clean"]["order_id"].nunique()
    c = st.columns(4)
    quality = [
        ("Raw rows", f"{raw_count:,}", "Source orders.csv"),
        ("Test rows excluded", f'{DATA["test_rows_removed"]:,}', "is_test = true"),
        ("Duplicate rows removed", f'{DATA["duplicate_rows_removed"]:,}', "Repeated order_id after test removal"),
        ("UTC-stamped raw rows", f'{DATA["utc_raw_rows"]:,}', "created_at ending in Z"),
    ]
    for col, (label, value, note) in zip(c, quality):
        with col:
            kpi_card(label, value, note)

    st.markdown("### Cleaning rules")
    rules = [
        ("Test orders", "Rows flagged as test are excluded before deduplication."),
        ("Duplicate order records", "Repeated order_id records are collapsed to one order. Refund transactions use their own -R IDs and are retained."),
        ("Timestamps", "UTC timestamps ending in Z are converted to Asia/Kolkata. Naive timestamps are interpreted as IST."),
        ("Night definition", "Night is 00:00 inclusive to 04:00 exclusive IST. All other hours are Day."),
        ("Launch window", "Since launch starts at 28 September 2026, 00:00 IST."),
        ("Delivered-order metrics", "AOV, on-time, repeat rate, contribution margin and experiment order counts use delivered orders."),
        ("Refunds", "Refunded negative GMV is matched to the original order by removing the -R suffix from the refund transaction ID."),
        ("Net revenue", "22% × (GMV − discount) + delivery fee."),
        ("Contribution margin", "Net revenue − rider cost by hour − ₹7 packaging − applicable night store fixed cost."),
        ("Night store costs", "₹2,300 per night-enabled store for every calendar night since launch, including store-nights with zero orders."),
    ]
    st.dataframe(pd.DataFrame(rules, columns=["Area", "Rule"]), use_container_width=True, hide_index=True)

    st.markdown("### Dataset reconciliation")
    reconciliation = pd.DataFrame([
        ["Raw order rows", len(DATA["raw"])],
        ["Clean unique order IDs (non-test)", DATA["clean"]["order_id"].nunique()],
        ["Delivered orders · all 16 weeks", int(DATA["delivered"]["order_id"].nunique())],
        ["Since-launch rows · all statuses", len(DATA["since_all"])],
        ["Delivered since launch", len(DATA["since_delivered"])],
        ["Refund transaction rows retained", len(DATA["refund_rows"])],
    ], columns=["Check", "Rows / count"])
    st.dataframe(reconciliation, use_container_width=True, hide_index=True)
    st.markdown(
        '<div class="section-note">The headline counts are dataset reconciliation checks. '
        'Use the analysis filters to explore a selected date range or city subset without changing '
        'the challenge-wide headline counts.</div>',
        unsafe_allow_html=True,
    )

# ----------------------------- FOOTER -----------------------------
st.markdown("---")
st.markdown(
    '<div class="section-note">ZIPTTO NIGHT OWL ANALYTICS · Built from the supplied challenge data. '
    'All currency values are INR. All timestamps and night windows are interpreted in IST.</div>',
    unsafe_allow_html=True,
)
