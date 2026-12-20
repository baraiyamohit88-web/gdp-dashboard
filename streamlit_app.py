import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime

st.set_page_config(
    page_title="ANAND STOCK SCANNER",
    page_icon="📈",
    layout="wide"
)

st.title("🤖 ANAND STOCK SCANNER PRO")
st.subheader("NIFTY 500 | Swing Trading")
st.caption("ગુજરાતી + English Dashboard")

st.info("આ સ્કેનર ટેક્નિકલ એનાલિસિસ માટે છે. BUY સિગ્નલ ખરીદીનો આદેશ નથી.")

@st.cache_data(ttl=1800)
def get_stocks():
    url = "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"
    df = pd.read_csv(url)
    return df["Symbol"].dropna().tolist()


def scan_stock(symbol):

    df = yf.download(
        symbol + ".NS",
        period="1y",
        interval="1d",
        auto_adjust=True,
        progress=False
    )

    if df.empty or len(df) < 210:
        return None

    close = df["Close"].squeeze()
    high = df["High"].squeeze()
    low = df["Low"].squeeze()
    volume = df["Volume"].squeeze()

    price = float(close.iloc[-1])

    ema21 = close.ewm(span=21, adjust=False).mean().iloc[-1]
    dma50 = close.rolling(50).mean().iloc[-1]
    dma200 = close.rolling(200).mean().iloc[-1]

    avg_volume = volume.rolling(20).mean().iloc[-1]
    current_volume = volume.iloc[-1]

    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    ag = gain.ewm(alpha=1/14, min_periods=14).mean()
    al = loss.ewm(alpha=1/14, min_periods=14).mean()

    rs = ag / al.replace(0, np.nan)
    rsi = (100 - 100/(1+rs)).iloc[-1]

    previous = close.shift(1)

    tr = pd.concat([
        high-low,
        abs(high-previous),
        abs(low-previous)
    ], axis=1).max(axis=1)

    atr = tr.rolling(14).mean().iloc[-1]

    values = [price, ema21, dma50, dma200,
              avg_volume, current_volume, rsi, atr]

    if not np.isfinite(values).all() or atr <= 0:
        return None

    entry = price
    stop = entry - (1.5 * atr)
    risk = entry - stop

    target1 = entry + (2 * risk)
    target2 = entry + (3 * risk)

    if (price > ema21 and price > dma50
        and price > dma200 and dma50 > dma200
        and rsi > 50 and current_volume > avg_volume):

        signal = "BUY CANDIDATE"

    elif price > dma200 and dma50 > dma200 and rsi > 45:
        signal = "WATCH"

    else:
        signal = "AVOID"

    return {
        "શેર / Stock": symbol,
        "CMP": round(price, 2),
        "21 EMA": round(ema21, 2),
        "50 DMA": round(dma50, 2),
        "200 DMA": round(dma200, 2),
        "RSI": round(rsi, 2),
        "Volume": int(current_volume),
        "Average Volume": int(avg_volume),
        "Entry Reference": round(entry, 2),
        "Stop Loss": round(stop, 2),
        "Target 1": round(target1, 2),
        "Target 2": round(target2, 2),
        "Signal": signal,
        "Data Date": str(df.index[-1].date())
    }


if st.button("🔍 SCAN NIFTY 500", type="primary"):

    try:
        symbols = get_stocks()
        results = []

        progress = st.progress(0)
        status = st.empty()

        for i, symbol in enumerate(symbols):

            try:
                result = scan_stock(symbol)
                if result:
                    results.append(result)
            except Exception:
                pass

            progress.progress((i+1)/len(symbols))
            status.write(f"Scanning: {symbol} ({i+1}/{len(symbols)})")

        if results:

            df = pd.DataFrame(results)

            buy = df[df["Signal"] == "BUY CANDIDATE"]
            watch = df[df["Signal"] == "WATCH"]
            avoid = df[df["Signal"] == "AVOID"]

            st.success("Scanning Completed!")

            a, b, c = st.columns(3)
            a.metric("BUY CANDIDATES", len(buy))
            b.metric("WATCHLIST", len(watch))
            c.metric("AVOID", len(avoid))

            st.subheader("🟢 BUY CANDIDATES")
            st.dataframe(buy, use_container_width=True)

            st.subheader("🟡 WATCHLIST")
            st.dataframe(watch, use_container_width=True)

            st.subheader("🔴 AVOID")
            st.dataframe(avoid, use_container_width=True)

            st.download_button(
                "📥 DOWNLOAD FULL REPORT",
                df.to_csv(index=False).encode("utf-8-sig"),
                "ANAND_STOCK_SCANNER.csv",
                "text/csv"
            )

            st.caption(
                "Report generated: " +
                datetime.now().strftime("%d-%m-%Y %H:%M")
            )

        else:
            st.error("Market data unavailable. Please try again.")

    except Exception as e:
        st.error(f"Error: {e}")

st.divider()
st.caption("ANAND STOCK SCANNER PRO | Technical Screening Only")
