import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np

st.set_page_config(
    page_title="ANAND STOCK SCANNER PRO",
    page_icon="📈",
    layout="wide"
)

st.title("ANAND STOCK SCANNER PRO V7.0")
st.subheader("NIFTY 500 SWING TRADING")

st.info("21 EMA | 50 EMA | 50 DMA | 200 DMA | RSI | BREAKOUT")

# NIFTY 500 LIST

@st.cache_data(ttl=86400)
def get_stocks():

    url = "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"

    df = pd.read_csv(url)

    df.columns = df.columns.str.strip()

    if "Symbol" not in df.columns:
        raise ValueError("NIFTY 500 Symbol column missing")

    symbols = df["Symbol"].dropna().astype(str).str.strip()

    return [s + ".NS" for s in symbols if s]


# RSI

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


# ANALYSIS

def analyse(symbol, data):

    try:

        if isinstance(data.columns, pd.MultiIndex):
            return None

        data = data.dropna(subset=["Close"])

        if len(data) < 200:
            return None

        close = data["Close"]

        volume = data["Volume"]

        price = float(close.iloc[-1])

        ema21 = close.ewm(
            span=21,
            adjust=False
        ).mean().iloc[-1]

        ema50 = close.ewm(
            span=50,
            adjust=False
        ).mean().iloc[-1]

        dma50 = close.rolling(50).mean().iloc[-1]

        dma200 = close.rolling(200).mean().iloc[-1]

        rsi = calculate_rsi(close).iloc[-1]

        avg_volume = volume.rolling(20).mean().iloc[-1]

        volume_ratio = (
            volume.iloc[-1] / avg_volume
            if avg_volume > 0 else 0
        )

        high52 = close.tail(252).max()

        previous_high = close.iloc[-253:-1].max()

        exit_alert = price < ema50

        breakout = (
            price > previous_high
            and volume_ratio >= 1.2
        )

        trend = (
            price > dma50
            and price > dma200
            and dma50 > dma200
        )

        if exit_alert:

            signal = "EXIT"

        elif (
            trend
            and price > ema21
            and 50 <= rsi <= 70
            and volume_ratio >= 1.2
        ):

            signal = "BUY"

        elif breakout:

            signal = "BREAKOUT"

        elif trend:

            signal = "WATCH"

        else:

            signal = "AVOID"

        return {
            "Stock": symbol.replace(".NS", ""),
            "Price": round(price, 2),
            "21 EMA": round(float(ema21), 2),
            "50 EMA": round(float(ema50), 2),
            "50 DMA": round(float(dma50), 2),
            "200 DMA": round(float(dma200), 2),
            "RSI": round(float(rsi), 2),
            "Volume": round(float(volume_ratio), 2),
            "52W High": round(float(high52), 2),
            "Breakout": breakout,
            "Signal": signal
        }

    except Exception:

        return None


# SCANNER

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
                period="1y",
                interval="1d",
                group_by="ticker",
                auto_adjust=True,
                threads=False,
                progress=False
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

        done = min(start + batch_size, total)

        progress.progress(done / total)

        status.write(
            "Scanning "
            + str(done)
            + " / "
            + str(total)
        )

    progress.empty()

    status.empty()

    return pd.DataFrame(results)


# DASHBOARD

if st.button("SCAN NIFTY 500", type="primary"):

    try:

        with st.spinner("Scanning stocks..."):

            df = scan_market()

        if df.empty:

            st.error("No stock data received")

        else:

            buy = df[df["Signal"] == "BUY"]

            breakout = df[df["Signal"] == "BREAKOUT"]

            watch = df[df["Signal"] == "WATCH"]

            exit_stocks = df[df["Signal"] == "EXIT"]

            avoid = df[df["Signal"] == "AVOID"]

            a, b, c, d = st.columns(4)

            a.metric("BUY", len(buy))

            b.metric("BREAKOUT", len(breakout))

            c.metric("WATCH", len(watch))

            d.metric("EXIT", len(exit_stocks))

            st.subheader("TOP 10 BUY STOCKS")

            top10 = buy.sort_values(
                "RSI",
                ascending=False
            ).head(10)

            st.dataframe(
                top10,
                use_container_width=True
            )

            st.subheader("BREAKOUT STOCKS")

            st.dataframe(
                breakout,
                use_container_width=True
            )

            st.subheader("EXIT ALERT")

            st.dataframe(
                exit_stocks,
                use_container_width=True
            )

            st.subheader("WATCH STOCKS")

            st.dataframe(
                watch,
                use_container_width=True
            )

            st.subheader("AVOID STOCKS")

            st.dataframe(
                avoid,
                use_container_width=True
            )

            st.download_button(
                "DOWNLOAD REPORT",
                df.to_csv(index=False).encode("utf-8-sig"),
                "ANAND_SCANNER_V7.csv",
                "text/csv"
            )

    except Exception as e:

        st.error(str(e))


st.caption("ANAND STOCK SCANNER PRO | V7.0")
