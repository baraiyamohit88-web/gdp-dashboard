# =========================================================
# ANAND STOCK SCANNER PRO V11.0
# SIMPLE PROFESSIONAL DASHBOARD
# ORIGINAL STRATEGY PRESERVED
# =========================================================

st.set_page_config(
    page_title="ANAND STOCK SCANNER PRO V11.0",
    page_icon="📈",
    layout="wide"
)

st.title("📈 ANAND STOCK SCANNER PRO V11.0")

st.caption(
    "SMART SWING SCANNER | ORIGINAL V9.1 STRATEGY"
)

# =========================================================
# CUSTOM CSS
# =========================================================

st.markdown("""
<style>

.metric-card {
    background-color: #14213d;
    padding: 18px;
    border-radius: 12px;
    color: white;
    text-align: center;
}

.metric-title {
    font-size: 14px;
    color: #d1d5db;
}

.metric-value {
    font-size: 28px;
    font-weight: bold;
}

div[data-testid="stMetric"] {
    background: #14213d;
    padding: 12px;
    border-radius: 10px;
}

.stTabs [data-baseweb="tab"] {
    font-size: 15px;
    font-weight: bold;
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    st.header("⚙️ SETTINGS")

    capital = st.number_input(
        "Capital (₹)",
        min_value=50000.0,
        value=500000.0,
        step=50000.0
    )

    max_risk_pct = st.slider(
        "Risk Per Trade (%)",
        0.25,
        3.0,
        1.0,
        0.25
    )

    st.divider()

    st.subheader("DISPLAY SETTINGS")

    show_advanced = st.checkbox(
        "Advanced Ranking",
        True
    )

    show_weekly = st.checkbox(
        "Weekly Trend",
        True
    )

    st.divider()

    st.caption(
        "ANAND STOCK SCANNER PRO V11.0"
    )


# =========================================================
# MAIN TABS
# =========================================================

tabs = st.tabs([
    "📊 DASHBOARD",
    "🟢 BUY STOCKS",
    "🏆 TOP 10",
    "💧 SMART SETUPS",
    "⭐ WATCHLIST",
    "📈 MARKET TREND",
    "📊 BACKTEST",
    "🏆 PERFORMANCE",
    "📅 HISTORY"
])


# =========================================================
# SCAN FUNCTION
# =========================================================

with tabs[0]:

    st.subheader("MARKET SCANNER")

    if st.button(
        "🚀 SCAN FULL NIFTY 500",
        type="primary",
        use_container_width=True
    ):

        try:

            with st.spinner(
                "Scanning NIFTY 500 stocks..."
            ):

                df, missing, total, retry_count = scan_market(
                    capital,
                    max_risk_pct
                )

            st.session_state["scanner_data"] = df

            st.session_state["missing_data"] = missing

            st.session_state["universe_total"] = total

            st.session_state["retry_count"] = retry_count

            save_history(df)

            st.success("Scan Completed Successfully!")

        except Exception as e:

            st.error(str(e))


    # =====================================================
    # DASHBOARD DATA
    # =====================================================

    if "scanner_data" in st.session_state:

        df = st.session_state["scanner_data"]

        if not df.empty:

            buy = df[
                df["Signal"].isin([
                    "BUY",
                    "STRONG BUY"
                ])
            ]

            strong_buy = df[
                df["Signal"] == "STRONG BUY"
            ]

            normal_buy = df[
                df["Signal"] == "BUY"
            ]

            watch = df[
                df["Signal"].isin([
                    "WATCH",
                    "BEAR TRAP WATCH",
                    "LIQUIDITY SWEEP",
                    "52W SWEEP TRAP"
                ])
            ]

            exits = df[
                df["Signal"] == "EXIT"
            ]

            sweeps = df[
                df["Liquidity Sweep"] == True
            ]

            springs = df[
                df["Wyckoff Spring"] == True
            ]

            new_buy = pd.DataFrame()

            # =============================================
            # NEW BUY DETECTION
            # =============================================

            if os.path.exists(HISTORY_FILE):

                try:

                    history = pd.read_csv(HISTORY_FILE)

                    if (
                        not history.empty
                        and "Signal" in history.columns
                    ):

                        previous = history[
                            history["Scan Date"]
                            == history["Scan Date"].max()
                        ]

                        previous_buy = set(
                            previous.loc[
                                previous["Signal"].isin([
                                    "BUY",
                                    "STRONG BUY"
                                ]),
                                "Stock"
                            ].astype(str)
                        )

                        new_buy = buy[
                            ~buy["Stock"].astype(str).isin(
                                previous_buy
                            )
                        ]

                except Exception:

                    pass


            # =============================================
            # MARKET SUMMARY
            # =============================================

            st.subheader("📊 MARKET SUMMARY")

            a, b, c, d, e = st.columns(5)

            a.metric(
                "TOTAL STOCKS",
                len(df)
            )

            b.metric(
                "STRONG BUY",
                len(strong_buy)
            )

            c.metric(
                "BUY",
                len(normal_buy)
            )

            d.metric(
                "WATCH",
                len(watch)
            )

            e.metric(
                "EXIT",
                len(exits)
            )

            st.divider()

            # =============================================
            # NEW SIGNAL SUMMARY
            # =============================================

            st.subheader("🆕 NEW BUY SIGNALS")

            st.metric(
                "NEW BUY STOCKS",
                len(new_buy)
            )

            render_df(new_buy)

            st.divider()

            # =============================================
            # TOP RANKING
            # =============================================

            st.subheader("🏆 TOP 10 STOCKS")

            render_df(
                df.sort_values(
                    "V10 Combined Score",
                    ascending=False
                ).head(10)
            )

            st.divider()

            # =============================================
            # BUY SUMMARY
            # =============================================

            st.subheader("🟢 BUY OPPORTUNITIES")

            render_df(
                buy.sort_values(
                    "Combined Score",
                    ascending=False
                )
            )

            st.divider()

            # =============================================
            # SMART SETUPS
            # =============================================

            st.subheader("💧 LIQUIDITY SWEEP")

            render_df(sweeps)

            st.subheader("🌱 WYCKOFF SPRING")

            render_df(springs)

            st.divider()

            # =============================================
            # WATCH
            # =============================================

            st.subheader("👀 WATCH STOCKS")

            render_df(watch)

            # =============================================
            # EXIT
            # =============================================

            st.subheader("🔴 EXIT ALERTS")

            render_df(exits)

            # =============================================
            # SCAN STATUS
            # =============================================

            st.divider()

            st.subheader("SCAN STATUS")

            a, b, c, d = st.columns(4)

            a.metric(
                "UNIVERSE",
                st.session_state["universe_total"]
            )

            b.metric(
                "ANALYSED",
                len(df)
            )

            c.metric(
                "MISSING",
                len(st.session_state["missing_data"])
            )

            d.metric(
                "RETRY SUCCESS",
                st.session_state["retry_count"]
            )

            # =============================================
            # DOWNLOAD
            # =============================================

            st.divider()

            st.download_button(
                "📥 DOWNLOAD FULL REPORT",

                df.to_csv(
                    index=False
                ).encode("utf-8-sig"),

                "ANAND_V11_FULL.csv",

                "text/csv",
                use_container_width=True
            )

        else:

            st.warning("No stock data available.")

    else:

        st.info(
            "Click SCAN FULL NIFTY 500 to start."
        )


# =========================================================
# BUY STOCKS TAB
# =========================================================

with tabs[1]:

    st.subheader("🟢 BUY STOCKS")

    if "scanner_data" in st.session_state:

        df = st.session_state["scanner_data"]

        buy = df[
            df["Signal"].isin([
                "BUY",
                "STRONG BUY"
            ])
        ]

        render_df(
            buy.sort_values(
                "V10 Combined Score",
                ascending=False
            )
        )

    else:

        st.info("Run scanner first.")


# =========================================================
# TOP 10 TAB
# =========================================================

with tabs[2]:

    st.subheader("🏆 TOP 10 SMART RANKING")

    if "scanner_data" in st.session_state:

        df = st.session_state["scanner_data"]

        top10 = df.sort_values(
            "V10 Combined Score",
            ascending=False
        ).head(10)

        render_df(top10)

    else:

        st.info("Run scanner first.")


# =========================================================
# SMART SETUPS
# =========================================================

with tabs[3]:

    st.subheader("💧 SMART SETUPS")

    if "scanner_data" in st.session_state:

        df = st.session_state["scanner_data"]

        setup_type = st.selectbox(
            "SELECT SETUP",
            [
                "ALL",
                "LIQUIDITY SWEEP",
                "WYCKOFF SPRING",
                "BEAR TRAP",
                "52W SWEEP"
            ]
        )

        if setup_type == "ALL":

            result = df[
                df["Liquidity Sweep"]
                | df["Wyckoff Spring"]
                | df["Bear Trap"]
                | df["52W Sweep Setup"]
            ]

        elif setup_type == "LIQUIDITY SWEEP":

            result = df[
                df["Liquidity Sweep"]
            ]

        elif setup_type == "WYCKOFF SPRING":

            result = df[
                df["Wyckoff Spring"]
            ]

        elif setup_type == "BEAR TRAP":

            result = df[
                df["Bear Trap"]
            ]

        else:

            result = df[
                df["52W Sweep Setup"]
            ]

        render_df(
            result.sort_values(
                "Liquidity Score",
                ascending=False
            )
        )

    else:

        st.info("Run scanner first.")


# =========================================================
# WATCHLIST
# =========================================================

WATCHLIST_FILE = "anand_watchlist.csv"

with tabs[4]:

    st.subheader("⭐ MY WATCHLIST")

    if os.path.exists(WATCHLIST_FILE):

        watchlist = pd.read_csv(WATCHLIST_FILE)

    else:

        watchlist = pd.DataFrame(
            columns=["Stock"]
        )

    stock_name = st.text_input(
        "Enter NSE Stock Symbol",
        placeholder="RELIANCE"
    ).strip().upper()

    if st.button("ADD TO WATCHLIST"):

        if stock_name:

            if stock_name not in watchlist["Stock"].astype(str).values:

                watchlist = pd.concat(
                    [
                        watchlist,
                        pd.DataFrame({
                            "Stock": [stock_name]
                        })
                    ],
                    ignore_index=True
                )

                watchlist.to_csv(
                    WATCHLIST_FILE,
                    index=False
                )

                st.success("Stock Added!")

                st.rerun()

            else:

                st.info("Stock already exists.")

    if not watchlist.empty:

        render_df(watchlist)

        remove_stock = st.selectbox(
            "REMOVE STOCK",
            ["SELECT"] + watchlist["Stock"].tolist()
        )

        if st.button("REMOVE FROM WATCHLIST"):

            if remove_stock != "SELECT":

                watchlist = watchlist[
                    watchlist["Stock"] != remove_stock
                ]

                watchlist.to_csv(
                    WATCHLIST_FILE,
                    index=False
                )

                st.rerun()

    else:

        st.info("Your watchlist is empty.")


# =========================================================
# MARKET TREND
# =========================================================

with tabs[5]:

    st.subheader("📈 MARKET TREND")

    @st.cache_data(ttl=900)
    def get_market_trend(symbol):

        data = yf.download(
            symbol,
            period="1y",
            interval="1d",
            auto_adjust=True,
            progress=False
        )

        if data.empty:

            return None

        if isinstance(data.columns, pd.MultiIndex):

            data.columns = data.columns.get_level_values(0)

        close = data["Close"].dropna()

        if len(close) < 200:

            return None

        dma50 = close.rolling(50).mean()

        dma200 = close.rolling(200).mean()

        price = float(close.iloc[-1])

        bullish = bool(
            price > dma50.iloc[-1]
            and dma50.iloc[-1] > dma200.iloc[-1]
        )

        return {
            "Index": symbol,
            "Price": round(price, 2),
            "50 DMA": round(float(dma50.iloc[-1]), 2),
            "200 DMA": round(float(dma200.iloc[-1]), 2),
            "Trend": "BULLISH" if bullish else "BEARISH"
        }

    if st.button("REFRESH MARKET TREND"):

        nifty = get_market_trend("^NSEI")

        banknifty = get_market_trend("^NSEBANK")

        market_data = [
            x for x in [nifty, banknifty]
            if x is not None
        ]

        if market_data:

            render_df(
                pd.DataFrame(market_data)
            )

        else:

            st.warning("Market data unavailable.")

    else:

        st.info(
            "Click REFRESH MARKET TREND to check NIFTY and BANK NIFTY."
        )


# =========================================================
# BACKTEST
# =========================================================

with tabs[6]:

    st.subheader("📊 ORIGINAL STRATEGY BACKTEST")

    test_stock = st.text_input(
        "NSE STOCK SYMBOL",
        "RELIANCE",
        key="v11_backtest_stock"
    ).strip().upper()

    horizon = st.selectbox(
        "HOLDING PERIOD",
        [5, 10, 20, 30],
        index=1,
        key="v11_horizon"
    )

    if st.button("RUN BACKTEST"):

        try:

            ticker = (
                test_stock
                if test_stock.endswith(".NS")
                else test_stock + ".NS"
            )

            with st.spinner("Running Backtest..."):

                historical_data = yf.download(
                    ticker,
                    period="5y",
                    interval="1d",
                    auto_adjust=True,
                    progress=False,
                    threads=False
                )

                trades = backtest_original_strategy(
                    historical_data,
                    horizon
                )

            if trades is not None:

                performance = calculate_performance(
                    trades
                )

                st.session_state["backtest_trades"] = trades

                st.session_state["backtest_performance"] = performance

                st.success("Backtest Completed!")

            else:

                st.warning("No valid trades found.")

        except Exception as e:

            st.error(str(e))

    if "backtest_trades" in st.session_state:

        render_df(
            st.session_state["backtest_trades"]
        )

        st.download_button(
            "DOWNLOAD BACKTEST",

            st.session_state["backtest_trades"].to_csv(
                index=False
            ).encode("utf-8-sig"),

            "ANAND_V11_BACKTEST.csv"
        )


# =========================================================
# PERFORMANCE
# =========================================================

with tabs[7]:

    st.subheader("🏆 STRATEGY PERFORMANCE")

    if "backtest_performance" in st.session_state:

        performance = st.session_state[
            "backtest_performance"
        ]

        if performance:

            a, b, c, d = st.columns(4)

            a.metric(
                "TOTAL TRADES",
                performance["Total Trades"]
            )

            b.metric(
                "WIN RATE",
                f'{performance["Win Rate %"]}%'
            )

            c.metric(
                "PROFIT FACTOR",
                performance["Profit Factor"]
            )

            d.metric(
                "MAX DRAWDOWN",
                f'{performance["Maximum Drawdown %"]}%'
            )

            render_df(
                pd.DataFrame(
                    list(performance.items()),
                    columns=["Metric", "Value"]
                )
            )

        else:

            st.warning("Insufficient performance data.")

    else:

        st.info("Run a backtest first.")


# =========================================================
# HISTORY
# =========================================================

with tabs[8]:

    st.subheader("📅 SCAN HISTORY")

    if os.path.exists(HISTORY_FILE):

        try:

            history = pd.read_csv(
                HISTORY_FILE
            )

            render_df(
                history.tail(200)
            )

            st.download_button(
                "DOWNLOAD HISTORY",

                history.to_csv(
                    index=False
                ).encode("utf-8-sig"),

                "ANAND_V11_HISTORY.csv"
            )

        except Exception:

            st.warning("History unavailable.")

    else:

        st.info("History will appear after first scan.")


# =========================================================
# FOOTER
# =========================================================

st.divider()

st.caption(
    "ANAND STOCK SCANNER PRO V11.0 | "
    "ORIGINAL STRATEGY PRESERVED"
)

st.warning(
    "Technical screening only. "
    "Signals are not guaranteed profitable. "
    "Backtest results exclude transaction costs, "
    "taxes and slippage unless separately modelled."
)
