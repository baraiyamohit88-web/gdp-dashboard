import os
import time
from datetime import datetime
from io import StringIO

import numpy as np
import pandas as pd
import requests
import streamlit as st
import yfinance as yf


# =========================================================
# CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="ANAND STOCK SCANNER PRO V10.1",
    page_icon="📈",
    layout="wide"
)

st.title("ANAND STOCK SCANNER PRO V10.1")

st.subheader(
    "NIFTY 500 SMART SWING + 52W REJECTION + "
    "LIQUIDITY SWEEP + PROFESSIONAL BACKTESTING"
)

st.info(
    "ORIGINAL V9.1 STRATEGY PRESERVED | "
    "ADVANCED ANALYSIS | WEEKLY TREND | "
    "ATR | BACKTESTING | PERFORMANCE TRACKER"
)

HISTORY_FILE = "scan_history_v101.csv"
FALLBACK_CSV = "nifty500_fallback.csv"

MAX_HISTORY_ROWS = 50000


# =========================================================
# DATAFRAME RENDERER
# =========================================================

def render_df(df):

    if df is None or df.empty:
        st.info("No data available.")
        return

    try:
        st.dataframe(
            df,
            width="stretch",
            hide_index=True
        )

    except TypeError:

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )


# =========================================================
# STOCK LIST
# =========================================================

@st.cache_data(ttl=86400)
def get_stocks():

    urls = [
        "https://archives.nseindia.com/content/indices/ind_nifty500list.csv",
        "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv"
    ]

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://www.nseindia.com/"
    }

    for url in urls:

        try:

            response = requests.get(
                url,
                headers=headers,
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

                symbols.to_csv(
                    FALLBACK_CSV,
                    index=False
                )

                return [
                    f"{s}.NS"
                    for s in symbols
                ]

        except Exception:
            continue

    if os.path.exists(FALLBACK_CSV):

        try:

            fb = pd.read_csv(FALLBACK_CSV)

            col = (
                "Symbol"
                if "Symbol" in fb.columns
                else fb.columns[0]
            )

            symbols = (
                fb[col]
                .dropna()
                .astype(str)
                .str.strip()
                .drop_duplicates()
            )

            if len(symbols) > 0:

                return [
                    f"{s}.NS"
                    for s in symbols
                ]

        except Exception:
            pass

    raise ValueError(
        "NIFTY 500 list unavailable."
    )


# =========================================================
# RSI
# =========================================================

def calculate_rsi(close):

    delta = close.diff()

    gain = delta.clip(lower=0)

    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1 / 14,
        min_periods=14,
        adjust=False
    ).mean()

    avg_loss = loss.ewm(
        alpha=1 / 14,
        min_periods=14,
        adjust=False
    ).mean()

    rs = avg_gain / avg_loss.replace(
        0,
        np.nan
    )

    return 100 - (100 / (1 + rs))


# =========================================================
# ATR
# =========================================================

def calculate_atr(data, period=14):

    high = data["High"]

    low = data["Low"]

    close = data["Close"]

    previous_close = close.shift(1)

    tr = pd.concat(
        [
            high - low,
            (high - previous_close).abs(),
            (low - previous_close).abs()
        ],
        axis=1
    ).max(axis=1)

    return tr.ewm(
        alpha=1 / period,
        adjust=False,
        min_periods=period
    ).mean()


# =========================================================
# DATA EXTRACTION
# =========================================================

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

                return result.copy()

            except Exception:
                pass

    return None


# =========================================================
# WEEKLY ANALYSIS - NEW V10
# =========================================================

def weekly_analysis(data):

    weekly = data.resample(
        "W-FRI"
    ).agg({

        "Open": "first",

        "High": "max",

        "Low": "min",

        "Close": "last",

        "Volume": "sum"

    }).dropna()

    if len(weekly) < 40:

        return False, 0

    close = weekly["Close"]

    ema20 = close.ewm(
        span=20,
        adjust=False
    ).mean()

    ema40 = close.ewm(
        span=40,
        adjust=False
    ).mean()

    bullish = bool(
        close.iloc[-1] > ema20.iloc[-1]
        and ema20.iloc[-1] > ema40.iloc[-1]
    )

    score = 20 if bullish else 0

    return bullish, score


# =========================================================
# ORIGINAL V9.1 ANALYSIS ENGINE
# ORIGINAL LOGIC PRESERVED
# =========================================================

def analyse(
    symbol,
    data,
    capital,
    max_risk_pct
):

    try:

        if data is None or data.empty:
            return None

        required = [
            "Close",
            "High",
            "Low",
            "Volume",
            "Open"
        ]

        if not all(
            c in data.columns
            for c in required
        ):

            return None

        clean = data[required].dropna(
            subset=[
                "Close",
                "High",
                "Low",
                "Open"
            ]
        ).copy()

        if len(clean) < 252:
            return None

        close = clean["Close"].astype(float)

        high = clean["High"].astype(float)

        low = clean["Low"].astype(float)

        open_price = clean["Open"].astype(float)

        volume = clean["Volume"].fillna(
            0
        ).astype(float)

        price = float(close.iloc[-1])

        # =====================================
        # ORIGINAL INDICATORS
        # =====================================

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

        rsi_series = calculate_rsi(close)

        rsi = (
            float(rsi_series.iloc[-1])
            if pd.notna(rsi_series.iloc[-1])
            else 50.0
        )

        avg_volume = volume.rolling(20).mean()

        current_avg_volume = (
            float(avg_volume.iloc[-1])
            if pd.notna(avg_volume.iloc[-1])
            else 0.0
        )

        volume_ratio = (
            float(
                volume.iloc[-1] /
                current_avg_volume
            )
            if current_avg_volume > 0
            else 0.0
        )

        e21 = float(ema21.iloc[-1])

        e50 = float(ema50.iloc[-1])

        d50 = (
            float(dma50.iloc[-1])
            if pd.notna(dma50.iloc[-1])
            else e50
        )

        d200 = (
            float(dma200.iloc[-1])
            if pd.notna(dma200.iloc[-1])
            else e50
        )

        high52 = float(
            high.tail(252).max()
        )

        previous_high = float(
            high.iloc[-253:-1].max()
        )

        recent_low = float(
            low.tail(20).min()
        )

        # =====================================
        # OLD STRATEGY SMART RANKING
        # =====================================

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

        breakout = bool(
            price > previous_high
            and volume_ratio >= 1.2
        )

        breakout_score = (
            20 if breakout else 0
        )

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

        trend = bool(
            price > d50
            and price > d200
            and d50 > d200
        )

        old_buy = bool(
            trend
            and price > e21
            and price > e50
            and 50 <= rsi <= 70
            and volume_ratio >= 1.2
        )

        exit_alert = bool(
            price < e50
        )

        # =====================================
        # 52W REJECTION + LIQUIDITY SWEEP
        # =====================================

        support = float(
            low.iloc[-21:-1].min()
        )

        resistance = float(
            high.iloc[-21:-1].max()
        )

        near_52w_rejection = bool(
            high.tail(10).max() >= high52 * 0.985
            and price < high52 * 0.975
        )

        liquidity_sweep = bool(
            float(low.iloc[-1]) < support
            and price > support
        )

        recent_sweep = False

        for i in range(-6, -1):

            ref_support = float(
                low.iloc[i - 20:i].min()
            )

            if (
                float(low.iloc[i]) < ref_support
                and float(close.iloc[i]) > ref_support
            ):

                recent_sweep = True

                break

        bear_trap = bool(
            (
                recent_sweep
                or liquidity_sweep
            )
            and price > support
            and price > e21
        )

        spring = bool(
            liquidity_sweep
            and price > float(open_price.iloc[-1])
            and volume_ratio >= 1.2
        )

        reclaim = bool(
            price > support
            and price > e21
            and price > float(open_price.iloc[-1])
        )

        high52_sweep_setup = bool(
            near_52w_rejection
            and (
                liquidity_sweep
                or recent_sweep
                or price <= support * 1.03
            )
        )

        # =====================================
        # VOLUME ANALYSIS
        # =====================================

        up_volume = volume[
            close > open_price
        ].tail(20).mean()

        down_volume = volume[
            close < open_price
        ].tail(20).mean()

        up_volume = (
            0.0
            if pd.isna(up_volume)
            else float(up_volume)
        )

        down_volume = (
            0.0
            if pd.isna(down_volume)
            else float(down_volume)
        )

        accumulation = bool(
            up_volume > down_volume
            and price >= support
        )

        distribution = bool(
            down_volume > up_volume
            and price < e21
        )

        volume_confirmation = bool(
            volume_ratio >= 1.5
        )

        # =====================================
        # LIQUIDITY SCORE
        # =====================================

        liquidity_score = 0

        if liquidity_sweep:
            liquidity_score += 25

        if high52_sweep_setup:
            liquidity_score += 15

        if bear_trap:
            liquidity_score += 20

        if spring:
            liquidity_score += 15

        if reclaim:
            liquidity_score += 10

        if accumulation:
            liquidity_score += 10

        if volume_confirmation:
            liquidity_score += 5

        liquidity_score = min(
            liquidity_score,
            100
        )

        combined_score = (
            old_score * 0.60
            + liquidity_score * 0.40
        )

        # =====================================
        # ORIGINAL SIGNALS
        # =====================================

        if exit_alert:

            signal = "EXIT"

        elif old_buy and breakout:

            signal = "STRONG BUY"

        elif old_buy:

            signal = "BUY"

        elif spring:

            signal = "WYCKOFF SPRING"

        elif high52_sweep_setup and bear_trap:

            signal = "52W SWEEP TRAP"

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

        # =====================================
        # ORIGINAL RISK MANAGEMENT
        # =====================================

        entry = price

        raw_stop = min(
            e50,
            entry * 0.95
        )

        if recent_low < entry:

            stop = (
                min(raw_stop, recent_low)
                if raw_stop < entry
                else recent_low * 0.99
            )

        else:

            stop = entry * 0.95

        risk = entry - stop

        if risk <= 0:
            return None

        risk_pct = (
            risk / entry
        ) * 100

        target1 = entry + risk * 2

        target2 = entry + risk * 3

        max_loss_amt = (
            capital
            * (max_risk_pct / 100.0)
        )

        qty = int(
            max_loss_amt // risk
        )

        pos_value = qty * entry

        # =====================================
        # ORIGINAL RESULT
        # =====================================

        result = {

            "Stock": symbol.replace(".NS", ""),

            "Price": round(price, 2),

            "Entry": round(entry, 2),

            "Stop Loss": round(stop, 2),

            "Risk %": round(risk_pct, 2),

            "Qty (Risk-Based)": qty,

            "Position Value": round(pos_value, 0),

            "Target 1": round(target1, 2),

            "Target 2": round(target2, 2),

            "Support": round(support, 2),

            "Resistance": round(resistance, 2),

            "52W High": round(high52, 2),

            "Distance From 52W High %": round(
                (price / high52 - 1) * 100,
                2
            ),

            "52W Rejection": near_52w_rejection,

            "52W Sweep Setup": high52_sweep_setup,

            "21 EMA": round(e21, 2),

            "50 EMA": round(e50, 2),

            "50 DMA": round(d50, 2),

            "200 DMA": round(d200, 2),

            "RSI": round(rsi, 2),

            "Volume Ratio": round(volume_ratio, 2),

            "Up Volume": round(up_volume, 0),

            "Down Volume": round(down_volume, 0),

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

        # =====================================
        # V10.1 ADVANCED ANALYSIS
        # =====================================

        atr_series = calculate_atr(clean)

        atr = (
            float(atr_series.iloc[-1])
            if pd.notna(atr_series.iloc[-1])
            else 0.0
        )

        weekly_bullish, weekly_score = (
            weekly_analysis(clean)
        )

        atr_stop = price - (2 * atr)

        atr_target1 = price + (2 * atr)

        atr_target2 = price + (3 * atr)

        trailing_stop = price - (2 * atr)

        early_entry = bool(
            price > e21
            and 45 <= rsi <= 65
            and volume_ratio >= 1
            and not breakout
        )

        false_breakout = bool(
            high.iloc[-1] > previous_high
            and price < previous_high
            and volume_ratio < 1.2
        )

        institutional_proxy = bool(
            up_volume > down_volume
            and volume_ratio >= 1.5
            and price > e21
        )

        advanced_score = 0

        if weekly_bullish:
            advanced_score += 20

        if institutional_proxy:
            advanced_score += 20

        if early_entry:
            advanced_score += 15

        if volume_ratio >= 1.5:
            advanced_score += 15

        if rsi >= 50:
            advanced_score += 10

        if price > e21:
            advanced_score += 10

        if not false_breakout:
            advanced_score += 10

        advanced_score = min(
            advanced_score,
            100
        )

        result.update({

            "Weekly Bullish": weekly_bullish,

            "Weekly Score": weekly_score,

            "ATR": round(atr, 2),

            "ATR Stop Loss": round(atr_stop, 2),

            "ATR Target 1": round(atr_target1, 2),

            "ATR Target 2": round(atr_target2, 2),

            "Trailing Stop": round(trailing_stop, 2),

            "Early Entry Watch": early_entry,

            "False Breakout Warning": false_breakout,

            "Institutional Activity Proxy": institutional_proxy,

            "Advanced Score": advanced_score,

            "V10 Combined Score": round(
                combined_score * 0.70
                + advanced_score * 0.30,
                2
            )

        })

        return result

    except Exception:
        return None


# =========================================================
# MARKET SCANNER
# =========================================================

def scan_market(capital, max_risk_pct):

    stocks = get_stocks()

    results = []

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
                analyse(
                    symbol,
                    stock_data,
                    capital,
                    max_risk_pct
                )
                if stock_data is not None
                else None
            )

            if result:

                results.append(result)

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

    # RETRY MISSING STOCKS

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

                    if isinstance(
                        data.columns,
                        pd.MultiIndex
                    ):

                        data.columns = (
                            data.columns.get_level_values(0)
                        )

                    result = analyse(
                        symbol,
                        data,
                        capital,
                        max_risk_pct
                    )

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
        pd.DataFrame({
            "Missing Stock": missing
        }),
        total,
        len(retry_success)
    )


# =========================================================
# HISTORY
# =========================================================

def save_history(df):

    if df.empty:
        return

    history = df.copy()

    history.insert(
        0,
        "Scan Date",
        datetime.now().strftime(
            "%Y-%m-%d %H:%M"
        )
    )

    if os.path.exists(HISTORY_FILE):

        old = pd.read_csv(
            HISTORY_FILE
        )

        history = pd.concat(
            [old, history],
            ignore_index=True
        )

        if len(history) > MAX_HISTORY_ROWS:

            history = history.tail(
                MAX_HISTORY_ROWS
            )

    history.to_csv(
        HISTORY_FILE,
        index=False
    )


# =========================================================
# PROFESSIONAL BACKTEST ENGINE
# =========================================================

def backtest_original_strategy(
    data,
    horizon=10
):

    try:

        required = [
            "Open",
            "High",
            "Low",
            "Close",
            "Volume"
        ]

        if data is None or data.empty:
            return None

        if isinstance(
            data.columns,
            pd.MultiIndex
        ):

            data.columns = (
                data.columns.get_level_values(0)
            )

        df = data[required].dropna(
            subset=[
                "Open",
                "High",
                "Low",
                "Close"
            ]
        ).copy()

        if len(df) < 253 + horizon:
            return None

        close = df["Close"].astype(float)

        high = df["High"].astype(float)

        low = df["Low"].astype(float)

        open_price = df["Open"].astype(float)

        volume = df["Volume"].fillna(
            0
        ).astype(float)

        # ORIGINAL INDICATORS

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

        rsi = calculate_rsi(close)

        avg_volume = volume.rolling(20).mean()

        volume_ratio = (
            volume /
            avg_volume.replace(0, np.nan)
        )

        # ORIGINAL TREND

        trend = (
            (close > dma50)
            & (close > dma200)
            & (dma50 > dma200)
        )

        # ORIGINAL BUY

        old_buy = (
            trend
            & (close > ema21)
            & (close > ema50)
            & (rsi >= 50)
            & (rsi <= 70)
            & (volume_ratio >= 1.2)
        )

        # ORIGINAL BREAKOUT

        previous_high = high.shift(1).rolling(
            252,
            min_periods=252
        ).max()

        breakout = (
            (close > previous_high)
            & (volume_ratio >= 1.2)
        )

        strong_buy = old_buy & breakout

        signal_indices = np.where(
            old_buy.fillna(False).values
        )[0]

        trades = []

        for i in signal_indices:

            if i + horizon >= len(df):
                continue

            entry = float(close.iloc[i])

            e50 = float(ema50.iloc[i])

            recent_low = float(
                low.iloc[max(0, i - 19):i + 1].min()
            )

            raw_stop = min(
                e50,
                entry * 0.95
            )

            if recent_low < entry:

                stop_loss = (
                    min(raw_stop, recent_low)
                    if raw_stop < entry
                    else recent_low * 0.99
                )

            else:

                stop_loss = entry * 0.95

            risk = entry - stop_loss

            if not np.isfinite(risk) or risk <= 0:
                continue

            target1 = entry + risk * 2

            target2 = entry + risk * 3

            outcome = "OPEN"

            exit_price = np.nan

            exit_date = None

            ambiguous = False

            days_held = 0

            for j in range(
                i + 1,
                min(i + horizon + 1, len(df))
            ):

                day_high = float(high.iloc[j])

                day_low = float(low.iloc[j])

                day_open = float(open_price.iloc[j])

                days_held += 1

                # GAP DOWN STOP

                if day_open <= stop_loss:

                    outcome = "STOP LOSS"

                    exit_price = day_open

                    exit_date = df.index[j]

                    break

                # GAP UP TARGET 2

                if day_open >= target2:

                    outcome = "TARGET 2"

                    exit_price = day_open

                    exit_date = df.index[j]

                    break

                # GAP UP TARGET 1

                if day_open >= target1:

                    outcome = "TARGET 1"

                    exit_price = day_open

                    exit_date = df.index[j]

                    break

                hit_stop = (
                    day_low <= stop_loss
                )

                hit_target1 = (
                    day_high >= target1
                )

                hit_target2 = (
                    day_high >= target2
                )

                # AMBIGUOUS SAME-DAY EXECUTION

                if hit_stop and (
                    hit_target1 or hit_target2
                ):

                    outcome = "AMBIGUOUS"

                    ambiguous = True

                    exit_date = df.index[j]

                    break

                if hit_stop:

                    outcome = "STOP LOSS"

                    exit_price = stop_loss

                    exit_date = df.index[j]

                    break

                if hit_target2:

                    outcome = "TARGET 2"

                    exit_price = target2

                    exit_date = df.index[j]

                    break

                if hit_target1:

                    outcome = "TARGET 1"

                    exit_price = target1

                    exit_date = df.index[j]

                    break

            # TIME EXIT

            if outcome == "OPEN":

                exit_index = min(
                    i + horizon,
                    len(df) - 1
                )

                exit_price = float(
                    close.iloc[exit_index]
                )

                exit_date = df.index[exit_index]

                outcome = "TIME EXIT"

                days_held = (
                    exit_index - i
                )

            if ambiguous:

                return_pct = np.nan

                r_multiple = np.nan

            else:

                return_pct = (
                    exit_price / entry - 1
                ) * 100

                r_multiple = (
                    exit_price - entry
                ) / risk

            trades.append({

                "Signal Date": df.index[i],

                "Exit Date": exit_date,

                "Entry": round(entry, 2),

                "Stop Loss": round(stop_loss, 2),

                "Target 1": round(target1, 2),

                "Target 2": round(target2, 2),

                "Signal": (
                    "STRONG BUY"
                    if strong_buy.iloc[i]
                    else "BUY"
                ),

                "Outcome": outcome,

                "Days Held": days_held,

                "Exit Price": (
                    round(exit_price, 2)
                    if not ambiguous
                    else np.nan
                ),

                "Return %": (
                    round(return_pct, 2)
                    if not ambiguous
                    else np.nan
                ),

                "R Multiple": (
                    round(r_multiple, 2)
                    if not ambiguous
                    else np.nan
                )

            })

        if not trades:
            return None

        return pd.DataFrame(trades)

    except Exception:

        return None


# =========================================================
# PERFORMANCE CALCULATOR
# =========================================================

def calculate_performance(trades):

    if trades is None or trades.empty:
        return None

    valid = trades[
        trades["Outcome"] != "AMBIGUOUS"
    ].copy()

    if valid.empty:
        return None

    returns = valid[
        "Return %"
    ].dropna()

    if returns.empty:
        return None

    wins = returns[
        returns > 0
    ]

    losses = returns[
        returns < 0
    ]

    equity = (
        1 + returns / 100
    ).cumprod()

    running_peak = equity.cummax()

    drawdown = (
        equity / running_peak - 1
    ) * 100

    gross_profit = wins.sum()

    gross_loss = abs(
        losses.sum()
    )

    profit_factor = (
        gross_profit / gross_loss
        if gross_loss > 0
        else np.inf
    )

    return {

        "Total Trades": len(valid),

        "Ambiguous Trades": (
            len(trades) - len(valid)
        ),

        "Winning Trades": len(wins),

        "Losing Trades": len(losses),

        "Win Rate %": round(
            len(wins) / len(valid) * 100,
            2
        ),

        "Average Profit %": round(
            wins.mean() if len(wins) else 0,
            2
        ),

        "Average Loss %": round(
            losses.mean() if len(losses) else 0,
            2
        ),

        "Average Return %": round(
            returns.mean(),
            2
        ),

        "Compounded Return %": round(
            (equity.iloc[-1] - 1) * 100,
            2
        ),

        "Maximum Drawdown %": round(
            drawdown.min(),
            2
        ),

        "Profit Factor": round(
            profit_factor,
            2
        )

    }


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    st.header(
        "POSITION SIZING SETTINGS"
    )

    capital = st.number_input(
        "Capital (₹)",
        min_value=50000.0,
        value=500000.0,
        step=50000.0
    )

    max_risk_pct = st.slider(
        "Max Risk Per Trade (%)",
        min_value=0.25,
        max_value=3.0,
        value=1.0,
        step=0.25
    )

    st.divider()

    st.subheader(
        "V10 SETTINGS"
    )

    show_weekly = st.checkbox(
        "Weekly Trend",
        value=True
    )

    show_advanced = st.checkbox(
        "Advanced Ranking",
        value=True
    )


# =========================================================
# MAIN TABS
# =========================================================

tab1, tab2, tab3 = st.tabs([

    "📈 LIVE SCANNER",

    "📊 BACKTESTING",

    "🏆 PERFORMANCE"

])


# =========================================================
# TAB 1 - LIVE SCANNER
# =========================================================

with tab1:

    st.subheader(
        "NIFTY 500 LIVE SCANNER"
    )

    if st.button(
        "SCAN FULL NIFTY 500",
        type="primary"
    ):

        try:

            with st.spinner(
                "Scanning NIFTY 500..."
            ):

                df, missing, total, retry_count = (
                    scan_market(
                        capital,
                        max_risk_pct
                    )
                )

            st.session_state[
                "scanner_data"
            ] = df

            st.session_state[
                "missing_data"
            ] = missing

            st.session_state[
                "universe_total"
            ] = total

            st.session_state[
                "retry_count"
            ] = retry_count

            save_history(df)

            st.success(
                "V10.1 Scan Completed Successfully!"
            )

        except Exception as e:

            st.error(str(e))

    if "scanner_data" in st.session_state:

        df = st.session_state[
            "scanner_data"
        ]

        missing = st.session_state[
            "missing_data"
        ]

        total = st.session_state[
            "universe_total"
        ]

        retry_count = st.session_state[
            "retry_count"
        ]

        if not df.empty:

            # ORIGINAL SIGNALS

            buy = df[
                df["Signal"].isin([
                    "BUY",
                    "STRONG BUY"
                ])
            ]

            breakout = df[
                df["Breakout Confirmation"]
            ]

            sweep_52w = df[
                df["52W Sweep Setup"]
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

            exits = df[
                df["Signal"] == "EXIT"
            ]

            watch = df[
                df["Signal"].isin([
                    "WATCH",
                    "BEAR TRAP WATCH",
                    "LIQUIDITY SWEEP",
                    "52W SWEEP TRAP"
                ])
            ]

            # ADVANCED SIGNALS

            early = df[
                df["Early Entry Watch"]
            ]

            institutional = df[
                df["Institutional Activity Proxy"]
            ]

            false_breakout = df[
                df["False Breakout Warning"]
            ]

            weekly = df[
                df["Weekly Bullish"]
            ]

            # MARKET SUMMARY

            st.subheader(
                "MARKET SUMMARY"
            )

            a, b, c, d, e = st.columns(5)

            a.metric("BUY", len(buy))

            b.metric("BREAKOUT", len(breakout))

            c.metric("52W SWEEP", len(sweep_52w))

            d.metric("LIQUIDITY SWEEP", len(liquidity))

            e.metric("EXIT", len(exits))

            # ADVANCED SUMMARY

            st.subheader(
                "V10 ADVANCED SUMMARY"
            )

            a, b, c, d = st.columns(4)

            a.metric(
                "EARLY ENTRY",
                len(early)
            )

            b.metric(
                "INSTITUTIONAL PROXY",
                len(institutional)
            )

            c.metric(
                "WEEKLY BULLISH",
                len(weekly)
            )

            d.metric(
                "FALSE BREAKOUT",
                len(false_breakout)
            )

            # SCAN STATUS

            st.subheader(
                "SCAN STATUS"
            )

            x, y, z, w = st.columns(4)

            x.metric("UNIVERSE", total)

            y.metric("ANALYSED", len(df))

            z.metric("MISSING", len(missing))

            w.metric("RETRY SUCCESS", retry_count)

            # ORIGINAL STRATEGY

            st.subheader(
                "🎯 52W REJECTION + SWEEP SETUPS"
            )

            render_df(
                sweep_52w.sort_values(
                    "Liquidity Score",
                    ascending=False
                )
            )

            st.subheader(
                "🏆 TOP 10 ORIGINAL SMART SWING"
            )

            render_df(
                df.sort_values(
                    "Old Strategy Score",
                    ascending=False
                ).head(10)
            )

            st.subheader(
                "💧 TOP 10 LIQUIDITY SWEEP"
            )

            render_df(
                df.sort_values(
                    "Liquidity Score",
                    ascending=False
                ).head(10)
            )

            # ADVANCED RANKING

            if show_advanced:

                st.subheader(
                    "🚀 TOP 10 V10 ADVANCED RANKING"
                )

                render_df(
                    df.sort_values(
                        "V10 Combined Score",
                        ascending=False
                    ).head(10)
                )

            # WEEKLY TREND

            if show_weekly:

                st.subheader(
                    "📊 WEEKLY BULLISH STOCKS"
                )

                render_df(weekly)

            # EARLY ENTRY

            st.subheader(
                "🟢 EARLY ENTRY WATCH"
            )

            render_df(early)

            # INSTITUTIONAL

            st.subheader(
                "🏦 INSTITUTIONAL ACTIVITY PROXY"
            )

            render_df(institutional)

            # FALSE BREAKOUT

            st.subheader(
                "⚠️ FALSE BREAKOUT WARNING"
            )

            render_df(false_breakout)

            # ORIGINAL SIGNAL TABLES

            st.subheader("🟢 ORIGINAL BUY STOCKS")

            render_df(buy)

            st.subheader("🔵 BREAKOUT STOCKS")

            render_df(breakout)

            st.subheader("🌱 WYCKOFF SPRING")

            render_df(spring)

            st.subheader("🐻 BEAR TRAP WATCH")

            render_df(bear)

            st.subheader("💧 LIQUIDITY SWEEP")

            render_df(liquidity)

            st.subheader("🔴 EXIT ALERT")

            render_df(exits)

            st.subheader("🟡 WATCH STOCKS")

            render_df(watch)

            st.subheader("MISSING STOCKS")

            render_df(missing)

            # DOWNLOAD REPORTS

            st.subheader(
                "📥 DOWNLOAD REPORTS"
            )

            st.download_button(
                "DOWNLOAD FULL REPORT",

                df.to_csv(
                    index=False
                ).encode("utf-8-sig"),

                "ANAND_V101_FULL.csv",

                "text/csv"
            )

            st.download_button(
                "DOWNLOAD ORIGINAL STRATEGY",

                df[[
                    "Stock",
                    "Price",
                    "Old Strategy Score",
                    "Liquidity Score",
                    "Combined Score",
                    "Signal"
                ]].to_csv(
                    index=False
                ).encode("utf-8-sig"),

                "ANAND_V101_ORIGINAL.csv",

                "text/csv"
            )

            st.download_button(
                "DOWNLOAD ADVANCED REPORT",

                df.to_csv(
                    index=False
                ).encode("utf-8-sig"),

                "ANAND_V101_ADVANCED.csv",

                "text/csv"
            )

            st.download_button(
                "DOWNLOAD MISSING STOCKS",

                missing.to_csv(
                    index=False
                ).encode("utf-8-sig"),

                "ANAND_V101_MISSING.csv",

                "text/csv"
            )

        else:

            st.error(
                "No valid stock data found."
            )

    else:

        st.info(
            "Click SCAN FULL NIFTY 500 to start."
        )


# =========================================================
# TAB 2 - BACKTESTING
# =========================================================

with tab2:

    st.subheader(
        "📊 ORIGINAL V9.1 STRATEGY BACKTESTING"
    )

    st.info(
        "Backtesting uses the original V9.1 BUY "
        "and STRONG BUY conditions. "
        "It does not modify live scanner signals."
    )

    test_stock = st.text_input(
        "Enter NSE Stock Symbol",
        value="RELIANCE",
        key="backtest_stock_input"
    ).strip().upper()

    horizon = st.selectbox(
        "Holding Period",
        [5, 10, 20, 30],
        index=1
    )

    if st.button(
        "RUN BACKTEST",
        type="primary"
    ):

        if not test_stock:

            st.warning(
                "Enter a valid NSE symbol."
            )

        else:

            try:

                ticker = (
                    test_stock
                    if test_stock.endswith(".NS")
                    else test_stock + ".NS"
                )

                with st.spinner(
                    "Downloading 5 years historical data..."
                ):

                    historical_data = yf.download(
                        ticker,
                        period="5y",
                        interval="1d",
                        auto_adjust=True,
                        progress=False,
                        threads=False,
                        timeout=40
                    )

                    if isinstance(
                        historical_data.columns,
                        pd.MultiIndex
                    ):

                        historical_data.columns = (
                            historical_data.columns.get_level_values(0)
                        )

                    trades = backtest_original_strategy(
                        historical_data,
                        horizon
                    )

                if trades is None:

                    st.warning(
                        "No valid historical trades found. "
                        "Check the symbol or data."
                    )

                else:

                    performance = calculate_performance(
                        trades
                    )

                    if performance is None:

                        st.warning(
                            "Insufficient completed trades."
                        )

                    else:

                        st.session_state[
                            "backtest_trades"
                        ] = trades

                        st.session_state[
                            "backtest_performance"
                        ] = performance

                        st.session_state[
                            "backtest_stock"
                        ] = test_stock

                        st.session_state[
                            "backtest_horizon"
                        ] = horizon

                        st.success(
                            "Backtesting completed successfully!"
                        )

            except Exception as e:

                st.error(str(e))

    # SHOW BACKTEST RESULTS

    if "backtest_trades" in st.session_state:

        trades = st.session_state[
            "backtest_trades"
        ]

        performance = st.session_state[
            "backtest_performance"
        ]

        st.divider()

        st.write(
            "Stock:",
            st.session_state["backtest_stock"]
        )

        st.write(
            "Holding Period:",
            st.session_state["backtest_horizon"],
            "Days"
        )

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
            "AVERAGE RETURN",
            f'{performance["Average Return %"]}%'
        )

        d.metric(
            "MAX DRAWDOWN",
            f'{performance["Maximum Drawdown %"]}%'
        )

        st.subheader(
            "COMPLETE TRADE HISTORY"
        )

        render_df(trades)

        st.download_button(
            "DOWNLOAD BACKTEST CSV",

            trades.to_csv(
                index=False
            ).encode("utf-8-sig"),

            "ANAND_V101_BACKTEST.csv",

            "text/csv"
        )


# =========================================================
# TAB 3 - PERFORMANCE
# =========================================================

with tab3:

    st.subheader(
        "🏆 STRATEGY PERFORMANCE TRACKER"
    )

    if "backtest_performance" in st.session_state:

        performance = st.session_state[
            "backtest_performance"
        ]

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

        st.divider()

        a, b, c = st.columns(3)

        a.metric(
            "WINNING TRADES",
            performance["Winning Trades"]
        )

        b.metric(
            "LOSING TRADES",
            performance["Losing Trades"]
        )

        c.metric(
            "AMBIGUOUS TRADES",
            performance["Ambiguous Trades"]
        )

        a, b, c = st.columns(3)

        a.metric(
            "AVERAGE PROFIT",
            f'{performance["Average Profit %"]}%'
        )

        b.metric(
            "AVERAGE LOSS",
            f'{performance["Average Loss %"]}%'
        )

        c.metric(
            "COMPOUNDED RETURN",
            f'{performance["Compounded Return %"]}%'
        )

        st.divider()

        st.subheader(
            "COMPLETE PERFORMANCE REPORT"
        )

        performance_df = pd.DataFrame(
            list(performance.items()),
            columns=[
                "Metric",
                "Value"
            ]
        )

        render_df(performance_df)

        st.download_button(
            "DOWNLOAD PERFORMANCE REPORT",

            performance_df.to_csv(
                index=False
            ).encode("utf-8-sig"),

            "ANAND_V101_PERFORMANCE.csv",

            "text/csv"
        )

    else:

        st.info(
            "Run a backtest first to view performance."
        )


# =========================================================
# DAILY SCAN HISTORY
# =========================================================

st.divider()

st.subheader(
    "📅 DAILY SCAN HISTORY"
)

if os.path.exists(HISTORY_FILE):

    try:

        history = pd.read_csv(
            HISTORY_FILE
        )

        render_df(
            history.tail(100)
        )

        st.download_button(
            "DOWNLOAD HISTORY",

            history.to_csv(
                index=False
            ).encode("utf-8-sig"),

            "ANAND_V101_HISTORY.csv",

            "text/csv"
        )

    except Exception:

        st.warning(
            "History file could not be read."
        )

else:

    st.info(
        "History will appear after first scan."
    )


# =========================================================
# FOOTER
# =========================================================

st.divider()

st.caption(
    "ANAND STOCK SCANNER PRO V10.1 | "
    "ORIGINAL V9.1 STRATEGY PRESERVED | "
    "ADVANCED TECHNICAL SCREENING | "
    "BACKTESTING EDITION"
)

st.warning(
    "Technical screening only. "
    "Signals are not guaranteed profitable. "
    "Backtesting excludes brokerage, taxes and slippage. "
    "Validate with paper trading before live use."
)
