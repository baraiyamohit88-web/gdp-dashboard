import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
from io import StringIO

st.set_page_config(layout="wide")

st.title("ANAND STOCK SCANNER PRO")
st.subheader("NIFTY 500 SWING TRADING")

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
            r = requests.get(
                url,
                headers=headers,
                timeout=15
            )

            r.raise_for_status()

            df = pd.read_csv(
                StringIO(r.content.decode("utf-8-sig"))
            )

            df.columns = df.columns.str.strip()

            if "Symbol" in df.columns:
                symbols = (
                    df["Symbol"]
                    .dropna()
                    .astype(str)
                    .str.strip()
                )

                symbols = symbols[
                    symbols.str.match(r"^[A-Za-z0-9&-]+$")
                ].drop_duplicates()

                if len(symbols) >= 400:
                    return [s + ".NS" for s in symbols]

        except Exception:
            continue

    raise ValueError(
        "NSE stock list unavailable. Try again later."
    )


def analyse(symbol, data):

    try:
        if isinstance(data.columns, pd.MultiIndex):
            return None

        close = data["Close"].dropna()
        volume = data["Volume"]

        if len(close) < 200:
            return None

        price = float(close.iloc[-1])

        ema21 = close.ewm(
            span=21,
            adjust=False
        ).mean().iloc[-1]

        dma50 = close.rolling(50).mean().iloc[-1]
        dma200 = close.rolling(200).mean().iloc[-1]

        delta = close.diff()

        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)

        avg_gain = gain.ewm(
            alpha=1/14,
            min_periods=14
        ).mean()

        avg_loss = loss.ewm(
            alpha=1/14,
            min_periods=14
        ).mean()

        rs = avg_gain / avg_loss.replace(0, np.nan)

        rsi = (100 - 100 / (1 + rs)).iloc[-1]

        avg_volume = volume.rolling(20).mean().iloc[-1]

        volume_ratio = (
            volume.iloc[-1] / avg_volume
            if avg_volume > 0 else 0
        )

        if not np.isfinite([
            price, ema21, dma50, dma200, rsi
        ]).all():
            return None

        if (
            price > ema21
            and price > dma50
            and price > dma200
            and dma50 > dma200
            and 50 <= rsi <= 70
            and volume_ratio >= 1.2
        ):
            signal = "BUY"

        elif price > dma200 and dma50 > dma200:
            signal = "WATCH"

        else:
            signal = "AVOID"

        return {
            "Stock": symbol.replace(".NS", ""),
            "Price": round(price, 2),
            "21 EMA": round(float(ema21), 2),
            "50 DMA": round(float(dma50), 2),
            "200 DMA": round(float(dma200), 2),
            "RSI": round(float(rsi), 2),
            "Volume Ratio": round(float(volume_ratio), 2),
            "Signal": signal
        }

    except Exception:
        return None


def scan_market():

    stocks = get_stocks()

    results = []

    progress = st.progress(0)

    status = st.empty()

    total = len(stocks)

    for start in range(0, total, 20):

        batch = stocks[start:start + 20]

        try:
            data = yf.download(
                batch,
                period="1y",
                interval="1d",
                group_by="ticker",
                auto_adjust=True,
                threads=False,
                progress=False
            )

            if data.empty:
                continue

            for symbol in batch:
                try:
                    if len(batch) == 1:
                        stock_data = data
                    else:
                        stock_data = data[symbol]

                    result = analyse(symbol, stock_data)

                    if result:
                        results.append(result)

                except Exception:
                    continue

        except Exception:
            pass

        done = min(start + 20, total)

        progress.progress(done / total)

        status.write(
            "Scanning: " + str(done) + "/" + str(total)
        )

    progress.empty()
    status.empty()

    return pd.DataFrame(results)


if st.button("SCAN NIFTY 500", type="primary"):

    try:
        with st.spinner("Scanning NIFTY 500..."):

            df = scan_market()

        if df.empty:
            st.error("No stock data received.")

        else:
            buy = df[df["Signal"] == "BUY"]
            watch = df[df["Signal"] == "WATCH"]
            avoid = df[df["Signal"] == "AVOID"]

            a, b, c = st.columns(3)

            a.metric("BUY", len(buy))
            b.metric("WATCH", len(watch))
            c.metric("AVOID", len(avoid))

            st.subheader("BUY STOCKS")
            st.dataframe(buy, use_container_width=True)

            st.subheader("WATCH STOCKS")
            st.dataframe(watch, use_container_width=True)

            st.subheader("AVOID STOCKS")
            st.dataframe(avoid, use_container_width=True)

            st.download_button(
                "DOWNLOAD REPORT",
                df.to_csv(index=False).encode("utf-8-sig"),
                "ANAND_SCANNER.csv",
                "text/csv"
            )

    except Exception as e:
        st.error(str(e))

st.caption("ANAND STOCK SCANNER | Technical Screening Only")
