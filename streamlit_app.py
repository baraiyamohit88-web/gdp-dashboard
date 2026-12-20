import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
import time
from io import StringIO

st.set_page_config(
    page_title="ANAND STOCK SCANNER PRO",
    page_icon="📈",
    layout="wide"
)

st.title("🤖 ANAND STOCK SCANNER PRO")
st.subheader("NIFTY 500 | SWING TRADING")

st.info(
    "ગુજરાતી + English Dashboard | "
    "Technical Analysis Only"
)


# GET NIFTY 500 STOCK LIST

@st.cache_data(ttl=86400)
def get_stocks():

    url = (
        "https://www.niftyindices.com/"
        "Index_Constituent/ind_nifty500list.csv"
    )

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "text/csv,*/*"
    }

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

    df.columns = (
        df.columns.str.strip().str.replace("\ufeff", "")
    )

    if "Symbol" not in df.columns:
        raise ValueError(
            "CSVમાં Symbol column મળ્યો નથી. "
            "Nifty Indices ડેટા તપાસો."
        )

    stocks = (
        df["Symbol"]
        .dropna()
        .astype(str)
        .str.strip()
    )

    stocks = stocks[
        stocks.str.match(r"^[A-Za-z0-9&-]+$")
    ]

    stocks = stocks.drop_duplicates()

    if len(stocks) < 400:
        raise ValueError(
            f"અપૂરતી શેર યાદી મળી: {len(stocks)}"
        )

    return [s + ".NS" for s in stocks]


# RSI CALCULATION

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


# EXTRACT STOCK DATA

def extract_stock(downloaded, symbol, batch):

    if len(batch) == 1:
        return downloaded

    if isinstance(downloaded.columns, pd.MultiIndex):

        if symbol in downloaded.columns.get_level_values(0):
            return downloaded[symbol]

        if symbol in downloaded.columns.get_level_values(1):
            return downloaded.xs(
                symbol,
                axis=1,
                level=1
            )

    return pd.DataFrame()


# STOCK ANALYSIS

def analyze_stock(symbol, data):

    try:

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

        dma50 = close.rolling(50).mean().iloc[-1]

        dma200 = close.rolling(200).mean().iloc[-1]

        rsi = calculate_rsi(close).iloc[-1]

        avg_volume = volume.rolling(20).mean().iloc[-1]

        current_volume = volume.iloc[-1]

        if pd.isna(avg_volume) or avg_volume <= 0:
            return None

        volume_ratio = current_volume / avg_volume

        if pd.isna(rsi):
            return None

        trend = (
            price > dma50
            and price > dma200
        )

        entry = price > ema21

        volume_ok = volume_ratio >= 1.2

        if (
            trend
            and entry
            and 50 <= rsi <= 70
            and volume_ok
        ):

            signal = "BUY"

        elif trend and rsi >= 45:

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


# MARKET SCANNER

def scan_market():

    stocks = get_stocks()

    results = []

    total = len(stocks)

    progress = st.progress(0)

    status = st.empty()

    batch_size = 25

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
                progress=False,
                timeout=30
            )

            if downloaded.empty:
                continue

            for symbol in batch:

                try:

                    stock_data = extract_stock(
                        downloaded,
                        symbol,
                        batch
                    )

                    if stock_data.empty:
                        continue

                    result = analyze_stock(
                        symbol,
                        stock_data
                    )

                    if result:
                        results.append(result)

                except Exception:
                    continue

        except Exception:
            pass

        done = min(start + batch_size, total)

        progress.progress(done / total)

        status.write(
            f"Scanning NIFTY 500: {done}/{total}"
        )

    progress.empty()

    status.empty()

    return pd.DataFrame(results)


# DASHBOARD

st.divider()

st.subheader("📊 NIFTY 500 STOCK SCANNER")

if st.button(
    "🔍 SCAN NIFTY 500",
    use_container_width=True
):

    try:

        with st.spinner(
     if st.button("🔍 SCAN NIFTY 500", use_container_width=True):

    try:
        with st.spinner("શેરનું સ્કેનિંગ ચાલુ છે. રાહ જુઓ."):
            df = scan_market()

        if df.empty:
            st.error("ડેટા મળ્યો નથી. ફરી પ્રયાસ કરો.")

        else:
            st.success(
                f"સ્કેન પૂર્ણ: {len(df)} શેરનું વિશ્લેષણ થયું."
            )

            buy = df[df["Signal"] == "BUY"]
            watch = df[df["Signal"] == "WATCH"]
            avoid = df[df["Signal"] == "AVOID"]

            c1, c2, c3 = st.columns(3)

            c1.metric("BUY 🟢", len(buy))
            c2.metric("WATCH 🟡", len(watch))
            c3.metric("AVOID 🔴", len(avoid))

            st.subheader("🟢 BUY STOCKS")
            st.dataframe(buy, use_container_width=True)

            st.subheader("🟡 WATCH STOCKS")
            st.dataframe(watch, use_container_width=True)

            st.subheader("🔴 AVOID STOCKS")
            st.dataframe(avoid, use_container_width=True)

            st.download_button(
                "📥 DOWNLOAD REPORT",
                df.to_csv(index=False).encode("utf-8-sig"),
                "ANAND_STOCK_SCANNER.csv",
                "text/csv"
            )

    except Exception as e:
        st.error(f"ERROR: {e}")

st.caption("ANAND STOCK SCANNER PRO | Technical Screening Only")
