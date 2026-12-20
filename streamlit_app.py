import streamlit as st

st.set_page_config(
    page_title="ANAND STOCK SCANNER",
    page_icon="📈"
)

st.title("ANAND STOCK SCANNER PRO")

st.success("Dashboard Successfully Started!")

st.subheader("NIFTY 500 | SWING TRADING")

st.write("21 EMA")
st.write("50 DMA")
st.write("200 DMA")
st.write("RSI 14")
st.write("Volume Analysis")

if st.button("SCAN NIFTY 500"):
    st.info("Scanner is ready for data connection.")
