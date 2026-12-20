import streamlit as st
import yfinance as yf
import pandas as pd

st.set_page_config(page_title="ANAND STOCK SCANNER", layout="wide")

st.title("ANAND STOCK SCANNER PRO")
st.subheader("NIFTY 500 SWING TRADING")

symbol = st.text_input("NSE Stock Symbol", "RELIANCE")

if st.button("CHECK STOCK"):

    try:
        ticker = symbol.upper().strip() + ".NS"

        df = yf.download(
            ticker,
            period="1y",
            interval="1d",
            progress=False
        )

        if df.empty:
            st.error("Stock data not available")

        else:
            close = df["Close"]

            if isinstance(close, pd.DataFrame):
                close = close.iloc[:, 0]

            price = float(close.iloc[-1])

            ema21 = float(
                close.ewm(span=21, adjust=False).mean().iloc[-1]
            )

            dma50 = float(
                close.rolling(50).mean().iloc[-1]
            )

            dma200 = float(
                close.rolling(200).mean().iloc[-1]
            )

            st.metric("Latest Available Price", round(price, 2))
            st.metric("21 EMA", round(ema21, 2))
            st.metric("50 DMA", round(dma50, 2))
            st.metric("200 DMA", round(dma200, 2))

            if price > dma50 and price > dma200:
                st.success("UPTREND")
            else:
                st.warning("TREND NEEDS CAUTION")

            st.line_chart(close)

    except Exception as e:
        st.error(str(e))
