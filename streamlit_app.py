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

st.title("🤖 ANAND STOCK SCANNER PRO")
st.subheader("NIFTY 500 | SWING TRADING")

st.info(
    "આ સ્કેનર ટેક્નિકલ એનાલિસિસ માટે છે. "
    "BUY સિગ્નલ ખરીદીનો આદેશ નથી."
)

@st.cache_data(ttl=3600)
def get_stocks():

    url = "https://www.niftyindices.com/Index_Constituent/ind_nifty500list.csv"

    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    response = requests.get(
        url,
        headers=headers,
        timeout=30
    )

    response.raise_for_status()

    df = pd.read_csv(StringIO(response.text))

    return [
        str(x).strip() + ".NS"
        for x in df["Symbol"].dropna()
    ]


def calculate_rsi(series):

    delta = series.diff()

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

    rsi = 100 - (100 / (1 + rs))

    return rsi


def analyze_stock(symbol, data):

    try:

        if isinstance(data.columns, pd.MultiIndex):
            data = data.xs(
                symbol,
                axis=1,
                level=0
            )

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

        volume_ratio = (
            current_volume / avg_volume
            if avg_volume > 0 else 0
        )

        trend = price > dma50 and price > dma200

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
            "21 EMA": round(ema21, 2),
            "50 DMA": round(dma50, 2),
            "200 DMA": round(dma200, 2),
            "RSI": round(float(rsi), 2),
            "Volume Ratio": round(float(volume_ratio), 2),
            "Signal": signal
        }

    except Exception:
        return None


@st.cache_data(ttl=1800)
def scan_market():

    stocks = get_stocks()

    results = []

    progress = st.progress(0)

    status = st.empty()

    batch_size = 50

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
                threads=True,
                progress=False,
                timeout=30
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
            pass

        done = min(start + batch_size, total)

        progress.progress(done / total)

        status.write(
            f"Scanning: {done}/{total} stocks"
        )

    progress.empty()
    status.empty()

    return pd.DataFrame(results)


if st.button("🔍 SCAN NIFTY 500"):

    try:

        with st.spinner(
            "NIFTY 500 સ્કેન થઈ રહ્યું છે..."
        ):

            df = scan_market()

        if df.empty:

            st.error(
                "ડેટા મળ્યો નથી. થોડા સમય પછી ફરી પ્રયાસ કરો."
            )

        else:

            st.success(
                f"સ્કેન પૂર્ણ! {len(df)} શેરનું વિશ્લેષણ થયું."
            )

            buy = df[df["Signal"] == "BUY"]

            watch = df[df["Signal"] == "WATCH"]

            avoid = df[df["Signal"] == "AVOID"]

            c1, c2, c3 = st.columns(3)

            c1.metric("BUY 🟢", len(buy))

            c2.metric("WATCH 🟡", len(watch))

            c3.metric("AVOID 🔴", len(avoid))

            st.subheader("🟢 BUY STOCKS")

            st.dataframe(
                buy,
                use_container_width=True,
                hide_index=True
            )

            st.subheader("🟡 WATCH STOCKS")

            st.dataframe(
                watch,
                use_container_width=True,
                hide_index=True
            )

            st.subheader("🔴 AVOID STOCKS")

            st.dataframe(
                avoid,
                use_container_width=True,
                hide_index=True
            )

            csv = df.to_csv(index=False).encode("utf-8")

            st.download_button(
                "📥 DOWNLOAD SCAN REPORT",
                csv,
                "ANAND_STOCK_SCANNER.csv",
                "text/csv"
            )

    except Exception as e:

        st.error(f"Error: {e}")

st.caption(
    "ANAND STOCK SCANNER PRO | "
    "Technical Screening Only | Not Financial Advice"
)
