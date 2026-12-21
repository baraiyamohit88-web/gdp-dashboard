import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
import time
import os
from datetime import datetime
from io import StringIO

# ==========================================
# CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="ANAND STOCK SCANNER V9.0",
    page_icon="📈",
    layout="wide"
)

st.title("ANAND STOCK SCANNER PRO V9.0")
st.subheader("NIFTY 500 SMART SWING + LIQUIDITY SWEEP SCANNER")

st.info(
    "SMART RANKING | WYCKOFF SPRING | "
    "BEAR TRAP | BREAKOUT | EXIT ALERT"
)

HISTORY_FILE = "scan_history_v9.csv"


# ==========================================
# STOCK LIST
# ==========================================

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
                )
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
                return [s + ".NS" for s in symbols]

        except Exception:
            continue

    raise ValueError("NIFTY 500 list unavailable")


# ==========================================
# RSI
# ==========================================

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


# ==========================================
# DATA EXTRACTION
# ==========================================

def extract_data(downloaded, symbol):

    if downloaded is None or downloaded.empty:
        return None

    if not isinstance(downloaded.columns, pd.MultiIndex):
        return downloaded.copy()

    for level in range(downloaded.columns.nlevels):

        if symbol in downloaded.columns.get_level_values(level):

            try:

                result = downloaded.xs(
                    symbol,
                    axis=1,
                    level=level
                )

                if isinstance(result.columns, pd.MultiIndex):
                    result.columns = result.columns.get_level_values(-1)

                return result

            except Exception:
                pass

    return None


# ==========================================
# ANALYSIS ENGINE
# ==========================================

def analyse(symbol, data):

    try:

        if data is None or data.empty:
            return None

        required = ["Close", "High", "Low", "Volume", "Open"]

        if not all(c in data.columns for c in required):
            return None

        data = data.dropna(
            subset=["Close", "High", "Low", "Open"]
        )

        if len(data) < 252:
            return None

        close = data["Close"].astype(float)
        high = data["High"].astype(float)
        low = data["Low"].astype(float)
        open_price = data["Open"].astype(float)
        volume = data["Volume"].fillna(0).astype(float)

        price = float(close.iloc[-1])

        # ==================================
        # INDICATORS
        # ==================================

        ema21 = close.ewm(span=21, adjust=False).mean()
        ema50 = close.ewm(span=50, adjust=False).mean()

        dma50 = close.rolling(50).mean()
        dma200 = close.rolling(200).mean()

        rsi_series = calculate_rsi(close)
        rsi = float(rsi_series.iloc[-1])

        avg_volume = volume.rolling(20).mean()

        current_avg_volume = float(avg_volume.iloc[-1])

        volume_ratio = (
            float(volume.iloc[-1] / current_avg_volume)
            if current_avg_volume > 0 else 0
        )

        e21 = float(ema21.iloc[-1])
        e50 = float(ema50.iloc[-1])
        d50 = float(dma50.iloc[-1])
        d200 = float(dma200.iloc[-1])

        high52 = float(high.tail(252).max())

        previous_high = float(high.iloc[-253:-1].max())

        recent_low = float(low.tail(20).min())

        # ==================================
        # OLD STRATEGY: SMART RANKING
        # ==================================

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

        old_score = (
            trend_score
            + rsi_score
            + volume_score
            + breakout_score
            + ema_score
        )

        trend = (
            price > d50
            and price > d200
            and d50 > d200
        )

        old_buy = (
            trend
            and price > e21
            and price > e50
            and 50 <= rsi <= 70
            and volume_ratio >= 1.2
        )

        exit_alert = price < e50

        # ==================================
        # NEW STRATEGY: LIQUIDITY SWEEP
        # ==================================

        support = float(low.iloc[-21:-1].min())

        resistance = float(high.iloc[-21:-1].max())

        previous_support = float(
            low.iloc[-22:-2].min()
        )

        # Historical sweep candidate:
        # Price penetrates support and closes back above it.

        liquidity_sweep = (
            low.iloc[-1] < support
            and price > support
        )

        # Recent 5-day reclaim event

        recent_sweep = False

        for i in range(-5, 0):

            reference_support = float(
                low.iloc[i-20:i].min()
            )

            if (
                low.iloc[i] < reference_support
                and close.iloc[i] > reference_support
            ):
                recent_sweep = True
                break

        # Bear trap / failed breakdown

        bear_trap = (
            recent_sweep
            and price > support
            and price > e21
        )

        # Wyckoff Spring candidate

        spring = (
            liquidity_sweep
            and price > open_price.iloc[-1]
            and volume_ratio >= 1.2
        )

        # Support reclaim

        reclaim = (
            price > support
            and price > e21
            and price > open_price.iloc[-1]
        )

        # ==================================
        # VOLUME ANALYSIS
        # ==================================

        up_volume = volume[
            close > open_price
        ].tail(20).mean()

        down_volume = volume[
            close < open_price
        ].tail(20).mean()

        if pd.isna(up_volume):
            up_volume = 0

        if pd.isna(down_volume):
            down_volume = 0

        accumulation = (
            up_volume > down_volume
            and price >= support
        )

        distribution = (
            down_volume > up_volume
            and price < e21
        )

        volume_confirmation = (
            volume_ratio >= 1.5
        )

        # ==================================
        # LIQUIDITY SCORE
        # ==================================

        liquidity_score = 0

        if liquidity_sweep:
            liquidity_score += 30

        if bear_trap:
            liquidity_score += 20

        if spring:
            liquidity_score += 20

        if reclaim:
            liquidity_score += 15

        if accumulation:
            liquidity_score += 10

        if volume_confirmation:
            liquidity_score += 5

        liquidity_score = min(
            liquidity_score,
            100
        )

        # ==================================
        # COMBINED SCORE
        # ==================================

        combined_score = (
            old_score * 0.60
            + liquidity_score * 0.40
        )

        # ==================================
        # SIGNALS
        # ==================================

        if exit_alert:

            signal = "EXIT"

        elif old_buy and breakout:

            signal = "STRONG BUY"

        elif old_buy:

            signal = "BUY"

        elif spring:

            signal = "WYCKOFF SPRING"

        elif bear_trap:

            signal = "BEAR TRAP WATCH"

        elif liquidity_sweep:

            signal = "LIQUIDITY SWEEP"

        elif breakout:

            signal = "BREAKOUT"

        elif trend:

            signal = "WATCH"

        else:

            signal = "AVOID"

        # ==================================
        # RISK MANAGEMENT
        # ==================================

        entry = price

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

        # ==================================
        # RETURN DATA
        # ==================================

        return {

            "Stock": symbol.replace(".NS", ""),

            "Price": round(price, 2),

            "Entry": round(entry, 2),

            "Stop Loss": round(stop, 2),

            "Target 1": round(target1, 2),

            "Target 2": round(target2, 2),

            "Support": round(support, 2),

            "Resistance": round(resistance, 2),

            "52W High": round(high52, 2),

            "Distance From 52W High %": round(
                (price / high52 - 1) * 100,
                2
            ),

            "21 EMA": round(e21, 2),

            "50 EMA": round(e50, 2),

            "50 DMA": round(d50, 2),

            "200 DMA": round(d200, 2),

            "RSI": round(rsi, 2),

            "Volume Ratio": round(volume_ratio, 2),

            "Up Volume": round(float(up_volume), 0),

            "Down Volume": round(float(down_volume), 0),

            "Trend Score": trend_score,

            "RSI Score": rsi_score,

            "Volume Score": volume_score,

            "Breakout Score": breakout_score,

            "Old Strategy Score": old_score,

            "Liquidity Score": liquidity_score,

            "Combined Score": round(combined_score, 2),

            "Liquidity Sweep": liquidity_sweep,

            "Bear Trap": bear_trap,

            "Wyckoff Spring": spring,

            "Support Reclaim": reclaim,

            "Accumulation": accumulation,

            "Distribution Alert": distribution,

            "Breakout Confirmation": breakout,

            "Signal": signal

        }

    except Exception:
        return None


# ==========================================
# MARKET SCANNER
# ==========================================

def scan_market():

    stocks = get_stocks()

    results = []
    missing = []

    total = len(stocks)

    progress = st.progress(0)
    status = st.empty()

    batch_size = 10

    for start in range(0, total, batch_size):

        batch = stocks[start:start + batch_size]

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
            else:
                missing.append(symbol)

        completed = min(start + batch_size, total)

        progress.progress(completed / total)

        status.write(
            f"Scanning {completed}/{total} | "
            f"Analysed {len(results)}"
        )

        time.sleep(0.3)

    # ==================================
    # RETRY
    # ==================================

    retry_success = []

    if missing:

        status.write(
            f"Retrying {len(missing)} missing stocks..."
        )

        for symbol in missing:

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

                    result = analyse(symbol, data)

                    if result:

                        results.append(result)
                        retry_success.append(symbol)

            except Exception:
                pass

            time.sleep(0.3)

    missing = [
        s for s in missing
        if s not in retry_success
    ]

    progress.empty()
    status.empty()

    return (
        pd.DataFrame(results),
        pd.DataFrame({"Missing Stock": missing}),
        total,
        len(retry_success)
    )


# ==========================================
# HISTORY
# ==========================================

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


# ==========================================
# DASHBOARD
# ==========================================

if st.button(
    "SCAN FULL NIFTY 500",
    type="primary",
    use_container_width=True
):

    try:

        with st.spinner("Scanning NIFTY 500..."):

            df, missing, total, retry_count = scan_market()

        st.session_state["scanner_data"] = df
        st.session_state["missing_data"] = missing
        st.session_state["universe_total"] = total
        st.session_state["retry_count"] = retry_count

        save_history(df)

        st.success("Scan completed successfully!")

    except Exception as e:

        st.error(str(e))


# ==========================================
# DISPLAY
# ==========================================

if "scanner_data" in st.session_state:

    df = st.session_state["scanner_data"]

    missing = st.session_state["missing_data"]

    total = st.session_state["universe_total"]

    retry_count = st.session_state["retry_count"]

    if not df.empty:

        buy = df[
            df["Signal"].isin(["BUY", "STRONG BUY"])
        ]

        breakout = df[
            df["Breakout Confirmation"]
        ]

        liquidity = df[
            df["Liquidity Sweep"]
        ]

        spring = df[
            df["Wyckoff Spring"]
        ]

        bear = df[
            df["Bear Trap"]
        ]

        watch = df[
            df["Signal"].isin([
                "WATCH",
                "BEAR TRAP WATCH",
                "LIQUIDITY SWEEP"
            ])
        ]

        exits = df[
            df["Signal"] == "EXIT"
        ]

        st.subheader("MARKET SUMMARY")

        a, b, c, d = st.columns(4)

        a.metric("BUY", len(buy))
        b.metric("BREAKOUT", len(breakout))
        c.metric("LIQUIDITY SWEEP", len(liquidity))
        d.metric("EXIT", len(exits))

        st.subheader("SCAN STATUS")

        x, y, z, w = st.columns(4)

        x.metric("UNIVERSE", total)
        y.metric("ANALYSED", len(df))
        z.metric("MISSING", len(missing))
        w.metric("RETRY SUCCESS", retry_count)

        # TOP 10 OLD STRATEGY

        st.subheader("🏆 TOP 10 SMART SWING STOCKS")

        top_old = (
            df.sort_values(
                "Old Strategy Score",
                ascending=False
            ).head(10)
        )

        st.dataframe(
            top_old,
            use_container_width=True,
            hide_index=True
        )

        # TOP 10 LIQUIDITY

        st.subheader("💧 TOP 10 LIQUIDITY SWEEP STOCKS")

        top_liquidity = (
            df.sort_values(
                "Liquidity Score",
                ascending=False
            ).head(10)
        )

        st.dataframe(
            top_liquidity,
            use_container_width=True,
            hide_index=True
        )

        # TOP 10 COMBINED

        st.subheader("🚀 TOP 10 COMBINED STRATEGY")

        top_combined = (
            df.sort_values(
                "Combined Score",
                ascending=False
            ).head(10)
        )

        st.dataframe(
            top_combined,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("🟢 BUY STOCKS")

        st.dataframe(
            buy,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("🔵 BREAKOUT STOCKS")

        st.dataframe(
            breakout,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("🌱 WYCKOFF SPRING")

        st.dataframe(
            spring,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("🐻 BEAR TRAP WATCH")

        st.dataframe(
            bear,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("💧 LIQUIDITY SWEEP")

        st.dataframe(
            liquidity,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("🔴 EXIT ALERT")

        st.dataframe(
            exits,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("🟡 WATCH STOCKS")

        st.dataframe(
            watch,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("MISSING STOCKS")

        st.dataframe(
            missing,
            use_container_width=True,
            hide_index=True
        )

        # ==================================
        # DOWNLOADS
        # ==================================

        st.subheader("DOWNLOAD REPORTS")

        st.download_button(
            "DOWNLOAD FULL REPORT",
            df.to_csv(index=False).encode("utf-8-sig"),
            "ANAND_V90_FULL.csv",
            "text/csv"
        )

        st.download_button(
            "DOWNLOAD TOP 10 COMBINED",
            top_combined.to_csv(index=False).encode("utf-8-sig"),
            "ANAND_V90_TOP10.csv",
            "text/csv"
        )

        st.download_button(
            "DOWNLOAD LIQUIDITY REPORT",
            top_liquidity.to_csv(index=False).encode("utf-8-sig"),
            "ANAND_V90_LIQUIDITY.csv",
            "text/csv"
        )

        st.download_button(
            "DOWNLOAD MISSING",
            missing.to_csv(index=False).encode("utf-8-sig"),
            "ANAND_V90_MISSING.csv",
            "text/csv"
        )

    else:

        st.error("No valid stock data found.")


# ==========================================
# DAILY HISTORY
# ==========================================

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
            history.to_csv(index=False).encode("utf-8-sig"),
            "ANAND_V90_HISTORY.csv",
            "text/csv"
        )

    except Exception:

        st.warning("History file could not be read.")

else:

    st.info(
        "Scan history will appear after the first scan."
    )


st.caption(
    "ANAND STOCK SCANNER PRO V9.0 | "
    "Technical Screening Only | "
    "Signals require independent confirmation."
)
