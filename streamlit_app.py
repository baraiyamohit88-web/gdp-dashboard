import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
import time
from io import StringIO

st.set_page_config(
    page_title="ANAND STOCK SCANNER V8.1",
    page_icon="📈",
    layout="wide"
)

st.title("ANAND STOCK SCANNER PRO V8.1")
st.subheader("NIFTY 500 ADVANCED SWING SCANNER")

st.info(
    "BUY | BREAKOUT | WATCH | EXIT | TOP 10"
)

# =====================================
# STOCK LIST
# =====================================

@st.cache_data(ttl=86400)
def get_stocks():

    urls = [
        "https://archives.nseindia.com/content/indices/ind_nifty500list.csv",
        "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv"
    ]

    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    for url in urls:

        try:

            response = requests.get(
                url,
                headers=headers,
                timeout=25
            )

            response.raise_for_status()

            content = response.content.decode(
                "utf-8-sig",
                errors="replace"
            )

            df = pd.read_csv(
                StringIO(content),
                engine="python",
                on_bad_lines="skip"
            )

            df.columns = (
                df.columns.astype(str).str.strip()
            )

            if "Symbol" not in df.columns:
                continue

            symbols = (
                df["Symbol"]
                .dropna()
                .astype(str)
                .str.strip()
            )

            symbols = symbols[
                symbols.str.match(
                    r"^[A-Za-z0-9&-]+$"
                )
            ].drop_duplicates()

            if len(symbols) >= 400:

                return [
                    symbol + ".NS"
                    for symbol in symbols
                ]

        except Exception:
            continue

    raise ValueError(
        "NIFTY 500 stock list could not be loaded"
    )


# =====================================
# RSI
# =====================================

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

    rs = avg_gain / avg_loss.replace(
        0, np.nan
    )

    return 100 - (100 / (1 + rs))


# =====================================
# EXTRACT TICKER DATA
# =====================================

def extract_stock_data(downloaded, symbol):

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

        values = downloaded.columns.get_level_values(
            level
        )

        if symbol in values:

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


# =====================================
# STOCK ANALYSIS
# =====================================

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
            col in data.columns
            for col in required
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

        # EMA

        ema21 = close.ewm(
            span=21,
            adjust=False
        ).mean()

        ema50 = close.ewm(
            span=50,
            adjust=False
        ).mean()

        # DMA

        dma50 = close.rolling(50).mean()

        dma200 = close.rolling(200).mean()

        # RSI

        rsi_series = calculate_rsi(close)

        rsi = float(rsi_series.iloc[-1])

        # VOLUME

        avg_volume = (
            volume.rolling(20).mean().iloc[-1]
        )

        volume_ratio = (
            float(volume.iloc[-1] / avg_volume)
            if avg_volume > 0 else 0
        )

        # 52 WEEK HIGH

        previous_high = float(
            high.iloc[-253:-1].max()
        )

        high52 = float(
            high.tail(252).max()
        )

        current_ema21 = float(ema21.iloc[-1])

        current_ema50 = float(ema50.iloc[-1])

        current_dma50 = float(dma50.iloc[-1])

        current_dma200 = float(dma200.iloc[-1])

        # =================================
        # SIGNAL CONDITIONS
        # =================================

        exit_alert = price < current_ema50

        trend = (
            price > current_dma50
            and price > current_dma200
            and current_dma50 > current_dma200
        )

        breakout = (
            price > previous_high
            and volume_ratio >= 1.2
        )

        buy = (
            trend
            and price > current_ema21
            and price > current_ema50
            and 50 <= rsi <= 70
            and volume_ratio >= 1.2
        )

        # =================================
        # SIGNAL
        # =================================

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
        # ENTRY AND RISK REFERENCES
        # =================================

        entry = price

        recent_low = float(
            low.tail(20).min()
        )

        stop = min(
            current_ema50,
            entry * 0.95
        )

        stop = max(
            stop,
            recent_low
        )

        risk = entry - stop

        if risk <= 0:
            return None

        target1 = entry + (risk * 2)

        target2 = entry + (risk * 3)

        # =================================
        # RANKING SCORE
        # =================================

        score = 0

        if trend:
            score += 30

        if price > current_ema21:
            score += 15

        if price > current_ema50:
            score += 15

        if 50 <= rsi <= 70:
            score += 15

        if breakout:
            score += 15

        if volume_ratio >= 1.5:
            score += 10

        if exit_alert:
            score = 0

        return {

            "Stock": symbol.replace(".NS", ""),

            "Price": round(price, 2),

            "Entry": round(entry, 2),

            "Stop Loss": round(stop, 2),

            "Target 1": round(target1, 2),

            "Target 2": round(target2, 2),

            "21 EMA": round(current_ema21, 2),

            "50 EMA": round(current_ema50, 2),

            "50 DMA": round(current_dma50, 2),

            "200 DMA": round(current_dma200, 2),

            "RSI": round(rsi, 2),

            "Volume Ratio": round(volume_ratio, 2),

            "52W High": round(high52, 2),

            "Score": score,

            "Signal": signal

        }

    except Exception:
        return None


# =====================================
# FULL MARKET SCANNER
# =====================================

def scan_market():

    stocks = get_stocks()

    results = []

    missing = []

    total = len(stocks)

    progress = st.progress(0)

    status = st.empty()

    batch_size = 10

    completed = 0

    for start in range(
        0,
        total,
        batch_size
    ):

        batch = stocks[
            start:start + batch_size
        ]

        downloaded = None

        success = False

        for attempt in range(2):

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

                if (
                    downloaded is not None
                    and not downloaded.empty
                ):

                    success = True
                    break

            except Exception:
                pass

            time.sleep(2)

        for symbol in batch:

            stock_data = None

            if success:

                stock_data = extract_stock_data(
                    downloaded,
                    symbol
                )

            if stock_data is not None:

                result = analyse(
                    symbol,
                    stock_data
                )

                if result:

                    results.append(result)

                else:

                    missing.append({
                        "Stock": symbol,
                        "Reason": "Insufficient or invalid data"
                    })

            else:

                missing.append({
                    "Stock": symbol,
                    "Reason": "Download failed"
                })

        completed += len(batch)

        progress.progress(
            min(completed / total, 1.0)
        )

        status.write(
            f"Processed {completed}/{total} | "
            f"Analysed {len(results)}"
        )

        time.sleep(0.5)

    progress.empty()

    status.empty()

    return (
        pd.DataFrame(results),
        pd.DataFrame(missing),
        total
    )


# =====================================
# DASHBOARD
# =====================================

if st.button(
    "SCAN FULL NIFTY 500",
    type="primary",
    use_container_width=True
):

    try:

        with st.spinner(
            "Scanning complete NIFTY 500..."
        ):

            df, missing, total = scan_market()

        st.session_state["scanner_data"] = df

        st.session_state["missing_data"] = missing

        st.session_state["universe_total"] = total

        st.success(
            f"Scan completed. "
            f"Universe: {total} | "
            f"Analysed: {len(df)} | "
            f"Missing: {len(missing)}"
        )

    except Exception as e:

        st.error(
            f"Scanner Error: {str(e)}"
        )


# =====================================
# RESULTS
# =====================================

if "scanner_data" in st.session_state:

    df = st.session_state["scanner_data"]

    missing = st.session_state["missing_data"]

    total = st.session_state["universe_total"]

    if df.empty:

        st.error("No valid stock data found.")

    else:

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

        candidates = df[
            df["Signal"].isin([
                "BUY",
                "BREAKOUT",
                "BUY + BREAKOUT"
            ])
        ]

        top10 = candidates.sort_values(
            ["Score", "Volume Ratio", "RSI"],
            ascending=[False, False, False]
        ).head(10)

        # SUMMARY

        st.subheader("MARKET SUMMARY")

        a, b, c, d = st.columns(4)

        a.metric("BUY", len(buy))

        b.metric("BREAKOUT", len(breakout))

        c.metric("WATCH", len(watch))

        d.metric("EXIT", len(exits))

        # SCAN STATUS

        st.subheader("SCAN STATUS")

        x, y, z = st.columns(3)

        x.metric("NIFTY 500 UNIVERSE", total)

        y.metric("ANALYSED", len(df))

        z.metric("MISSING", len(missing))

        # TOP 10

        st.subheader(
            "🏆 TOP 10 COMBINED STOCKS"
        )

        st.dataframe(
            top10,
            use_container_width=True,
            hide_index=True
        )

        # BUY

        st.subheader("🟢 BUY STOCKS")

        st.dataframe(
            buy,
            use_container_width=True,
            hide_index=True
        )

        # BREAKOUT

        st.subheader("🔵 BREAKOUT STOCKS")

        st.dataframe(
            breakout,
            use_container_width=True,
            hide_index=True
        )

        # EXIT

        st.subheader(
            "🔴 50 EMA EXIT ALERT"
        )

        st.dataframe(
            exits,
            use_container_width=True,
            hide_index=True
        )

        # WATCH

        st.subheader("🟡 WATCH STOCKS")

        st.dataframe(
            watch,
            use_container_width=True,
            hide_index=True
        )

        # AVOID

        st.subheader("⚪ AVOID STOCKS")

        st.dataframe(
            avoid,
            use_container_width=True,
            hide_index=True
        )

        # MISSING

        st.subheader(
            "⚠️ MISSING / INVALID STOCK DATA"
        )

        st.dataframe(
            missing,
            use_container_width=True,
            hide_index=True
        )

        # DOWNLOAD FULL

        st.download_button(
            "DOWNLOAD FULL REPORT",
            df.to_csv(
                index=False
            ).encode("utf-8-sig"),
            "ANAND_V81_FULL_REPORT.csv",
            "text/csv",
            use_container_width=True
        )

        # DOWNLOAD TOP10

        st.download_button(
            "DOWNLOAD TOP 10",
            top10.to_csv(
                index=False
            ).encode("utf-8-sig"),
            "ANAND_V81_TOP10.csv",
            "text/csv",
            use_container_width=True
        )

        # DOWNLOAD MISSING

        st.download_button(
            "DOWNLOAD MISSING STOCKS",
            missing.to_csv(
                index=False
            ).encode("utf-8-sig"),
            "ANAND_V81_MISSING.csv",
            "text/csv",
            use_container_width=True
        )


st.divider()

st.caption(
    "ANAND STOCK SCANNER PRO V8.1 | "
    "Technical Screening Only | "
    "Data may be delayed"
)
