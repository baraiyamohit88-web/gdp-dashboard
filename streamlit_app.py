import streamlit as st
import pandas as pd

st.set_page_config(page_title="ANAND STOCK SCANNER")

st.title("ANAND STOCK SCANNER PRO")

st.subheader("NIFTY 500 STOCK LIST TEST")

url = "https://www.niftyindices.com/Index_Constituent/ind_nifty500list.csv"

if st.button("LOAD NIFTY 500 STOCKS"):

    try:
        df = pd.read_csv(url)

        df.columns = df.columns.str.strip()

        if "Symbol" in df.columns:
            st.success("NIFTY 500 LIST LOADED")

            st.write("Total Stocks:", len(df))

            st.dataframe(
                df[["Symbol", "Company Name"]],
                use_container_width=True
            )

        else:
            st.error("Symbol column not found")
            st.write("Available columns:", df.columns.tolist())

    except Exception as e:
        st.error(str(e))
