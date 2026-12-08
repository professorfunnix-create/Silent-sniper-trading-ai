import streamlit as st
import requests
from datetime import datetime, timezone, timedelta

# SILENT SNIPER AI - educational trading dashboard
# This app provides market snapshots and virtual trading only.
# It does NOT connect to MT5 or place real orders.

st.set_page_config(
    page_title="SILENT SNIPER AI",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
.stApp { background: #080b12; color: #f4f4f4; }
[data-testid="stSidebar"] { background: #101522; }
h1, h2, h3 { color: #d6b45a; }
div.stButton > button {
    background: #d6b45a; color: #080b12; border: 0;
    border-radius: 8px; font-weight: 700;
}
div.stButton > button:hover { background: #f0cf78; color: #080b12; }
[data-testid="stMetric"] {
    background: #111827; border: 1px solid #273247;
    padding: 12px; border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)

# ---------- Persistent-for-session demo account ----------
if "balance" not in st.session_state:
    st.session_state.balance = 1000.00
if "open_trades" not in st.session_state:
    st.session_state.open_trades = []
if "trade_history" not in st.session_state:
    st.session_state.trade_history = []
if "next_trade_id" not in st.session_state:
    st.session_state.next_trade_id = 1

def get_json(url, params=None):
    response = requests.get(url, params=params, timeout=12,
                            headers={"User-Agent": "SilentSniperAI/1.0"})
    response.raise_for_status()
    return response.json()

def get_market_prices():
    prices = {}
    errors = {}

    # BTC/USD indicative spot price
    try:
        data = get_json(
            "https://api.coingecko.com/api/v3/simple/price",
            {"ids": "bitcoin", "vs_currencies": "usd"}
        )
        prices["BTC/USD"] = float(data["bitcoin"]["usd"])
    except Exception as exc:
        errors["BTC/USD"] = str(exc)

    # EUR/USD reference rate (not a broker bid/ask quote)
    try:
        data = get_json("https://api.frankfurter.app/latest",
                        {"from": "EUR", "to": "USD"})
        prices["EUR/USD"] = float(data["rates"]["USD"])
    except Exception as exc:
        errors["EUR/USD"] = str(exc)

    # Gold indicative spot price; availability depends on the provider
    try:
        data = get_json("https://api.gold-api.com/price/XAU")
        value = data.get("price") or data.get("Price")
        if value is None:
            raise ValueError("Gold provider returned an unexpected response.")
        prices["XAU/USD"] = float(value)
    except Exception as exc:
        errors["XAU/USD"] = str(exc)

    return prices, errors


def get_historical_prices(symbol):
    """Fetch public historical reference prices for the demo signal scanner."""
    end = datetime.now(timezone.utc).date()
    if symbol == "BTC/USD":
        data = get_json(
            "https://api.coingecko.com/api/v3/coins/bitcoin/market_chart",
            {"vs_currency": "usd", "days": "90", "interval": "daily"}
        )
        return [float(item[1]) for item in data.get("prices", [])]

    if symbol == "EUR/USD":
        start = end - timedelta(days=100)
        url = f"https://api.frankfurter.app/{start}..{end}"
        data = get_json(url, {"from": "EUR", "to": "USD"})
        rates = data.get("rates", {})
        return [float(rates[day]["USD"]) for day in sorted(rates)]

    raise ValueError("Historical data is not yet supported for this market.")

def simple_rsi(values, period=14):
    if len(values) <= period:
        raise ValueError("Not enough historical prices to calculate RSI.")
    changes = [values[i] - values[i - 1] for i in range(1, len(values))]
    recent = changes[-period:]
    gains = [change for change in recent if change > 0]
    losses = [-change for change in recent if change < 0]
    average_gain = sum(gains) / period
    average_loss = sum(losses) / period
    if average_loss == 0:
        return 100.0 if average_gain > 0 else 50.0
    relative_strength = average_gain / average_loss
    return 100 - (100 / (1 + relative_strength))

def create_signal(values):
    if len(values) < 50:
        raise ValueError("At least 50 historical prices are required.")
    sma20 = sum(values[-20:]) / 20
    sma50 = sum(values[-50:]) / 50
    rsi = simple_rsi(values, 14)
    latest = values[-1]

    if sma20 > sma50 and latest > sma20 and 50 <= rsi < 68:
        signal = "BUY"
        reason = "The 20-period average is above the 50-period average, price is above the short average, and RSI shows upward momentum without being extremely high."
    elif sma20 < sma50 and latest < sma20 and 32 < rsi <= 50:
        signal = "SELL"
        reason = "The 20-period average is below the 50-period average, price is below the short average, and RSI shows downward momentum without being extremely low."
    else:
        signal = "WAIT"
        reason = "The trend and momentum conditions do not agree strongly enough for this simple rules-based scanner."
    return latest, sma20, sma50, rsi, signal, reason


def trade_pnl(trade, exit_price):
    movement = exit_price - trade["entry"]
    if trade["direction"] == "SELL":
        movement = -movement
    return movement * trade["quantity"]

# ---------- Sidebar ----------
st.sidebar.title("🎯 SILENT SNIPER")
st.sidebar.caption("TRADING ANALYSIS TERMINAL")
page = st.sidebar.radio(
    "COMMAND CENTER",
    ["Dashboard", "Signal Scanner", "Risk Manager", "Virtual Trading", "Trade History"]
)
st.sidebar.success("SIMULATION MODE")
st.sidebar.caption("No real broker orders are placed.")

st.title("🎯 SILENT SNIPER AI")
st.caption("Market analysis • Risk tools • Virtual trading")
st.warning(
    "Educational prototype. Prices may be delayed or unavailable. "
    "Signals are not generated as guaranteed predictions. "
    "All trades in this app are simulated."
)

# ---------- Dashboard ----------
if page == "Dashboard":
    st.header("Market Dashboard")

    balance = st.session_state.balance
    unrealized = sum(
        trade_pnl(t, t["current"]) for t in st.session_state.open_trades
    )
    equity = balance + unrealized

    c1, c2, c3 = st.columns(3)
    c1.metric("Virtual balance", f"${balance:,.2f}")
    c2.metric("Open positions", str(len(st.session_state.open_trades)))
    c3.metric("Virtual equity", f"${equity:,.2f}")

    st.subheader("Market Watch")
    if st.button("🔄 Refresh market prices"):
        st.session_state.market_refresh = datetime.now(timezone.utc).isoformat()

    prices, errors = get_market_prices()
    market_cols = st.columns(3)
    for col, symbol in zip(market_cols, ["BTC/USD", "EUR/USD", "XAU/USD"]):
        with col:
            st.markdown(f"#### {symbol}")
            if symbol in prices:
                if symbol == "EUR/USD":
                    st.metric("Reference rate", f"{prices[symbol]:.5f}")
                else:
                    st.metric("Indicative price", f"${prices[symbol]:,.2f}")
            else:
                st.info("Price currently unavailable.")
                if symbol in errors:
                    st.caption("The data provider may be busy or unreachable.")

    st.caption(
        "BTC uses CoinGecko indicative spot data; EUR/USD uses Frankfurter "
        "daily reference rates; gold uses Gold-API when available. "
        "These are not executable broker quotes."
    )

    st.subheader("Open Virtual Positions")
    if not st.session_state.open_trades:
        st.info("No open virtual positions.")
    else:
        for t in st.session_state.open_trades:
            pnl = trade_pnl(t, t["current"])
            st.write(
                f"**#{t['id']} {t['symbol']} {t['direction']}** — "
                f"Entry {t['entry']:,.5f} | Current {t['current']:,.5f} | "
                f"Unrealized P/L ${pnl:,.2f}"
            )

# ---------- Signal Scanner ----------
elif page == "Signal Scanner":
    st.header("BUY / SELL / WAIT Signal Scanner")
    st.write(
        "This scanner checks historical prices using two moving averages "
        "(20 and 50 periods) and a 14-period RSI."
    )
    st.warning(
        "Signals are educational rule-based outputs, not reliable predictions "
        "or instructions to place a real trade. Historical data can be delayed, "
        "incomplete, or unavailable."
    )

    selected_market = st.selectbox(
        "Choose a market",
        ["BTC/USD", "EUR/USD"],
        help="Gold historical-signal support will be added in a later update."
    )

    if st.button("🔍 ANALYSE MARKET", type="primary"):
        with st.spinner("Downloading historical prices and checking indicators..."):
            try:
                history = get_historical_prices(selected_market)
                latest, sma20, sma50, rsi, signal, reason = create_signal(history)
                st.session_state.last_signal = {
                    "market": selected_market,
                    "latest": latest,
                    "sma20": sma20,
                    "sma50": sma50,
                    "rsi": rsi,
                    "signal": signal,
                    "reason": reason,
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
            except Exception as exc:
                st.error(
                    "The scanner could not retrieve enough historical data. "
                    "Please try again later. The data provider may be unavailable."
                )
                st.caption(f"Technical detail: {exc}")

    result = st.session_state.get("last_signal")
    if result and result["market"] == selected_market:
        st.divider()
        st.subheader(f"{result['market']} Analysis")
        left, middle, right = st.columns(3)
        left.metric("Latest reference price", f"{result['latest']:,.5f}")
        middle.metric("RSI (14)", f"{result['rsi']:.1f}")
        right.metric("SMA trend", "Upward" if result["sma20"] > result["sma50"] else "Downward" if result["sma20"] < result["sma50"] else "Flat")

        if result["signal"] == "BUY":
            st.success("SIGNAL: BUY")
        elif result["signal"] == "SELL":
            st.error("SIGNAL: SELL")
        else:
            st.info("SIGNAL: WAIT")

        st.write(result["reason"])
        st.write(f"20-period moving average: **{result['sma20']:,.5f}**")
        st.write(f"50-period moving average: **{result['sma50']:,.5f}**")
        st.caption(f"Analysis generated: {result['time']}")
        st.caption(
            "The scanner does not account for spreads, fees, slippage, "
            "broker execution, news, or your personal risk limits. "
            "It does not place trades."
        )
    else:
        st.info("Choose a market and tap ANALYSE MARKET to generate a signal.")


# ---------- Risk Manager ----------
elif page == "Risk Manager":
    st.header("Automatic Risk Manager")
    st.write(f"Current virtual balance: **${st.session_state.balance:,.2f}**")

    with st.form("risk_form"):
        risk_pct = st.number_input("Risk percentage (%)", 0.1, 10.0, 1.0, 0.1)
        entry = st.number_input("Entry price", min_value=0.000001, value=90000.0)
        stop = st.number_input("Stop-loss price", min_value=0.0, value=89000.0)
        target = st.number_input("Take-profit price", min_value=0.000001, value=92000.0)
        direction = st.selectbox("Trade direction", ["BUY", "SELL"])
        submitted = st.form_submit_button("CALCULATE RISK")

    if submitted:
        valid = (
            (direction == "BUY" and stop < entry < target) or
            (direction == "SELL" and target < entry < stop)
        )
        if not valid:
            st.error("Invalid levels. BUY requires SL < entry < TP. "
                     "SELL requires TP < entry < SL.")
        else:
            risk_cash = st.session_state.balance * risk_pct / 100
            stop_distance = abs(entry - stop)
            target_distance = abs(target - entry)
            quantity = risk_cash / stop_distance
            potential_reward = quantity * target_distance
            ratio = target_distance / stop_distance
            a, b, c = st.columns(3)
            a.metric("Cash risk (before costs)", f"${risk_cash:,.2f}")
            b.metric("Suggested quantity", f"{quantity:.8f}")
            c.metric("Potential reward", f"${potential_reward:,.2f}")
            st.success(f"Risk-to-reward: 1:{ratio:.2f}")
            st.caption("Simplified sizing only. Contract sizes, spread, fees, "
                       "slippage, leverage and broker rules are not included.")

# ---------- Virtual Trading ----------
elif page == "Virtual Trading":
    st.header("Virtual Trading Account")
    st.metric("Virtual balance", f"${st.session_state.balance:,.2f}")
    st.info("This is a demo ledger. Opening or closing a position does not "
            "send an order to any broker.")

    st.subheader("Open a virtual position")
    with st.form("open_trade_form"):
        symbol = st.selectbox("Market", ["BTC/USD", "EUR/USD", "XAU/USD"])
        direction = st.selectbox("Direction", ["BUY", "SELL"])
        entry = st.number_input("Entry price", min_value=0.000001,
                                value=90000.0, format="%.5f")
        quantity = st.number_input("Quantity", min_value=0.000001,
                                   value=0.01, format="%.8f")
        stop = st.number_input("Stop-loss", min_value=0.0,
                               value=89000.0, format="%.5f")
        target = st.number_input("Take-profit", min_value=0.000001,
                                 value=92000.0, format="%.5f")
        open_submitted = st.form_submit_button("OPEN VIRTUAL TRADE")

    if open_submitted:
        valid = (
            entry > 0 and quantity > 0 and
            ((direction == "BUY" and stop < entry < target) or
             (direction == "SELL" and target < entry < stop))
        )
        if not valid:
            st.error("Check your values. BUY requires SL < entry < TP; "
                     "SELL requires TP < entry < SL.")
        else:
            trade = {
                "id": st.session_state.next_trade_id,
                "symbol": symbol,
                "direction": direction,
                "entry": float(entry),
                "current": float(entry),
                "quantity": float(quantity),
                "stop": float(stop),
                "target": float(target),
                "opened_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            st.session_state.open_trades.append(trade)
            st.session_state.next_trade_id += 1
            st.success(f"Virtual trade #{trade['id']} opened.")
            st.rerun()

    st.subheader("Manage open positions")
    if not st.session_state.open_trades:
        st.info("No open virtual positions.")
    else:
        for trade in list(st.session_state.open_trades):
            st.markdown(f"**Trade #{trade['id']} — {trade['symbol']} "
                        f"{trade['direction']}**")
            st.write(
                f"Entry: {trade['entry']:,.5f} | "
                f"Current: {trade['current']:,.5f} | "
                f"SL: {trade['stop']:,.5f} | TP: {trade['target']:,.5f}"
            )
            with st.form(f"manage_{trade['id']}"):
                new_price = st.number_input(
                    "Set simulated current/exit price",
                    min_value=0.000001,
                    value=float(trade["current"]),
                    format="%.5f",
                    key=f"price_{trade['id']}"
                )
                col1, col2 = st.columns(2)
                update = col1.form_submit_button("UPDATE PRICE")
                close = col2.form_submit_button("CLOSE TRADE")
            if update:
                trade["current"] = float(new_price)
                st.success(f"Trade #{trade['id']} price updated.")
                st.rerun()
            if close:
                pnl = trade_pnl(trade, float(new_price))
                trade["current"] = float(new_price)
                trade["profit"] = pnl
                trade["closed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                st.session_state.balance += pnl
                st.session_state.trade_history.append(trade.copy())
                st.session_state.open_trades.remove(trade)
                st.success(f"Trade closed. Simulated P/L: ${pnl:,.2f}")
                st.rerun()

# ---------- Trade History ----------
elif page == "Trade History":
    st.header("Completed Virtual Trades")
    st.metric("Current virtual balance", f"${st.session_state.balance:,.2f}")
    if not st.session_state.trade_history:
        st.info("No completed virtual trades yet.")
    else:
        for trade in reversed(st.session_state.trade_history):
            st.markdown(
                f"**Trade #{trade['id']} — {trade['symbol']} "
                f"{trade['direction']}**"
            )
            st.write(
                f"Entry: {trade['entry']:,.5f} | Exit: {trade['current']:,.5f} | "
                f"P/L: ${trade['profit']:,.2f} | Closed: {trade['closed_at']}"
            )
            st.divider()

st.caption("SILENT SNIPER AI • Prototype • Virtual trading only")
