import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
from io import StringIO

st.set_page_config(
    page_title="ANAND STOCK SCANNER PRO V8.0",
    page_icon="📈",
    layout="wide"
)

st.title("ANAND STOCK SCANNER PRO V8.0")
st.subheader("NIFTY 500 COMBINED SWING SCANNER")

st.info(
    "BUY + BREAKOUT | TOP 10 | ENTRY | STOP LOSS | TARGET"
)

# --------------------------------
# NIFTY 500 STOCK LIST
# --------------------------------

@st.cache_data(ttl=86400)
def get_stocks():

    urls = [
        "https://archives.nseindia.com/content/indices/ind_nifty500list.csv",
        "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv"
    ]

    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    for url in urls:

        try:

            response = requests.get(
                url,
                headers=headers,
                timeout=20
            )

            response.raise_for_status()

            df = pd.read_csv(
                StringIO(response.content.decode("utf-8-sig"))
            )

            df.columns = df.columns.str.strip()

            if "Symbol" not in df.columns:
                continue

            symbols = (
                df["Symbol"]
                .dropna()
                .astype(str)
                .str.strip()
                .drop_duplicates()
            )

            if len(symbols) >= 400:

                return [
                    symbol + ".NS"
                    for symbol in symbols
                ]

        except Exception:
            continue

    raise ValueError("NIFTY 500 list unavailable")


# --------------------------------
# RSI
# --------------------------------

def calculate_rsi(close):

    delta = close.diff()

    gain = delta.clip(lower=0)

    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1/14,
        min_periods=14,
        adjust=False
    ).mean()

    avg_loss = loss.ewm(
        alpha=1/14,
        min_periods=14,
        adjust=False
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)

    return 100 - (100 / (1 + rs))


# --------------------------------
# STOCK ANALYSIS
# --------------------------------

def analyse(symbol, data):

    try:

        if isinstance(data.columns, pd.MultiIndex):
            return None

        data = data.dropna(subset=["Close"])

        if len(data) < 252:
            return None

        close = data["Close"].astype(float)

        volume = data["Volume"].fillna(0)

        high = data["High"].astype(float)

        low = data["Low"].astype(float)

        price = float(close.iloc[-1])

        ema21 = close.ewm(
            span=21,
            adjust=False
        ).mean()

        ema50 = close.ewm(
            span=50,
            adjust=False
        ).mean()

        dma50 = close.rolling(50).mean()

        dma200 = close.rolling(200).mean()

        rsi_series = calculate_rsi(close)

        rsi = float(rsi_series.iloc[-1])

        avg_volume = volume.rolling(20).mean().iloc[-1]

        volume_ratio = (
            float(volume.iloc[-1] / avg_volume)
            if avg_volume > 0 else 0
        )

        high52 = float(high.tail(252).max())

        previous_high = float(high.iloc[-253:-1].max())

        current_ema21 = float(ema21.iloc[-1])

        current_ema50 = float(ema50.iloc[-1])

        current_dma50 = float(dma50.iloc[-1])

        current_dma200 = float(dma200.iloc[-1])

        previous_ema50 = float(ema50.iloc[-2])

        # --------------------------------
        # SIGNALS
        # --------------------------------

        exit_alert = (
            price < current_ema50
        )

        trend = (
            price > current_dma50
            and price > current_dma200
            and current_dma50 > current_dma200
        )

        breakout = (
            price > previous_high
            and volume_ratio >= 1.2
        )

        buy = (
            trend
            and price > current_ema21
            and price > current_ema50
            and 50 <= rsi <= 70
            and volume_ratio >= 1.2
        )

        if exit_alert:

            signal = "EXIT"

        elif buy and breakout:

            signal = "BUY + BREAKOUT"

        elif buy:

            signal = "BUY"

        elif breakout:

            signal = "BREAKOUT"

        elif trend:

            signal = "WATCH"

        else:

            signal = "AVOID"

        # --------------------------------
        # ENTRY / STOP / TARGET
        # --------------------------------

        entry = price

        stop = max(
            current_ema50,
            price * 0.95
        )

        risk = entry - stop

        if risk <= 0:
            return None

        target1 = entry + (risk * 2)

        target2 = entry + (risk * 3)

        reward_risk = (target1 - entry) / risk

        # --------------------------------
        # RANKING SCORE
        # --------------------------------

        score = 0

        if trend:
            score += 30

        if price > current_ema21:
            score += 15

        if price > current_ema50:
            score += 15

        if 50 <= rsi <= 70:
            score += 15

        if breakout:
            score += 15

        if volume_ratio >= 1.5:
            score += 10

        if exit_alert:
            score = 0

        return {

            "Stock": symbol.replace(".NS", ""),

            "Price": round(price, 2),

            "Entry": round(entry, 2),

            "Stop Loss": round(stop, 2),

            "Target 1": round(target1, 2),

            "Target 2": round(target2, 2),

            "RR Ratio": round(reward_risk, 2),

            "21 EMA": round(current_ema21, 2),

            "50 EMA": round(current_ema50, 2),

            "50 DMA": round(current_dma50, 2),

            "200 DMA": round(current_dma200, 2),

            "RSI": round(rsi, 2),

            "Volume Ratio": round(volume_ratio, 2),

            "52W High": round(high52, 2),

            "Score": score,

            "Signal": signal

        }

    except Exception:
        return None


# --------------------------------
# MARKET SCANNER
# --------------------------------

def scan_market():

    stocks = get_stocks()

    results = []

    progress = st.progress(0)

    status = st.empty()

    total = len(stocks)

    batch_size = 20

    for start in range(0, total, batch_size):

        batch = stocks[start:start + batch_size]

        try:

            downloaded = yf.download(
                batch,
                period="2y",
                interval="1d",
                group_by="ticker",
                auto_adjust=True,
                threads=False,
                progress=False,
                timeout=20
            )

            if downloaded.empty:
                continue

            for symbol in batch:

                try:

                    if len(batch) == 1:

                        stock_data = downloaded

                    else:

                        stock_data = downloaded[symbol]

                    result = analyse(
                        symbol,
                        stock_data
                    )

                    if result:
                        results.append(result)

                except Exception:
                    continue

        except Exception:
            continue

        done = min(
            start + batch_size,
            total
        )

        progress.progress(done / total)

        status.write(
            f"Scanning {done}/{total}"
        )

    progress.empty()

    status.empty()

    return pd.DataFrame(results)


# --------------------------------
# DASHBOARD
# --------------------------------

if st.button(
    "SCAN NIFTY 500",
    type="primary",
    use_container_width=True
):

    try:

        with st.spinner("Scanning NIFTY 500..."):

            df = scan_market()

        if df.empty:

            st.error("No stock data received")

        else:

            st.session_state["scanner_data"] = df

            st.success(
                f"Successfully analysed {len(df)} stocks"
            )

    except Exception as error:

        st.error(str(error))


# --------------------------------
# SHOW RESULTS
# --------------------------------

if "scanner_data" in st.session_state:

    df = st.session_state["scanner_data"]

    buy = df[
        df["Signal"].isin([
            "BUY",
            "BUY + BREAKOUT"
        ])
    ]

    breakout = df[
        df["Signal"].isin([
            "BREAKOUT",
            "BUY + BREAKOUT"
        ])
    ]

    watch = df[
        df["Signal"] == "WATCH"
    ]

    exits = df[
        df["Signal"] == "EXIT"
    ]

    avoid = df[
        df["Signal"] == "AVOID"
    ]

    # TOP 10 COMBINED

    top10 = (
        df[
            df["Signal"].isin([
                "BUY",
                "BREAKOUT",
                "BUY + BREAKOUT"
            ])
        ]
        .sort_values(
            ["Score", "Volume Ratio", "RSI"],
            ascending=[False, False, False]
        )
        .head(10)
    )

    st.divider()

    st.subheader("MARKET SUMMARY")

    a, b, c, d = st.columns(4)

    a.metric("BUY", len(buy))

    b.metric("BREAKOUT", len(breakout))

    c.metric("WATCH", len(watch))

    d.metric("EXIT", len(exits))

    st.subheader("🏆 TOP 10 COMBINED STOCKS")

    st.dataframe(
        top10,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🟢 BUY STOCKS")

    st.dataframe(
        buy,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🔵 BREAKOUT STOCKS")

    st.dataframe(
        breakout,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🔴 50 EMA EXIT ALERT")

    st.dataframe(
        exits,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🟡 WATCH STOCKS")

    st.dataframe(
        watch,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("⚪ AVOID STOCKS")

    st.dataframe(
        avoid,
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "DOWNLOAD FULL REPORT",
        df.to_csv(
            index=False
        ).encode("utf-8-sig"),
        "ANAND_STOCK_SCANNER_V8.csv",
        "text/csv",
        use_container_width=True
    )

    st.download_button(
        "DOWNLOAD TOP 10",
        top10.to_csv(
            index=False
        ).encode("utf-8-sig"),
        "ANAND_TOP10.csv",
        "text/csv",
        use_container_width=True
    )


st.divider()

st.caption(
    "ANAND STOCK SCANNER PRO V8.0 | "
    "Technical Screening Only | "
    "Data may be delayed"
)
