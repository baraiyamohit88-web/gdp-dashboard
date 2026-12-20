import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
from io import StringIO

st.set_page_config(
    page_title="ANAND STOCK SCANNER PRO",
    page_icon="📈",
    layout="wide"
)

st.title("ANAND STOCK SCANNER PRO")
st.subheader("NIFTY 500 SWING TRADING")
st.write("Gujarati + English Dashboard")

@st.cache_data(ttl=86400)
def get_stocks():

    url = "https://www.niftyindices.com/Index_Constituent/ind_nifty500list.csv"

    headers = {"User-Agent": "Mozilla/5.0"}

    response = requests.get(
        url,
        headers=headers,
        timeout=30
    )

    response.raise_for_status()

    df = pd.read_csv(
        StringIO(response.text),
        sep=",",
        engine="python",
        on_bad_lines="skip"
    )

    df.columns = df.columns.str.strip()

    if "Symbol" not in df.columns:
        raise ValueError("Symbol column not found")

    symbols = df["Symbol"].dropna().astype(str).str.strip()

    symbols = symbols[
        symbols.str.match(r"^[A-Za-z0-9&-]+$")
    ].drop_duplicates()

    if len(symbols) < 400:
        raise ValueError("Incomplete NIFTY 500 list")

    return [s + ".NS" for s in symbols]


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


def analyze_stock(symbol, data):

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

        rsi = calculate_rsi(close).iloc[-1]

        avg_volume = volume.rolling(20).mean().iloc[-1]

        current_volume = volume.iloc[-1]

        if not np.isfinite([
            price, ema21, dma50, dma200, rsi, avg_volume
        ]).all():
            return None

        if avg_volume <= 0:
            return None

        volume_ratio = current_volume / avg_volume

        if (
            price > ema21
            and price > dma50
            and price > dma200
            and dma50 > dma200
            and 50 <= rsi <= 70
            and volume_ratio >= 1.2
        ):
            signal = "BUY"

        elif price > dma200 and dma50 > dma200 and rsi >= 45:
            signal = "WATCH"

        else:
            signal = "AVOID"

        return {
            "Stock": symbol.replace(".NS", ""),
            "CMP": round(price, 2),
            "EMA21": round(float(ema21), 2),
            "DMA50": round(float(dma50), 2),
            "DMA200": round(float(dma200), 2),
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

    batch_size = 20

    total = len(stocks)

    for start in range(0, total, batch_size):

        batch = stocks[start:start + batch_size]

        try:

            downloaded = yf.download(
                batch,
                period="1y",
                interval="1d",
                auto_adjust=True,
                group_by="ticker",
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

                    result = analyze_stock(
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
            "Scanning stocks: "
            + str(done)
            + "/"
            + str(total)
        )

    progress.empty()
    status.empty()

    return pd.DataFrame(results)


st.divider()

if st.button("SCAN NIFTY 500", type="primary"):

    try:

        with st.spinner("Scanning NIFTY 500..."):

            df = scan_market()

        if df.empty:

            st.error("No stock data received. Try again later.")

        else:

            buy = df[df["Signal"] == "BUY"]
            watch = df[df["Signal"] == "WATCH"]
            avoid = df[df["Signal"] == "AVOID"]

            st.success("Scanning completed!")

            col1, col2, col3 = st.columns(3)

            col1.metric("BUY", len(buy))
            col2.metric("WATCH", len(watch))
            col3.metric("AVOID", len(avoid))

            st.subheader("BUY CANDIDATES")
            st.dataframe(buy, use_container_width=True)

            st.subheader("WATCHLIST")
            st.dataframe(watch, use_container_width=True)

            st.subheader("AVOID")
            st.dataframe(avoid, use_container_width=True)

            csv = df.to_csv(
                index=False
            ).encode("utf-8-sig")

            st.download_button(
                "DOWNLOAD REPORT",
                csv,
                "ANAND_STOCK_SCANNER.csv",
                "text/csv"
            )

    except Exception as e:

        st.error(str(e))


st.divider()

st.caption(
    "ANAND STOCK SCANNER PRO | Technical Screening Only"
)
