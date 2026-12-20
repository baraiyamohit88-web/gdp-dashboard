import streamlit as st
import yfinance as yf

st.set_page_config(layout="wide")

st.title("ANAND STOCK SCANNER PRO")

st.success("Dashboard Ready")

if st.button("TEST YAHOO FINANCE"):

    with st.spinner("Loading stock data..."):

        try:
            data = yf.download(
                ["RELIANCE.NS", "TCS.NS", "INFY.NS"],
                period="6mo",
                interval="1d",
                progress=False,
                threads=False
            )

            if data.empty:
                st.error("Data not available")

            else:
                st.success("Data Loaded Successfully")

                st.dataframe(data.tail(5))

        except Exception as e:
            st.error(str(e))
