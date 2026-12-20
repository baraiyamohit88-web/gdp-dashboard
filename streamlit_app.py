import streamlit as st

st.set_page_config(page_title="ANAND STOCK SCANNER")

st.title("🤖 ANAND STOCK SCANNER PRO")

st.success("Dashboard Successfully Started!")

st.subheader("NIFTY 500 | Swing Trading")

st.write("21 EMA | 50 DMA | 200 DMA")

st.write("RSI 14 | Volume Analysis")

if st.button("SCAN NIFTY 500"):
    st.info("Scanner is ready. Data connection setup is next.")
