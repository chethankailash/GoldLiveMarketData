from __future__ import annotations

import os
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import requests
import streamlit as st


st.set_page_config(
    page_title="Gold Market Dashboard",
    page_icon="🪙",
    layout="wide",
)


@st.cache_data(show_spinner=False, ttl=60)
def fetch_goldapi(symbol: str, currency: str, target_date: date | None, api_key: str) -> dict:
    date_path = f"/{target_date.isoformat()}" if target_date else ""
    url = f"https://www.goldapi.io/api/{symbol}/{currency}{date_path}"
    headers = {"x-access-token": api_key, "Content-Type": "application/json"}
    response = requests.get(url, headers=headers, timeout=20)
    response.raise_for_status()
    return response.json()


def safe_get(payload: dict, key: str, default=None):
    return payload.get(key, default) if isinstance(payload, dict) else default


def format_money(value: float | int | None) -> str:
    if value is None:
        return "—"
    return f"${value:,.2f}"


def to_series(history: list[dict]) -> pd.DataFrame:
    if not history:
        return pd.DataFrame(columns=["date", "price"])
    rows = []
    for item in history:
        rows.append(
            {
                "date": safe_get(item, "date"),
                "price": safe_get(item, "price"),
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    return df.dropna(subset=["date", "price"]).sort_values("date")


def fmt_timestamp(value):
    if not isinstance(value, (int, float)):
        return "—"
    try:
        return pd.to_datetime(int(value), unit="s").strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, OSError):
        return "—"


st.markdown(
    """
    <style>
        .hero {
            padding: 1.5rem 2rem;
            border-radius: 20px;
            background: radial-gradient(circle at 20% 20%, #f6d365, #fda085 50%, #f5b041 100%);
            color: #2d1a00;
        }
        .hero h1 {
            margin-bottom: 0.2rem;
            font-size: 2.6rem;
        }
        .hero p {
            margin-top: 0.3rem;
            font-size: 1.05rem;
        }
        .metric-card {
            padding: 1rem 1.2rem;
            border-radius: 14px;
            background: #fff7ea;
            border: 1px solid #f0d9b5;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="hero">
        <h1>Gold Market Data Dashboard</h1>
        <p>Real-time spot pricing, trend snapshots, and quick historical views powered by GoldAPI.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Controls")
    symbol = st.selectbox("Metal", ["XAU", "XAG", "XPT", "XPD"], index=0)
    currency = st.selectbox("Currency", ["USD", "EUR", "GBP", "INR", "JPY"], index=0)
    use_latest = st.checkbox("Use latest data", value=True)
    as_of_date = None
    if not use_latest:
        as_of_date = st.date_input(
            "As of date",
            value=date.today(),
            help="Choose a specific date for historical data.",
        )
    history_days = st.slider("History (days)", min_value=0, max_value=30, value=7)
    refresh = st.button("Refresh data")


api_key = os.getenv("GOLDAPI_KEY")
if not api_key:
    st.error("Please set the GOLDAPI_KEY environment variable to continue.")
    st.stop()

with st.spinner("Fetching gold market data..."):
    try:
        if refresh:
            st.cache_data.clear()
        latest_payload = fetch_goldapi(symbol, currency, as_of_date, api_key)
    except requests.RequestException as exc:
        st.error(f"GoldAPI request failed: {exc}")
        st.stop()


price = safe_get(latest_payload, "price")
price_gram = safe_get(latest_payload, "price_gram_24k")
open_price = safe_get(latest_payload, "open_price")
high_price = safe_get(latest_payload, "high_price")
low_price = safe_get(latest_payload, "low_price")
prev_close = safe_get(latest_payload, "prev_close_price")
change = safe_get(latest_payload, "ch")
change_pct = safe_get(latest_payload, "chp")
timestamp = safe_get(latest_payload, "timestamp")
last_updated = safe_get(latest_payload, "date")
exchange = safe_get(latest_payload, "exchange")
symbol_label = safe_get(latest_payload, "symbol")
open_time = safe_get(latest_payload, "open_time")
ask = safe_get(latest_payload, "ask")
bid = safe_get(latest_payload, "bid")


col1, col2, col3 = st.columns([1.1, 1.1, 1.2])
with col1:
    st.markdown("<div class='metric-card'>", unsafe_allow_html=True)
    st.metric(
        "Spot Price",
        format_money(price),
        f"{change_pct:.2f}%" if isinstance(change_pct, (int, float)) else "—",
    )
    st.caption("Per troy ounce")
    st.markdown("</div>", unsafe_allow_html=True)

with col2:
    st.markdown("<div class='metric-card'>", unsafe_allow_html=True)
    st.metric("Price / gram (24k)", format_money(price_gram))
    st.caption("Computed by API")
    st.markdown("</div>", unsafe_allow_html=True)

with col3:
    st.markdown("<div class='metric-card'>", unsafe_allow_html=True)
    st.metric("Daily Range", f"{format_money(low_price)} → {format_money(high_price)}")
    st.caption(f"Open {format_money(open_price)} · Prev close {format_money(prev_close)}")
    st.markdown("</div>", unsafe_allow_html=True)


st.markdown("---")

left, right = st.columns([1.2, 1])

with left:
    st.subheader("Market Snapshot")
    snapshot_rows = [
        ("Metal", symbol),
        ("Currency", currency),
        ("As of date", last_updated or "Latest"),
        ("Timestamp", timestamp or "—"),
        ("Change", f"{change:+.2f}" if isinstance(change, (int, float)) else "—"),
        ("Change %", f"{change_pct:.2f}%" if isinstance(change_pct, (int, float)) else "—"),
    ]
    st.dataframe(
        pd.DataFrame(snapshot_rows, columns=["Metric", "Value"]),
        hide_index=True,
        use_container_width=True,
    )

with right:
    st.subheader("Quick Notes")
    st.write(
        "GoldAPI can return daily data when a date is specified. "
        "Use the history slider to build a short range chart. "
        "Higher values may use more API calls."
    )


st.markdown("---")
st.subheader("Detailed Market View")

top_a, top_b, top_c = st.columns(3)
with top_a:
    st.markdown("<div class='metric-card'>", unsafe_allow_html=True)
    st.metric("Bid", format_money(bid))
    st.caption("Best bid price")
    st.markdown("</div>", unsafe_allow_html=True)

with top_b:
    st.markdown("<div class='metric-card'>", unsafe_allow_html=True)
    st.metric("Ask", format_money(ask))
    st.caption("Best ask price")
    st.markdown("</div>", unsafe_allow_html=True)

with top_c:
    st.markdown("<div class='metric-card'>", unsafe_allow_html=True)
    st.metric("Exchange", exchange or "—")
    st.caption(symbol_label or "—")
    st.markdown("</div>", unsafe_allow_html=True)

details_rows = [
    ("Metal", safe_get(latest_payload, "metal")),
    ("Currency", safe_get(latest_payload, "currency")),
    ("Symbol", symbol_label),
    ("Exchange", exchange),
    ("Open Time (UTC)", fmt_timestamp(open_time)),
    ("Last Updated (UTC)", fmt_timestamp(timestamp)),
    ("Open Price", format_money(open_price)),
    ("Prev Close", format_money(prev_close)),
    ("High", format_money(high_price)),
    ("Low", format_money(low_price)),
    ("Change", f"{change:+.2f}" if isinstance(change, (int, float)) else "—"),
    ("Change %", f"{change_pct:.2f}%" if isinstance(change_pct, (int, float)) else "—"),
]

st.dataframe(
    pd.DataFrame(details_rows, columns=["Field", "Value"]),
    hide_index=True,
    use_container_width=True,
)

st.subheader("Per-Gram Pricing")
gram_keys = [
    ("24k", "price_gram_24k"),
    ("22k", "price_gram_22k"),
    ("21k", "price_gram_21k"),
    ("20k", "price_gram_20k"),
    ("18k", "price_gram_18k"),
    ("16k", "price_gram_16k"),
    ("14k", "price_gram_14k"),
    ("10k", "price_gram_10k"),
]
gram_rows = [
    {"Purity": label, "Price / gram": format_money(safe_get(latest_payload, key))}
    for label, key in gram_keys
]
st.dataframe(pd.DataFrame(gram_rows), hide_index=True, use_container_width=True)


history_payloads: list[dict] = []
if history_days > 0:
    with st.spinner("Loading history..."):
        for delta in range(history_days, 0, -1):
            target = (as_of_date or date.today()) - timedelta(days=delta)
            try:
                payload = fetch_goldapi(symbol, currency, target, api_key)
                history_payloads.append(payload)
            except requests.RequestException:
                continue

history_df = to_series(history_payloads)

if history_df.empty:
    st.info("Not enough history to chart yet. Try increasing the history range or check your API plan.")
else:
    fig = px.area(
        history_df,
        x="date",
        y="price",
        title="Spot Price Trend",
        labels={"date": "Date", "price": f"{symbol} price ({currency})"},
        color_discrete_sequence=["#c9982f"],
    )
    fig.update_traces(line=dict(width=3))
    fig.update_layout(
        height=380,
        plot_bgcolor="#fffaf0",
        paper_bgcolor="#fffaf0",
        margin=dict(l=20, r=20, t=60, b=20),
    )
    st.plotly_chart(fig, use_container_width=True)


st.markdown("---")
st.caption("Data provided by GoldAPI. This dashboard is for informational purposes only.")
