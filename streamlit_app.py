import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
import time
import os
from datetime import datetime
from io import StringIO

st.set_page_config(
    page_title="ANAND STOCK SCANNER V8.2",
    page_icon="📈",
    layout="wide"
)

st.title("ANAND STOCK SCANNER PRO V8.2")
st.subheader("NIFTY 500 SMART SWING SCANNER")

st.info(
    "SMART RANKING | TOP 10 | BREAKOUT | EXIT ALERT"
)

HISTORY_FILE = "scan_history.csv"


# ==================================
# STOCK LIST
# ==================================

@st.cache_data(ttl=86400)
def get_stocks():

    urls = [
        "https://archives.nseindia.com/content/indices/ind_nifty500list.csv",
        "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv"
    ]

    for url in urls:

        try:

            response = requests.get(
                url,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=25
            )

            response.raise_for_status()

            df = pd.read_csv(
                StringIO(
                    response.content.decode(
                        "utf-8-sig",
                        errors="replace"
                    )
                ),
                engine="python",
                on_bad_lines="skip"
            )

            df.columns = df.columns.str.strip()

            if "Symbol" not in df.columns:
                continue

            symbols = (
                df["Symbol"]
                .dropna()
                .astype(str)
                .str.strip()
                .drop_duplicates()
            )

            if len(symbols) >= 400:

                return [
                    s + ".NS"
                    for s in symbols
                ]

        except Exception:
            continue

    raise ValueError("NIFTY 500 list unavailable")


# ==================================
# RSI
# ==================================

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


# ==================================
# DATA EXTRACTION
# ==================================

def extract_data(downloaded, symbol):

    if downloaded is None or downloaded.empty:
        return None

    if not isinstance(
        downloaded.columns,
        pd.MultiIndex
    ):
        return downloaded.copy()

    for level in range(
        downloaded.columns.nlevels
    ):

        if symbol in downloaded.columns.get_level_values(level):

            try:

                result = downloaded.xs(
                    symbol,
                    axis=1,
                    level=level
                )

                if isinstance(
                    result.columns,
                    pd.MultiIndex
                ):

                    result.columns = (
                        result.columns.get_level_values(-1)
                    )

                return result

            except Exception:
                pass

    return None


# ==================================
# ANALYSIS
# ==================================

def analyse(symbol, data):

    try:

        if data is None or data.empty:
            return None

        required = [
            "Close",
            "High",
            "Low",
            "Volume"
        ]

        if not all(
            c in data.columns
            for c in required
        ):
            return None

        data = data.dropna(
            subset=["Close", "High", "Low"]
        )

        if len(data) < 252:
            return None

        close = data["Close"].astype(float)

        high = data["High"].astype(float)

        low = data["Low"].astype(float)

        volume = (
            data["Volume"]
            .fillna(0)
            .astype(float)
        )

        price = float(close.iloc[-1])

        ema21 = close.ewm(
            span=21,
            adjust=False
        ).mean()

        ema50 = close.ewm(
            span=50,
            adjust=False
        ).mean()

        dma50 = close.rolling(50).mean()

        dma200 = close.rolling(200).mean()

        rsi = float(
            calculate_rsi(close).iloc[-1]
        )

        avg_volume = volume.rolling(20).mean().iloc[-1]

        volume_ratio = (
            float(volume.iloc[-1] / avg_volume)
            if avg_volume > 0 else 0
        )

        previous_high = float(
            high.iloc[-253:-1].max()
        )

        high52 = float(
            high.tail(252).max()
        )

        e21 = float(ema21.iloc[-1])

        e50 = float(ema50.iloc[-1])

        d50 = float(dma50.iloc[-1])

        d200 = float(dma200.iloc[-1])

        # =================================
        # SMART RANKING
        # =================================

        trend_score = 0

        if price > d200:
            trend_score += 15

        if d50 > d200:
            trend_score += 15

        rsi_score = 0

        if 50 <= rsi <= 65:
            rsi_score = 20

        elif 45 <= rsi < 50 or 65 < rsi <= 70:
            rsi_score = 12

        elif 40 <= rsi < 45:
            rsi_score = 5

        volume_score = 0

        if volume_ratio >= 2:
            volume_score = 20

        elif volume_ratio >= 1.5:
            volume_score = 15

        elif volume_ratio >= 1.2:
            volume_score = 10

        elif volume_ratio >= 1:
            volume_score = 5

        breakout = (
            price > previous_high
            and volume_ratio >= 1.2
        )

        breakout_score = 20 if breakout else 0

        ema_score = 0

        if price > e21:
            ema_score += 5

        if price > e50:
            ema_score += 5

        total_score = (
            trend_score
            + rsi_score
            + volume_score
            + breakout_score
            + ema_score
        )

        # =================================
        # SIGNAL
        # =================================

        exit_alert = price < e50

        trend = (
            price > d50
            and price > d200
            and d50 > d200
        )

        buy = (
            trend
            and price > e21
            and price > e50
            and 50 <= rsi <= 70
            and volume_ratio >= 1.2
        )

        if exit_alert:

            signal = "EXIT"

        elif buy and breakout:

            signal = "BUY + BREAKOUT"

        elif buy:

            signal = "BUY"

        elif breakout:

            signal = "BREAKOUT"

        elif trend:

            signal = "WATCH"

        else:

            signal = "AVOID"

        # =================================
        # PRICE REFERENCES
        # =================================

        entry = price

        recent_low = float(
            low.tail(20).min()
        )

        stop = min(
            e50,
            entry * 0.95
        )

        stop = max(
            stop,
            recent_low
        )

        risk = entry - stop

        if risk <= 0:
            return None

        target1 = entry + risk * 2

        target2 = entry + risk * 3

        return {

            "Stock": symbol.replace(".NS", ""),

            "Price": round(price, 2),

            "Entry": round(entry, 2),

            "Stop Loss": round(stop, 2),

            "Target 1": round(target1, 2),

            "Target 2": round(target2, 2),

            "21 EMA": round(e21, 2),

            "50 EMA": round(e50, 2),

            "50 DMA": round(d50, 2),

            "200 DMA": round(d200, 2),

            "RSI": round(rsi, 2),

            "Volume Ratio": round(volume_ratio, 2),

            "52W High": round(high52, 2),

            "Trend Score": trend_score,

            "RSI Score": rsi_score,

            "Volume Score": volume_score,

            "Breakout Score": breakout_score,

            "EMA Score": ema_score,

            "Smart Score": total_score,

            "Signal": signal

        }

    except Exception:
        return None


# ==================================
# LIQUIDITY SWEEP / BEAR TRAP
# ==================================

def analyse_liquidity_sweep(
    symbol,
    data,
    lookback_high=20,
    near_52w_pct=0.05
):

    try:

        if data is None or data.empty:
            return None

        required = [
            "Close",
            "High",
            "Low",
            "Volume"
        ]

        if not all(c in data.columns for c in required):
            return None

        data = data.dropna(
            subset=["Close", "High", "Low"]
        )

        if len(data) < 252:
            return None

        close = data["Close"].astype(float)

        high = data["High"].astype(float)

        low = data["Low"].astype(float)

        volume = data["Volume"].fillna(0).astype(float)

        price = float(close.iloc[-1])

        prev_close = float(close.iloc[-2])

        high_recent = float(
            high.tail(lookback_high).max()
        )

        high52 = float(
            high.tail(252).max()
        )

        avg_volume = volume.rolling(20).mean().iloc[-1]

        volume_ratio = (
            float(volume.iloc[-1] / avg_volume)
            if avg_volume > 0 else 0.0
        )

        failed_breakout = (
            high_recent >= high52 * (1 - near_52w_pct)
            and price < high_recent
        )

        ema20 = float(
            close.ewm(
                span=20,
                adjust=False
            ).mean().iloc[-1]
        )

        shakeout_dip = (
            price < prev_close
        ) or (
            price < ema20
        )

        candle_range = max(
            float(high.iloc[-1] - low.iloc[-1]),
            1e-9
        )

        lower_wick = max(
            0.0,
            min(price, prev_close) - float(low.iloc[-1])
        )

        wick_ratio = lower_wick / candle_range

        dist_52w_pct = (
            ((high52 - price) / high52) * 100
            if high52 > 0 else 999.0
        )

        near_52w = (
            dist_52w_pct <= (near_52w_pct * 100)
        )

        support_1 = round(
            float(low.tail(10).min()),
            2
        )

        support_2 = round(
            float(low.tail(30).min()),
            2
        )

        reclaim_level = round(
            high_recent,
            2
        )

        projected_target = round(
            reclaim_level * 1.075,
            2
        )

        score = 0

        if failed_breakout:
            score += 35

        if shakeout_dip:
            score += 25

        if near_52w:
            score += 20

        if volume_ratio >= 1.2:
            score += 10

        if wick_ratio >= 0.35:
            score += 10

        if score == 0:
            return None

        if price > reclaim_level:

            setup_status = "Reclaimed Breakout"

        elif failed_breakout and shakeout_dip:

            setup_status = "Bear Trap / Sweep"

        else:

            setup_status = "Watch Shakeout"

        return {

            "Stock": symbol.replace(".NS", ""),

            "Setup": setup_status,

            "Price": round(price, 2),

            "Support 1": support_1,

            "Support 2": support_2,

            "Reclaim Level": reclaim_level,

            "Target (~7.5%)": projected_target,

            "52W High": round(high52, 2),

            "Dist 52W %": round(dist_52w_pct, 2),

            "Volume Ratio": round(volume_ratio, 2),

            "Sweep Score": score

        }

    except Exception:
        return None


# ==================================
# SCAN WITH RETRY
# ==================================

def scan_market():

    stocks = get_stocks()

    results = []

    raw_data_map = {}

    missing = []

    total = len(stocks)

    progress = st.progress(0)

    status = st.empty()

    batch_size = 10

    for start in range(
        0,
        total,
        batch_size
    ):

        batch = stocks[
            start:start + batch_size
        ]

        downloaded = None

        try:

            downloaded = yf.download(
                batch,
                period="2y",
                interval="1d",
                group_by="ticker",
                auto_adjust=True,
                threads=False,
                progress=False,
                timeout=30
            )

        except Exception:
            pass

        for symbol in batch:

            stock_data = extract_data(
                downloaded,
                symbol
            )

            result = (
                analyse(symbol, stock_data)
                if stock_data is not None
                else None
            )

            if result:

                results.append(result)

                raw_data_map[symbol] = stock_data

            else:

                missing.append(symbol)

        completed = min(
            start + batch_size,
            total
        )

        progress.progress(
            completed / total
        )

        status.write(
            f"Scanning {completed}/{total} | "
            f"Analysed {len(results)}"
        )

        time.sleep(0.3)

    # =================================
    # RETRY MISSING STOCKS
    # =================================

    retry_success = []

    if missing:

        status.write(
            f"Retrying {len(missing)} missing stocks..."
        )

        for index, symbol in enumerate(missing):

            try:

                data = yf.download(
                    symbol,
                    period="2y",
                    interval="1d",
                    auto_adjust=True,
                    progress=False,
                    threads=False,
                    timeout=25
                )

                if not data.empty:

                    result = analyse(
                        symbol,
                        data
                    )

                    if result:

                        results.append(result)

                        raw_data_map[symbol] = data

                        retry_success.append(symbol)

            except Exception:
                pass

            time.sleep(0.5)

    missing = [
        s for s in missing
        if s not in retry_success
    ]

    progress.empty()

    status.empty()

    return (
        pd.DataFrame(results),
        pd.DataFrame({
            "Missing Stock": missing
        }),
        total,
        len(retry_success),
        raw_data_map
    )


# ==================================
# HISTORY
# ==================================

def save_history(df):

    if df.empty:
        return

    history = df.copy()

    history["Scan Date"] = datetime.now().strftime(
        "%Y-%m-%d %H:%M"
    )

    if os.path.exists(HISTORY_FILE):

        old = pd.read_csv(HISTORY_FILE)

        history = pd.concat(
            [old, history],
            ignore_index=True
        )

    history.to_csv(
        HISTORY_FILE,
        index=False
    )


# ==================================
# TABS
# ==================================

tab_original, tab_sweep = st.tabs([
    "📊 Original V8.2 Scanner",
    "🪤 Liquidity Sweep (Top 10)"
])


with tab_original:

    # ==================================
    # DASHBOARD
    # ==================================

    if st.button(
        "SCAN FULL NIFTY 500",
        type="primary",
        use_container_width=True
    ):

        try:

            with st.spinner(
                "Scanning NIFTY 500..."
            ):

                (
                    df,
                    missing,
                    total,
                    retry_count,
                    raw_data_map
                ) = scan_market()

            st.session_state["scanner_data"] = df

            st.session_state["missing_data"] = missing

            st.session_state["universe_total"] = total

            st.session_state["retry_count"] = retry_count

            st.session_state["raw_data_map"] = raw_data_map

            save_history(df)

            st.success(
                "Scan completed successfully!"
            )

        except Exception as e:

            st.error(str(e))

    # ==================================
    # DISPLAY RESULTS
    # ==================================

    if "scanner_data" in st.session_state:

        df = st.session_state["scanner_data"]

        missing = st.session_state["missing_data"]

        total = st.session_state["universe_total"]

        retry_count = st.session_state["retry_count"]

        if not df.empty:

            buy = df[
                df["Signal"].isin([
                    "BUY",
                    "BUY + BREAKOUT"
                ])
            ]

            breakout = df[
                df["Signal"].isin([
                    "BREAKOUT",
                    "BUY + BREAKOUT"
                ])
            ]

            watch = df[
                df["Signal"] == "WATCH"
            ]

            exits = df[
                df["Signal"] == "EXIT"
            ]

            avoid = df[
                df["Signal"] == "AVOID"
            ]

            # ==================================
            # TOP 10 SMART RANKING - FIXED
            # ==================================

            top10 = (
                df.sort_values(
                    ["Smart Score", "Volume Ratio"],
                    ascending=[False, False]
                )
                .head(10)
                .reset_index(drop=True)
            )

            # ==================================
            # MARKET SUMMARY
            # ==================================

            st.subheader("MARKET SUMMARY")

            a, b, c, d = st.columns(4)

            a.metric("BUY", len(buy))

            b.metric("BREAKOUT", len(breakout))

            c.metric("WATCH", len(watch))

            d.metric("EXIT", len(exits))

            # ==================================
            # SCAN STATUS
            # ==================================

            st.subheader("SCAN STATUS")

            x, y, z, w = st.columns(4)

            x.metric("UNIVERSE", total)

            y.metric("ANALYSED", len(df))

            z.metric("MISSING", len(missing))

            w.metric("RETRY SUCCESS", retry_count)

            # ==================================
            # TOP 10 SMART RANKING
            # ==================================

            st.subheader(
                "🏆 TOP 10 SMART RANKING"
            )

            st.dataframe(
                top10,
                use_container_width=True,
                hide_index=True
            )

            # ==================================
            # BUY STOCKS
            # ==================================

            st.subheader("🟢 BUY STOCKS")

            st.dataframe(
                buy,
                use_container_width=True,
                hide_index=True
            )

            # ==================================
            # BREAKOUT STOCKS
            # ==================================

            st.subheader("🔵 BREAKOUT STOCKS")

            st.dataframe(
                breakout,
                use_container_width=True,
                hide_index=True
            )

            # ==================================
            # EXIT ALERT
            # ==================================

            st.subheader("🔴 50 EMA EXIT ALERT")

            st.dataframe(
                exits,
                use_container_width=True,
                hide_index=True
            )

            # ==================================
            # WATCH STOCKS
            # ==================================

            st.subheader("🟡 WATCH STOCKS")

            st.dataframe(
                watch,
                use_container_width=True,
                hide_index=True
            )

            # ==================================
            # AVOID STOCKS
            # ==================================

            st.subheader("⚪ AVOID STOCKS")

            st.dataframe(
                avoid,
                use_container_width=True,
                hide_index=True
            )

            # ==================================
            # MISSING STOCKS
            # ==================================

            st.subheader("MISSING STOCKS")

            st.dataframe(
                missing,
                use_container_width=True,
                hide_index=True
            )

            # ==================================
            # DOWNLOAD REPORTS
            # ==================================

            st.download_button(
                "DOWNLOAD FULL REPORT",
                df.to_csv(
                    index=False
                ).encode("utf-8-sig"),
                "ANAND_V82_FULL.csv",
                "text/csv"
            )

            st.download_button(
                "DOWNLOAD TOP 10",
                top10.to_csv(
                    index=False
                ).encode("utf-8-sig"),
                "ANAND_V82_TOP10.csv",
                "text/csv"
            )

            st.download_button(
                "DOWNLOAD MISSING",
                missing.to_csv(
                    index=False
                ).encode("utf-8-sig"),
                "ANAND_V82_MISSING.csv",
                "text/csv"
            )

        else:

            st.error("No valid stock data found.")

    # ==================================
    # DAILY HISTORY
    # ==================================

    st.divider()

    st.subheader("📅 DAILY SCAN HISTORY")

    if os.path.exists(HISTORY_FILE):

        try:

            history = pd.read_csv(HISTORY_FILE)

            st.dataframe(
                history.tail(100),
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "DOWNLOAD HISTORY",
                history.to_csv(
                    index=False
                ).encode("utf-8-sig"),
                "ANAND_SCAN_HISTORY.csv",
                "text/csv"
            )

        except Exception:

            st.warning(
                "History file could not be read."
            )

    else:

        st.info(
            "Scan history will appear after the first scan."
        )


# ==================================
# LIQUIDITY SWEEP TAB
# ==================================

with tab_sweep:

    st.subheader(
        "🪤 LIQUIDITY SWEEP / BEAR TRAP — TOP 10"
    )

    st.caption(
        "52W High ની નજીક failed breakout / pullback પછી reclaim થતા સ્ટોક્સ (જૂના સ્કેન ડેટા પર આધારિત)."
    )

    c1, c2 = st.columns(2)

    lookback_high = c1.slider(
        "Swing High Lookback (days)",
        10,
        60,
        20,
        5
    )

    near_52w_pct = c2.slider(
        "52W High Proximity (%)",
        1,
        20,
        5,
        1
    ) / 100.0

    raw_map = st.session_state.get(
        "raw_data_map",
        {}
    )

    if not raw_map:

        st.info(
            "પહેલા 'Original V8.2 Scanner' ટેબમાં SCAN FULL NIFTY 500 ચલાવો; ત્યારબાદ અહીં Top 10 Liquidity Sweep સ્ટોક્સ દેખાશે."
        )

    else:

        sweep_rows = []

        for sym, sym_df in raw_map.items():

            row = analyse_liquidity_sweep(
                sym,
                sym_df,
                lookback_high=lookback_high,
                near_52w_pct=near_52w_pct
            )

            if row:

                sweep_rows.append(row)

        if sweep_rows:

            sweep_df = (
                pd.DataFrame(sweep_rows)
                .sort_values(
                    [
                        "Sweep Score",
                        "Volume Ratio"
                    ],
                    ascending=[False, False]
                )
                .head(10)
                .reset_index(drop=True)
            )

            st.dataframe(
                sweep_df,
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "DOWNLOAD TOP 10 LIQUIDITY SWEEP",
                sweep_df.to_csv(
                    index=False
                ).encode("utf-8-sig"),
                "ANAND_V82_LIQUIDITY_SWEEP_TOP10.csv",
                "text/csv"
            )

        else:

            st.warning(
                "હાલના filters મુજબ કોઈ Liquidity Sweep candidate મળ્યો નથી."
            )


# ==================================
# FOOTER
# ==================================

st.caption(
    "ANAND STOCK SCANNER PRO V8.2 | "
    "Technical Screening Only"
)
