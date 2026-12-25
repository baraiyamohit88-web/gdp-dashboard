import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
import time
import os

from datetime import datetime, date
from io import StringIO


# ==========================================
# PAGE CONFIG
# ==========================================

st.set_page_config(
    page_title="ANAND STOCK SCANNER V8.3",
    page_icon="📈",
    layout="wide"
)

st.title("ANAND STOCK SCANNER PRO V8.3")

st.subheader(
    "NIFTY 500 SMART SWING SCANNER + IPO RADAR"
)

st.info(
    "SMART RANKING | TOP 10 | BREAKOUT | "
    "EXIT ALERT | IPO MOMENTUM RADAR"
)

HISTORY_FILE = "scan_history.csv"
IPO_FILE = "ipo_watchlist.csv"
LOW_SUB_IPO_FILE = "low_sub_ipo_tracker.csv"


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


# ==========================================
# ANALYSIS
# ==========================================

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


# ==========================================
# LIQUIDITY SWEEP / BEAR TRAP
# ==========================================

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


# ==========================================
# SCAN WITH RETRY
# ==========================================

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
# IPO RADAR
# ==========================================

def load_ipo_watchlist():

    columns = [
        "Symbol",
        "Issue Price",
        "Listing Date"
    ]

    if os.path.exists(IPO_FILE):

        try:

            df = pd.read_csv(IPO_FILE)

            for col in columns:

                if col not in df.columns:
                    df[col] = None

            return df[columns]

        except Exception:
            pass

    return pd.DataFrame(columns=columns)


def save_ipo_watchlist(df):

    df.to_csv(
        IPO_FILE,
        index=False
    )


# ==========================================
# LOW-SUB IPO SURGE HELPERS (NEW TAB)
# ==========================================

LOW_SUB_COLUMNS = [
    "Symbol",
    "Subscription_x",
    "Listing_Gain_Pct",
    "Day7_Gain_Pct",
    "Day1_High",
    "Day3_Close",
    "Max_Drawdown_Pct",
    "Above_VWAP",
]


def load_low_sub_ipos():
    if os.path.exists(LOW_SUB_IPO_FILE):
        try:
            df = pd.read_csv(LOW_SUB_IPO_FILE)
            for col in LOW_SUB_COLUMNS:
                if col not in df.columns:
                    df[col] = None
            return df[LOW_SUB_COLUMNS]
        except Exception:
            pass

    return pd.DataFrame([
        {
            "Symbol": "ORIENTCABLES",
            "Subscription_x": 3.87,
            "Listing_Gain_Pct": 65.4,
            "Day7_Gain_Pct": 74.0,
            "Day1_High": 165.4,
            "Day3_Close": 174.0,
            "Max_Drawdown_Pct": -6.2,
            "Above_VWAP": True,
        },
        {
            "Symbol": "TMCTRANS",
            "Subscription_x": 1.85,
            "Listing_Gain_Pct": 9.0,
            "Day7_Gain_Pct": 16.5,
            "Day1_High": 109.0,
            "Day3_Close": 113.0,
            "Max_Drawdown_Pct": -4.5,
            "Above_VWAP": True,
        },
        {
            "Symbol": "ZETWERK",
            "Subscription_x": 1.37,
            "Listing_Gain_Pct": 5.5,
            "Day7_Gain_Pct": 8.2,
            "Day1_High": 105.5,
            "Day3_Close": 103.0,
            "Max_Drawdown_Pct": -16.8,
            "Above_VWAP": False,
        },
    ])


def save_low_sub_ipos(df):
    df.to_csv(LOW_SUB_IPO_FILE, index=False)


def evaluate_low_sub_surge(df):
    work = df.copy()
    for col in [
        "Subscription_x",
        "Listing_Gain_Pct",
        "Day7_Gain_Pct",
        "Day1_High",
        "Day3_Close",
        "Max_Drawdown_Pct",
    ]:
        work[col] = pd.to_numeric(work[col], errors="coerce").fillna(0.0)

    work["Above_VWAP"] = work["Above_VWAP"].astype(bool)
    work["Broke_Day1_High"] = work["Day3_Close"] > work["Day1_High"]

    def _tag(row):
        low_sub = 1.0 <= row["Subscription_x"] <= 5.0
        surge = (row["Listing_Gain_Pct"] >= 25.0) or (row["Day7_Gain_Pct"] >= 35.0)
        if row["Max_Drawdown_Pct"] <= -15.0:
            return "HIGH DRAWDOWN RISK"
        if low_sub and surge and row["Broke_Day1_High"] and row["Above_VWAP"]:
            return "LOW-SUB SURGE + BREAKOUT"
        if low_sub and surge:
            return "LOW-SUB SURGE WATCH"
        if row["Broke_Day1_High"] and row["Above_VWAP"]:
            return "DAY 1-3 BREAKOUT"
        return "NEUTRAL"

    work["Surge Tag"] = work.apply(_tag, axis=1)
    return work


# ==========================================
# INTRADAY VWAP
# ==========================================

def calculate_vwap(data):

    if data is None or data.empty:
        return None

    try:

        df = data.copy()

        if "Volume" not in df.columns:
            return None

        typical_price = (
            df["High"] +
            df["Low"] +
            df["Close"]
        ) / 3

        volume = df["Volume"].fillna(0)

        total_volume = volume.sum()

        if total_volume <= 0:
            return None

        vwap = (
            typical_price * volume
        ).sum() / total_volume

        return float(vwap)

    except Exception:
        return None


# ==========================================
# MARKET TREND
# ==========================================

@st.cache_data(ttl=60)
def get_market_trend():

    try:

        data = yf.download(
            "^NSEI",
            period="5d",
            interval="5m",
            progress=False,
            threads=False
        )

        if data is None or data.empty:
            return "DATA UNAVAILABLE"

        if isinstance(data.columns, pd.MultiIndex):

            data.columns = data.columns.get_level_values(0)

        close = data["Close"].dropna()

        if len(close) < 2:
            return "DATA UNAVAILABLE"

        current = float(close.iloc[-1])

        previous = float(close.iloc[-2])

        if current > previous:
            return "POSITIVE"

        elif current < previous:
            return "NEGATIVE"

        return "SIDEWAYS"

    except Exception:

        return "DATA UNAVAILABLE"


# ==========================================
# IPO ANALYSIS
# ==========================================

def analyse_ipo(symbol, issue_price, listing_date):

    try:

        ticker = symbol.strip().upper()

        if not ticker.endswith(".NS"):
            ticker += ".NS"

        daily = yf.download(
            ticker,
            period="3mo",
            interval="1d",
            auto_adjust=False,
            progress=False,
            threads=False
        )

        if daily is None or daily.empty:

            return {
                "IPO": symbol,
                "Signal": "DATA UNAVAILABLE"
            }

        if isinstance(daily.columns, pd.MultiIndex):

            daily.columns = daily.columns.get_level_values(0)

        daily = daily.dropna(
            subset=["Close", "High", "Low"]
        )

        if daily.empty:
            return None

        listing_day = pd.to_datetime(
            listing_date
        ).date()

        available_dates = pd.to_datetime(
            daily.index
        ).date

        listing_rows = daily[
            np.array(available_dates) >= listing_day
        ]

        if listing_rows.empty:

            return {
                "IPO": symbol,
                "Signal": "LISTING DATA WAIT"
            }

        day1_close = float(
            listing_rows["Close"].iloc[0]
        )

        day2_close = (
            float(listing_rows["Close"].iloc[1])
            if len(listing_rows) >= 2
            else None
        )

        day1_change = (
            (day1_close - issue_price)
            / issue_price * 100
        )

        day2_change = (
            (
                day2_close - day1_close
            ) / day1_close * 100
            if day2_close is not None
            else None
        )

        intraday = yf.download(
            ticker,
            period="5d",
            interval="5m",
            auto_adjust=False,
            progress=False,
            threads=False
        )

        if intraday is None or intraday.empty:

            return {
                "IPO": symbol,
                "Signal": "INTRADAY DATA UNAVAILABLE"
            }

        if isinstance(intraday.columns, pd.MultiIndex):

            intraday.columns = intraday.columns.get_level_values(0)

        intraday = intraday.dropna(
            subset=["Close", "High", "Low"]
        )

        if intraday.empty:
            return None

        latest_time = pd.Timestamp(
            intraday.index[-1]
        )

        now = pd.Timestamp.now(
            tz=latest_time.tz
        ) if latest_time.tz is not None else pd.Timestamp.now()

        age_minutes = (
            now - latest_time
        ).total_seconds() / 60

        if age_minutes > 90:

            data_status = "DELAYED DATA"

        else:

            data_status = "INTRADAY DATA"

        latest_session_date = latest_time.date()

        session_mask = (
            pd.to_datetime(intraday.index).date
            == latest_session_date
        )

        session_data = intraday.loc[
            session_mask
        ].copy()

        if session_data.empty:
            return None

        intraday_close = (
            intraday["Close"].astype(float)
        )

        session_close = (
            session_data["Close"].astype(float)
        )

        session_volume = (
            session_data["Volume"].fillna(0).astype(float)
        )

        current_price = float(
            session_close.iloc[-1]
        )

        vwap = calculate_vwap(
            session_data
        )

        avg_volume = float(
            session_volume.mean()
        )

        recent_volume = float(
            session_volume.tail(5).mean()
        )

        volume_ratio = (
            recent_volume / avg_volume
            if avg_volume > 0
            else 0
        )

        rsi_series = calculate_rsi(
            intraday_close
        )

        rsi = (
            float(rsi_series.iloc[-1])
            if not pd.isna(rsi_series.iloc[-1])
            else 50
        )

        ema9 = float(
            intraday_close.ewm(
                span=9,
                adjust=False
            ).mean().iloc[-1]
        )

        ema21 = float(
            intraday_close.ewm(
                span=21,
                adjust=False
            ).mean().iloc[-1]
        )

        momentum = (
            (
                intraday_close.iloc[-1]
                - intraday_close.iloc[-6]
            )
            / intraday_close.iloc[-6]
        ) * 100 if len(intraday_close) >= 6 else 0

        market_trend = get_market_trend()

        score = 0

        if vwap is not None:

            if current_price > vwap:
                score += 20

            elif current_price >= vwap * 0.995:
                score += 10

        if current_price > ema9:
            score += 10

        if ema9 > ema21:
            score += 10

        if volume_ratio >= 2:
            score += 15

        elif volume_ratio >= 1.5:
            score += 12

        elif volume_ratio >= 1.2:
            score += 8

        if 55 <= rsi <= 70:
            score += 15

        elif 50 <= rsi < 55:
            score += 10

        elif 45 <= rsi < 50:
            score += 5

        if momentum >= 2:
            score += 15

        elif momentum >= 1:
            score += 10

        elif momentum > 0:
            score += 5

        if market_trend == "POSITIVE":
            score += 5

        if day2_change is not None:

            if day2_change > 2:
                score += 10

            elif day2_change > 0:
                score += 5

        entry = current_price

        recent_low = float(
            session_data["Low"].tail(12).min()
        )

        stop = min(
            recent_low,
            current_price * 0.97
        )

        risk = current_price - stop

        if risk > 0:

            target1 = current_price + risk * 2

            target2 = current_price + risk * 3

        else:

            target1 = np.nan

            target2 = np.nan

        if data_status == "DELAYED DATA":

            signal = "WAIT - DELAYED DATA"

        elif score >= 80:

            signal = "STRONG BUY WATCH"

        elif score >= 70:

            signal = "BUY WATCH"

        elif score >= 55:

            signal = "WAIT"

        else:

            signal = "AVOID"

        if score >= 80 and momentum > 0:

            short_term = "STRONG"

        elif score >= 65:

            short_term = "MODERATE"

        else:

            short_term = "WEAK"

        if (
            score >= 80
            and day2_change is not None
            and day2_change > 0
        ):

            swing = "STRONG"

        elif score >= 65:

            swing = "WATCH"

        else:

            swing = "WEAK"

        return {

            "IPO": symbol,

            "Issue Price": round(issue_price, 2),

            "Listing Date": str(listing_date),

            "Current Price": round(current_price, 2),

            "Listing Change %": round(day1_change, 2),

            "Day 2 Change %": (
                round(day2_change, 2)
                if day2_change is not None
                else None
            ),

            "VWAP": (
                round(vwap, 2)
                if vwap is not None
                else None
            ),

            "Volume Ratio": round(volume_ratio, 2),

            "RSI": round(rsi, 2),

            "Momentum %": round(momentum, 2),

            "Market": market_trend,

            "Entry": round(entry, 2),

            "Stop Loss": round(stop, 2),

            "Target 1": round(target1, 2),

            "Target 2": round(target2, 2),

            "Score": score,

            "Short Term": short_term,

            "Swing": swing,

            "Signal": signal,

            "Data Status": data_status

        }

    except Exception as e:

        return {
            "IPO": symbol,
            "Signal": "ANALYSIS ERROR",
            "Error": str(e)
        }


# ==========================================
# TABS (1 EXTRA TAB ADDED)
# ==========================================

tab_original, tab_sweep, tab_ipo, tab_low_sub = st.tabs([
    "📊 Original V8.2 Scanner",
    "🪤 Liquidity Sweep (Top 10)",
    "🚀 IPO RADAR",
    "⚡ Low-Sub IPO Surge"
])


# ==========================================
# ORIGINAL SCANNER TAB
# ==========================================

with tab_original:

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

            top10 = (
                df.sort_values(
                    ["Smart Score", "Volume Ratio"],
                    ascending=[False, False]
                )
                .head(10)
                .reset_index(drop=True)
            )

            st.subheader("MARKET SUMMARY")

            a, b, c, d = st.columns(4)

            a.metric("BUY", len(buy))

            b.metric("BREAKOUT", len(breakout))

            c.metric("WATCH", len(watch))

            d.metric("EXIT", len(exits))

            st.subheader("SCAN STATUS")

            x, y, z, w = st.columns(4)

            x.metric("UNIVERSE", total)

            y.metric("ANALYSED", len(df))

            z.metric("MISSING", len(missing))

            w.metric("RETRY SUCCESS", retry_count)

            st.subheader(
                "🏆 TOP 10 SMART RANKING"
            )

            st.dataframe(
                top10,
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

            st.subheader("🔴 50 EMA EXIT ALERT")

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

            st.subheader("⚪ AVOID STOCKS")

            st.dataframe(
                avoid,
                use_container_width=True,
                hide_index=True
            )

            st.subheader("MISSING STOCKS")

            st.dataframe(
                missing,
                use_container_width=True,
                hide_index=True
            )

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


# ==========================================
# LIQUIDITY SWEEP TAB
# ==========================================

with tab_sweep:

    st.subheader(
        "🪤 LIQUIDITY SWEEP / BEAR TRAP — TOP 10"
    )

    st.caption(
        "52W High ની નજીક failed breakout / pullback પછી reclaim થતા સ્ટોક્સ."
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
            "પહેલા Original Scannerમાં Scan ચલાવો."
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


# ==========================================
# IPO RADAR TAB
# ==========================================

with tab_ipo:

    st.title("🚀 IPO RADAR")

    st.info(
        "NEW LISTED IPO | LIVE MOMENTUM | "
        "VWAP | VOLUME | BREAKOUT"
    )

    st.caption(
        "IPOની વિગતો ઉમેરો અને Listing પછીના "
        "Price Actionનું વિશ્લેષણ કરો."
    )

    st.subheader("➕ ADD NEW LISTED IPO")

    with st.form("add_ipo_form"):

        col1, col2, col3 = st.columns(3)

        ipo_symbol = col1.text_input(
            "NSE Symbol",
            placeholder="Example: ABC"
        )

        ipo_issue_price = col2.number_input(
            "Issue Price",
            min_value=0.01,
            value=100.0,
            step=1.0
        )

        ipo_listing_date = col3.date_input(
            "Listing Date",
            value=date.today()
        )

        add_ipo = st.form_submit_button(
            "ADD IPO",
            use_container_width=True
        )

        if add_ipo:

            if not ipo_symbol.strip():

                st.error("IPO Symbol જરૂરી છે.")

            else:

                watchlist = load_ipo_watchlist()

                new_row = pd.DataFrame([{

                    "Symbol": ipo_symbol.strip().upper(),

                    "Issue Price": ipo_issue_price,

                    "Listing Date": str(ipo_listing_date)

                }])

                watchlist = watchlist[
                    watchlist["Symbol"].astype(str).str.upper()
                    != ipo_symbol.strip().upper()
                ]

                watchlist = pd.concat(
                    [watchlist, new_row],
                    ignore_index=True
                )

                save_ipo_watchlist(watchlist)

                st.success(
                    f"{ipo_symbol.upper()} IPO ઉમેરાયો."
                )

                st.rerun()

    st.divider()

    st.subheader("📋 IPO WATCHLIST")

    ipo_list = load_ipo_watchlist()

    if ipo_list.empty:

        st.warning(
            "હજુ કોઈ IPO ઉમેરાયેલો નથી. "
            "ઉપરના ફોર્મમાં IPOની વિગતો ઉમેરો."
        )

    else:

        st.dataframe(
            ipo_list,
            use_container_width=True,
            hide_index=True
        )

        if st.button(
            "DELETE ALL IPO WATCHLIST",
            type="secondary"
        ):

            save_ipo_watchlist(
                pd.DataFrame(
                    columns=[
                        "Symbol",
                        "Issue Price",
                        "Listing Date"
                    ]
                )
            )

            st.rerun()

        st.divider()

        if st.button(
            "🚀 SCAN ALL IPOs",
            type="primary",
            use_container_width=True
        ):

            ipo_results = []

            progress = st.progress(0)

            status = st.empty()

            total_ipo = len(ipo_list)

            for index, row in ipo_list.iterrows():

                status.write(
                    f"Analysing {row['Symbol']}..."
                )

                result = analyse_ipo(
                    str(row["Symbol"]),
                    float(row["Issue Price"]),
                    str(row["Listing Date"])
                )

                if result:

                    ipo_results.append(result)

                progress.progress(
                    (index + 1) / total_ipo
                )

                time.sleep(0.3)

            progress.empty()

            status.empty()

            result_df = pd.DataFrame(
                ipo_results
            )

            st.session_state["ipo_results"] = result_df

            st.success(
                "IPO Scan Completed!"
            )

        if "ipo_results" in st.session_state:

            result_df = st.session_state[
                "ipo_results"
            ]

            if not result_df.empty:

                st.subheader(
                    "🏆 IPO MOMENTUM RESULTS"
                )

                if "Score" in result_df.columns:

                    valid_results = result_df[
                        result_df["Score"].notna()
                    ].copy()

                    valid_results = valid_results.sort_values(
                        "Score",
                        ascending=False
                    )

                    st.dataframe(
                        valid_results,
                        use_container_width=True,
                        hide_index=True
                    )

                else:

                    st.dataframe(
                        result_df,
                        use_container_width=True,
                        hide_index=True
                    )

                if "Score" in result_df.columns:

                    candidates = result_df[
                        result_df["Score"].notna()
                        & result_df["Signal"].isin([
                            "STRONG BUY WATCH",
                            "BUY WATCH"
                        ])
                    ]

                    st.divider()

                    st.subheader(
                        "⭐ TODAY'S BEST IPO CANDIDATES"
                    )

                    if not candidates.empty:

                        best = candidates.sort_values(
                            "Score",
                            ascending=False
                        ).iloc[0]

                        st.success(
                            f"BEST CANDIDATE: "
                            f"{best['IPO']} | "
                            f"Score: {best['Score']}/100"
                        )

                        a, b, c, d = st.columns(4)

                        a.metric(
                            "Current Price",
                            best["Current Price"]
                        )

                        b.metric(
                            "Entry",
                            best["Entry"]
                        )

                        c.metric(
                            "Stop Loss",
                            best["Stop Loss"]
                        )

                        d.metric(
                            "Target 1",
                            best["Target 1"]
                        )

                    else:

                        st.warning(
                            "હાલમાં કોઈ મજબૂત BUY WATCH ઉમેદવાર મળ્યો નથી."
                        )

                st.divider()

                st.subheader(
                    "⚡ SHORT TERM OPPORTUNITY (5–7 DAYS)"
                )

                if "Short Term" in result_df.columns:

                    short_df = result_df[
                        result_df["Short Term"].isin([
                            "STRONG",
                            "MODERATE"
                        ])
                    ]

                    st.dataframe(
                        short_df,
                        use_container_width=True,
                        hide_index=True
                    )

                st.divider()

                st.subheader(
                    "📈 SWING OPPORTUNITY (15–30 DAYS)"
                )

                if "Swing" in result_df.columns:

                    swing_df = result_df[
                        result_df["Swing"].isin([
                            "STRONG",
                            "WATCH"
                        ])
                    ]

                    st.dataframe(
                        swing_df,
                        use_container_width=True,
                        hide_index=True
                    )

                st.download_button(
                    "DOWNLOAD IPO RADAR REPORT",
                    result_df.to_csv(
                        index=False
                    ).encode("utf-8-sig"),
                    "ANAND_IPO_RADAR.csv",
                    "text/csv"
                )

    st.divider()

    st.warning(
        "મહત્વપૂર્ણ: yfinanceનું Intraday Data "
        "વાસ્તવિક સમયનું હોવાની ખાતરી નથી. "
        "Data Status તપાસ્યા વગર ટ્રેડિંગ નિર્ણય ન લો. "
        "Delivery Data અહીં ઉપલબ્ધ ન હોવાથી "
        "તેનો અંદાજ લગાવવામાં આવતો નથી."
    )


# ==========================================
# NEW TAB: LOW-SUB IPO SURGE
# ==========================================

with tab_low_sub:

    st.subheader("⚡ LOW-SUB IPO SURGE (MAINBOARD)")
    st.caption(
        "1x–5x Subscription છતાં Listing/Day-7 Surge અને Day 1–3 Breakout તપાસવા માટે."
    )

    with st.form("add_low_sub_form"):
        c1, c2, c3, c4 = st.columns(4)
        ls_sym = c1.text_input("Symbol", placeholder="Example: ORIENTCABLES")
        ls_sub = c2.number_input("Subscription (x)", min_value=0.0, value=2.5, step=0.1)
        ls_lg = c3.number_input("Listing Gain %", value=12.0, step=1.0)
        ls_d7 = c4.number_input("Day 7 Gain %", value=18.0, step=1.0)

        c5, c6, c7, c8 = st.columns(4)
        ls_d1h = c5.number_input("Day 1 High", min_value=0.0, value=112.0, step=1.0)
        ls_d3c = c6.number_input("Day 3 Close", min_value=0.0, value=116.0, step=1.0)
        ls_dd = c7.number_input("Max Drawdown %", value=-6.0, step=1.0)
        ls_vwap = c8.checkbox("Above VWAP", value=True)

        if st.form_submit_button("SAVE LOW-SUB IPO", use_container_width=True):
            if not ls_sym.strip():
                st.error("Symbol જરૂરી છે.")
            else:
                cur_df = load_low_sub_ipos()
                new_rec = pd.DataFrame([{
                    "Symbol": ls_sym.strip().upper(),
                    "Subscription_x": ls_sub,
                    "Listing_Gain_Pct": ls_lg,
                    "Day7_Gain_Pct": ls_d7,
                    "Day1_High": ls_d1h,
                    "Day3_Close": ls_d3c,
                    "Max_Drawdown_Pct": ls_dd,
                    "Above_VWAP": ls_vwap,
                }])
                cur_df = cur_df[
                    cur_df["Symbol"].astype(str).str.upper() != ls_sym.strip().upper()
                ]
                cur_df = pd.concat([cur_df, new_rec], ignore_index=True)
                save_low_sub_ipos(cur_df)
                st.success(f"{ls_sym.upper()} સેવ થયો.")
                st.rerun()

    ls_df = evaluate_low_sub_surge(load_low_sub_ipos())
    st.dataframe(ls_df, use_container_width=True, hide_index=True)

    st.download_button(
        "DOWNLOAD LOW-SUB IPO REPORT",
        ls_df.to_csv(index=False).encode("utf-8-sig"),
        "ANAND_LOW_SUB_IPO_SURGE.csv",
        "text/csv"
    )


# ==========================================
# FOOTER
# ==========================================

st.caption(
    "ANAND STOCK SCANNER PRO V8.3 | "
    "Technical Screening Only | "
    "IPO RADAR"
)
