import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
import time
import os
import json
import warnings

from datetime import datetime, date, timedelta
from io import StringIO

warnings.filterwarnings("ignore")

# =========================================================
# CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="ANAND STOCK SCANNER PRO V9.0",
    page_icon="📈",
    layout="wide"
)

HISTORY_FILE = "scan_history.csv"
IPO_FILE = "ipo_watchlist.csv"

NIFTY_URLS = [
    "https://archives.nseindia.com/content/indices/ind_nifty500list.csv",
    "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv"
]

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json,text/html,*/*",
    "Referer": "https://www.nseindia.com/"
}

# =========================================================
# BLACK DASHBOARD
# =========================================================

st.markdown("""
<style>

.stApp {
    background-color: #080D18;
    color: #FFFFFF;
}

section[data-testid="stSidebar"] {
    background-color: #101827;
}

h1, h2, h3, h4 {
    color: #FFFFFF !important;
}

p, label, span {
    color: #DCE3F0;
}

div[data-testid="stMetric"] {
    background: #111C2E;
    border: 1px solid #263750;
    padding: 15px;
    border-radius: 12px;
}

div[data-testid="stDataFrame"] {
    border: 1px solid #263750;
    border-radius: 10px;
}

.stButton button {
    background-color: #1769AA;
    color: white;
    border-radius: 8px;
    font-weight: bold;
}

div[data-testid="stTabs"] button {
    font-weight: bold;
}

</style>
""", unsafe_allow_html=True)


st.title("📈 ANAND STOCK SCANNER PRO V9.0")

st.caption(
    "MASTER SCANNER | PRE-BREAKOUT | "
    "LIQUIDITY SWEEP | IPO INTELLIGENCE"
)

# =========================================================
# COMMON FUNCTIONS
# =========================================================

def safe_float(value, default=np.nan):

    try:

        result = float(value)

        if np.isfinite(result):
            return result

        return default

    except Exception:

        return default


def clean_columns(df):

    if df is None or df.empty:
        return df

    df = df.copy()

    if isinstance(df.columns, pd.MultiIndex):

        df.columns = df.columns.get_level_values(0)

    df = df.loc[:, ~df.columns.duplicated()]

    return df


def normalize_data(df):

    if df is None or df.empty:
        return None

    df = clean_columns(df)

    required = [
        "Close",
        "High",
        "Low",
        "Volume"
    ]

    if not all(c in df.columns for c in required):
        return None

    df = df.copy()

    for col in required:

        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        )

    df = df.dropna(
        subset=["Close", "High", "Low"]
    )

    df = df[df["Close"] > 0]

    return df if not df.empty else None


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


def calculate_vwap(data):

    if data is None or data.empty:
        return np.nan

    try:

        typical = (
            data["High"]
            + data["Low"]
            + data["Close"]
        ) / 3

        volume = data["Volume"].fillna(0)

        total = volume.sum()

        if total <= 0:
            return np.nan

        return float(
            (typical * volume).sum() / total
        )

    except Exception:

        return np.nan


def download_stock(symbol, period="2y", interval="1d"):

    try:

        data = yf.download(
            symbol,
            period=period,
            interval=interval,
            auto_adjust=True,
            progress=False,
            threads=False,
            timeout=25
        )

        return normalize_data(data)

    except Exception:

        return None


# =========================================================
# STOCK UNIVERSE
# =========================================================

@st.cache_data(ttl=86400)
def get_stocks():

    for url in NIFTY_URLS:

        try:

            response = requests.get(
                url,
                headers=HEADERS,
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

    raise ValueError(
        "NIFTY 500 stock list unavailable."
    )


# =========================================================
# ORIGINAL MASTER STRATEGY
# IMPORTANT: ORIGINAL FORMULAS PRESERVED
# =========================================================

def analyse(symbol, data):

    try:

        data = normalize_data(data)

        if data is None or len(data) < 252:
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

        if not np.isfinite([rsi, e21, e50, d50, d200]).all():
            return None

        # ORIGINAL TREND SCORE

        trend_score = 0

        if price > d200:
            trend_score += 15

        if d50 > d200:
            trend_score += 15

        # ORIGINAL RSI SCORE

        rsi_score = 0

        if 50 <= rsi <= 65:
            rsi_score = 20

        elif 45 <= rsi < 50 or 65 < rsi <= 70:
            rsi_score = 12

        elif 40 <= rsi < 45:
            rsi_score = 5

        # ORIGINAL VOLUME SCORE

        volume_score = 0

        if volume_ratio >= 2:
            volume_score = 20

        elif volume_ratio >= 1.5:
            volume_score = 15

        elif volume_ratio >= 1.2:
            volume_score = 10

        elif volume_ratio >= 1:
            volume_score = 5

        # ORIGINAL BREAKOUT

        breakout = (
            price > previous_high
            and volume_ratio >= 1.2
        )

        breakout_score = 20 if breakout else 0

        # ORIGINAL EMA SCORE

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


# =========================================================
# PRE-BREAKOUT INTELLIGENCE ENGINE
# =========================================================

def analyse_prebreakout(symbol, data, benchmark=None):

    try:

        data = normalize_data(data)

        if data is None or len(data) < 100:
            return None

        close = data["Close"]

        high = data["High"]

        low = data["Low"]

        volume = data["Volume"].fillna(0)

        price = float(close.iloc[-1])

        # Trend

        ema21 = close.ewm(
            span=21,
            adjust=False
        ).mean()

        ema50 = close.ewm(
            span=50,
            adjust=False
        ).mean()

        dma200 = close.rolling(200).mean()

        trend_score = 0

        if price > ema21.iloc[-1]:
            trend_score += 5

        if ema21.iloc[-1] > ema50.iloc[-1]:
            trend_score += 7

        if len(close) >= 200:

            if price > dma200.iloc[-1]:
                trend_score += 8

        else:

            if price > ema50.iloc[-1]:
                trend_score += 4

        # Relative Strength

        rs_score = 0

        stock_return = (
            price / float(close.iloc[-21]) - 1
        ) * 100

        if benchmark is not None:

            benchmark = benchmark.dropna()

            if len(benchmark) >= 21:

                market_return = (
                    float(benchmark.iloc[-1])
                    / float(benchmark.iloc[-21])
                    - 1
                ) * 100

                relative_strength = (
                    stock_return - market_return
                )

                if relative_strength >= 5:
                    rs_score = 20

                elif relative_strength >= 2:
                    rs_score = 15

                elif relative_strength > 0:
                    rs_score = 10

                elif relative_strength >= -2:
                    rs_score = 5

        # Volatility Contraction

        atr = (
            high - low
        ).rolling(14).mean()

        atr_pct = (
            atr / close
        ) * 100

        contraction_score = 0

        if len(atr_pct.dropna()) >= 40:

            current_atr = float(
                atr_pct.iloc[-10:].mean()
            )

            previous_atr = float(
                atr_pct.iloc[-40:-10].mean()
            )

            if previous_atr > 0:

                contraction = (
                    current_atr / previous_atr
                )

                if contraction <= 0.65:
                    contraction_score = 15

                elif contraction <= 0.80:
                    contraction_score = 12

                elif contraction <= 0.95:
                    contraction_score = 7

        # Volume Dry-up

        volume_score = 0

        avg20 = float(
            volume.tail(20).mean()
        )

        avg60 = float(
            volume.tail(60).mean()
        )

        if avg60 > 0:

            ratio = avg20 / avg60

            if 0.45 <= ratio <= 0.80:
                volume_score = 10

            elif ratio < 0.45:
                volume_score = 5

        # Resistance Pressure

        resistance = float(
            high.iloc[-61:-1].max()
        )

        resistance_distance = (
            (resistance - price) / resistance
        ) * 100 if resistance > 0 else 999

        resistance_score = 0

        if 0 <= resistance_distance <= 2:
            resistance_score = 15

        elif resistance_distance <= 4:
            resistance_score = 10

        elif resistance_distance <= 7:
            resistance_score = 5

        # Accumulation

        accumulation_score = 0

        recent_low = float(
            low.tail(20).min()
        )

        previous_low = float(
            low.iloc[-40:-20].min()
        )

        if recent_low > previous_low:
            accumulation_score += 7

        if close.iloc[-1] > close.iloc[-5]:
            accumulation_score += 5

        up_volume = volume[
            close.diff() > 0
        ].tail(20).mean()

        down_volume = volume[
            close.diff() < 0
        ].tail(20).mean()

        if pd.notna(up_volume) and pd.notna(down_volume):

            if up_volume > down_volume:
                accumulation_score += 8

        score = min(
            100,
            trend_score
            + rs_score
            + contraction_score
            + volume_score
            + resistance_score
            + accumulation_score
        )

        if score < 45:
            return None

        risk_stop = min(
            float(low.tail(20).min()),
            price * 0.97
        )

        if risk_stop >= price:
            return None

        risk = price - risk_stop

        target1 = price + 2 * risk

        target2 = price + 3 * risk

        if score >= 80:
            status = "HIGH READINESS"

        elif score >= 65:
            status = "STRONG WATCH"

        else:
            status = "EARLY WATCH"

        return {

            "Stock": symbol.replace(".NS", ""),
            "CMP": round(price, 2),
            "Entry": round(price, 2),
            "Stop Loss": round(risk_stop, 2),
            "Target 1": round(target1, 2),
            "Target 2": round(target2, 2),
            "Trend Score": trend_score,
            "Relative Strength": rs_score,
            "Contraction": contraction_score,
            "Volume Dry-up": volume_score,
            "Resistance": resistance_score,
            "Accumulation": accumulation_score,
            "Research Score": score,
            "Status": status

        }

    except Exception:

        return None


# =========================================================
# LIQUIDITY SWEEP ENGINE
# =========================================================

def analyse_liquidity_sweep(symbol, data):

    try:

        data = normalize_data(data)

        if data is None or len(data) < 60:
            return None

        close = data["Close"]

        high = data["High"]

        low = data["Low"]

        volume = data["Volume"].fillna(0)

        price = float(close.iloc[-1])

        previous_high = float(
            high.iloc[-21:-1].max()
        )

        previous_low = float(
            low.iloc[-21:-1].min()
        )

        recent_high = float(
            high.tail(20).max()
        )

        recent_low = float(
            low.tail(20).min()
        )

        avg_volume = float(
            volume.tail(20).mean()
        )

        volume_ratio = (
            float(volume.iloc[-1] / avg_volume)
            if avg_volume > 0 else 0
        )

        ema20 = float(
            close.ewm(
                span=20,
                adjust=False
            ).mean().iloc[-1]
        )

        candle_range = max(
            float(high.iloc[-1] - low.iloc[-1]),
            1e-9
        )

        lower_wick = (
            min(price, float(data["Open"].iloc[-1]))
            - float(low.iloc[-1])
            if "Open" in data.columns
            else price - float(low.iloc[-1])
        )

        upper_wick = (
            float(high.iloc[-1])
            - max(
                price,
                float(data["Open"].iloc[-1])
            )
            if "Open" in data.columns
            else float(high.iloc[-1]) - price
        )

        lower_ratio = max(
            0,
            lower_wick / candle_range
        )

        upper_ratio = max(
            0,
            upper_wick / candle_range
        )

        # Bullish liquidity sweep

        bullish_sweep = (
            float(low.iloc[-1]) < previous_low
            and price > previous_low
        )

        bullish_reclaim = (
            price > previous_low
            and price > ema20
        )

        # Bearish liquidity sweep

        bearish_sweep = (
            float(high.iloc[-1]) > previous_high
            and price < previous_high
        )

        bearish_rejection = (
            price < previous_high
            and upper_ratio >= 0.30
        )

        score = 0

        setup = None

        if bullish_sweep:

            score += 35

            if bullish_reclaim:
                score += 25

            if lower_ratio >= 0.35:
                score += 15

            if volume_ratio >= 1.2:
                score += 15

            if price > ema20:
                score += 10

            setup = "BULLISH LIQUIDITY SWEEP"

        elif bearish_sweep:

            score += 35

            if bearish_rejection:
                score += 25

            if upper_ratio >= 0.35:
                score += 15

            if volume_ratio >= 1.2:
                score += 15

            if price < ema20:
                score += 10

            setup = "BEARISH LIQUIDITY SWEEP"

        else:

            return None

        if setup == "BULLISH LIQUIDITY SWEEP":

            stop = recent_low

            risk = price - stop

            if risk <= 0:
                return None

            target1 = price + 2 * risk

            target2 = price + 3 * risk

            status = (
                "RECLAIM CONFIRMED"
                if bullish_reclaim
                else "WAIT FOR CONFIRMATION"
            )

        else:

            stop = recent_high

            risk = stop - price

            if risk <= 0:
                return None

            target1 = price - 2 * risk

            target2 = price - 3 * risk

            status = "BEARISH REJECTION"

        return {

            "Stock": symbol.replace(".NS", ""),
            "Setup": setup,
            "CMP": round(price, 2),
            "Entry": round(price, 2),
            "Stop Loss": round(stop, 2),
            "Target 1": round(target1, 2),
            "Target 2": round(target2, 2),
            "Volume Ratio": round(volume_ratio, 2),
            "Sweep Score": score,
            "Status": status

        }

    except Exception:

        return None


# =========================================================
# NIFTY BENCHMARK
# =========================================================

@st.cache_data(ttl=300)
def get_benchmark():

    try:

        data = yf.download(
            "^NSEI",
            period="1y",
            interval="1d",
            progress=False,
            threads=False
        )

        data = clean_columns(data)

        if data is None or data.empty:
            return None

        return data["Close"].dropna()

    except Exception:

        return None


# =========================================================
# FULL NIFTY SCAN
# =========================================================

def scan_market():

    stocks = get_stocks()

    benchmark = get_benchmark()

    original_results = []

    prebreakout_results = []

    sweep_results = []

    missing = []

    total = len(stocks)

    progress = st.progress(0)

    status = st.empty()

    raw_data_map = {}

    for index, symbol in enumerate(stocks):

        data = download_stock(
            symbol,
            period="2y"
        )

        if data is None:

            missing.append(symbol)

        else:

            raw_data_map[symbol] = data

            original = analyse(
                symbol,
                data
            )

            if original:
                original_results.append(original)

            pre = analyse_prebreakout(
                symbol,
                data,
                benchmark
            )

            if pre:
                prebreakout_results.append(pre)

            sweep = analyse_liquidity_sweep(
                symbol,
                data
            )

            if sweep:
                sweep_results.append(sweep)

        completed = index + 1

        progress.progress(
            completed / total
        )

        status.write(
            f"Scanning {completed}/{total} | "
            f"Valid {len(original_results)}"
        )

        time.sleep(0.15)

    progress.empty()

    status.empty()

    return {

        "original": pd.DataFrame(original_results),

        "prebreakout": pd.DataFrame(prebreakout_results),

        "sweep": pd.DataFrame(sweep_results),

        "missing": pd.DataFrame({
            "Missing Stock": missing
        }),

        "raw": raw_data_map,

        "total": total

    }


# =========================================================
# HISTORY
# =========================================================

def save_history(df):

    if df is None or df.empty:
        return

    history = df.copy()

    history["Scan Date"] = datetime.now().strftime(
        "%Y-%m-%d %H:%M"
    )

    if os.path.exists(HISTORY_FILE):

        try:

            old = pd.read_csv(HISTORY_FILE)

            history = pd.concat(
                [old, history],
                ignore_index=True
            )

        except Exception:

            pass

    history.to_csv(
        HISTORY_FILE,
        index=False
    )


# =========================================================
# IPO WATCHLIST
# =========================================================

IPO_COLUMNS = [
    "Symbol",
    "Issue Price",
    "Listing Date",
    "Subscription",
    "QIB",
    "NII",
    "Retail"
]


def load_ipo_watchlist():

    if os.path.exists(IPO_FILE):

        try:

            df = pd.read_csv(IPO_FILE)

            for col in IPO_COLUMNS:

                if col not in df.columns:
                    df[col] = np.nan

            return df[IPO_COLUMNS]

        except Exception:

            pass

    return pd.DataFrame(
        columns=IPO_COLUMNS
    )


def save_ipo_watchlist(df):

    df.to_csv(
        IPO_FILE,
        index=False
    )


# =========================================================
# AUTOMATIC IPO DISCOVERY
# =========================================================

@st.cache_data(ttl=1800)
def discover_nse_ipos():

    discovered = []

    session = requests.Session()

    try:

        session.get(
            "https://www.nseindia.com",
            headers=HEADERS,
            timeout=15
        )

        endpoints = [

            "https://www.nseindia.com/api/ipo-current-issues?index=ipo-current-issues",

            "https://www.nseindia.com/api/ipo-current-issues?index=ipo-upcoming-issues"

        ]

        for endpoint in endpoints:

            try:

                response = session.get(
                    endpoint,
                    headers=HEADERS,
                    timeout=20
                )

                response.raise_for_status()

                payload = response.json()

                records = (
                    payload
                    if isinstance(payload, list)
                    else payload.get("data", [])
                )

                for item in records:

                    if not isinstance(item, dict):
                        continue

                    symbol = (
                        item.get("symbol")
                        or item.get("SYMBOL")
                        or item.get("companySymbol")
                    )

                    if not symbol:
                        continue

                    discovered.append({

                        "Symbol": str(symbol).strip().upper(),

                        "Issue Price": np.nan,

                        "Listing Date": None,

                        "Subscription": np.nan,

                        "QIB": np.nan,

                        "NII": np.nan,

                        "Retail": np.nan

                    })

            except Exception:

                continue

    except Exception:

        pass

    if not discovered:

        return pd.DataFrame(
            columns=IPO_COLUMNS
        )

    result = pd.DataFrame(discovered)

    return result.drop_duplicates(
        subset=["Symbol"]
    )


# =========================================================
# IPO MOMENTUM ANALYSIS
# =========================================================

def analyse_ipo(row):

    try:

        symbol = str(row["Symbol"]).strip().upper()

        ticker = (
            symbol
            if symbol.endswith(".NS")
            else symbol + ".NS"
        )

        data = download_stock(
            ticker,
            period="6mo"
        )

        if data is None or len(data) < 30:

            return {

                "IPO": symbol,

                "Signal": "DATA UNAVAILABLE"

            }

        close = data["Close"]

        high = data["High"]

        low = data["Low"]

        volume = data["Volume"].fillna(0)

        price = float(close.iloc[-1])

        # VWAP of latest trading session

        latest_date = data.index[-1].date()

        session = data[
            pd.Index(data.index.date) == latest_date
        ]

        vwap = calculate_vwap(session)

        # EMA

        ema9 = float(
            close.ewm(
                span=9,
                adjust=False
            ).mean().iloc[-1]
        )

        ema21 = float(
            close.ewm(
                span=21,
                adjust=False
            ).mean().iloc[-1]
        )

        # RSI

        rsi = float(
            calculate_rsi(close).iloc[-1]
        )

        if not np.isfinite(rsi):
            rsi = 50

        # Volume

        avg_volume = float(
            volume.tail(20).mean()
        )

        volume_ratio = (
            float(volume.iloc[-1] / avg_volume)
            if avg_volume > 0 else 0
        )

        # Momentum

        momentum = (

            (
                price / float(close.iloc[-6]) - 1
            ) * 100

            if len(close) >= 6

            else 0

        )

        # Relative Strength

        benchmark = get_benchmark()

        rs_score = 0

        if benchmark is not None and len(benchmark) >= 21:

            market_return = (
                float(benchmark.iloc[-1])
                / float(benchmark.iloc[-21])
                - 1
            ) * 100

            stock_return = (
                price / float(close.iloc[-21])
                - 1
            ) * 100

            rs = stock_return - market_return

            if rs >= 5:
                rs_score = 15

            elif rs >= 2:
                rs_score = 10

            elif rs > 0:
                rs_score = 5

        # Breakout

        resistance = float(
            high.iloc[-21:-1].max()
        )

        breakout = price > resistance

        # Score

        score = 0

        reasons = []

        if np.isfinite(vwap):

            if price > vwap:

                score += 15

                reasons.append("Above VWAP")

            elif price >= vwap * 0.995:

                score += 7

        if price > ema9:

            score += 10

            reasons.append("Above EMA9")

        if ema9 > ema21:

            score += 10

            reasons.append("EMA Bullish")

        if volume_ratio >= 2:

            score += 15

            reasons.append("Strong Volume")

        elif volume_ratio >= 1.5:

            score += 12

        elif volume_ratio >= 1.2:

            score += 8

        if 55 <= rsi <= 70:

            score += 15

            reasons.append("Healthy RSI")

        elif 50 <= rsi < 55:

            score += 10

        elif 45 <= rsi < 50:

            score += 5

        if momentum >= 2:

            score += 15

            reasons.append("Strong Momentum")

        elif momentum >= 1:

            score += 10

        elif momentum > 0:

            score += 5

        score += rs_score

        if breakout:

            score += 10

            reasons.append("Breakout")

        score = min(score, 100)

        # Risk

        recent_low = float(
            low.tail(12).min()
        )

        stop = min(
            recent_low,
            price * 0.97
        )

        risk = price - stop

        if risk > 0:

            target1 = price + 2 * risk

            target2 = price + 3 * risk

        else:

            target1 = np.nan

            target2 = np.nan

        # Listing Information

        issue_price = safe_float(
            row.get("Issue Price")
        )

        subscription = safe_float(
            row.get("Subscription")
        )

        listing_date = row.get("Listing Date")

        listing_gain = np.nan

        if np.isfinite(issue_price) and issue_price > 0:

            listing_gain = (
                (price / issue_price) - 1
            ) * 100

        # Signal

        if score >= 80:

            signal = "STRONG MOMENTUM"

        elif score >= 70:

            signal = "BUY WATCH"

        elif score >= 55:

            signal = "WATCH"

        else:

            signal = "WEAK"

        if score >= 80 and momentum > 0:

            short_term = "STRONG"

        elif score >= 65:

            short_term = "MODERATE"

        else:

            short_term = "WEAK"

        if breakout and score >= 70:

            category = "BREAKOUT"

        elif score >= 70:

            category = "ACCUMULATION / MOMENTUM"

        else:

            category = "EARLY WATCH"

        return {

            "IPO": symbol,

            "CMP": round(price, 2),

            "Issue Price": issue_price,

            "Listing Date": listing_date,

            "Subscription": subscription,

            "Listing Return %": (
                round(listing_gain, 2)
                if np.isfinite(listing_gain)
                else np.nan
            ),

            "VWAP": (
                round(vwap, 2)
                if np.isfinite(vwap)
                else np.nan
            ),

            "EMA 9": round(ema9, 2),

            "EMA 21": round(ema21, 2),

            "RSI": round(rsi, 2),

            "Volume Ratio": round(volume_ratio, 2),

            "Momentum %": round(momentum, 2),

            "Entry": round(price, 2),

            "Stop Loss": round(stop, 2),

            "Target 1": round(target1, 2),

            "Target 2": round(target2, 2),

            "Score": score,

            "Category": category,

            "Short Term": short_term,

            "Reason": ", ".join(reasons),

            "Signal": signal,

            "Data Status": "DAILY DATA"

        }

    except Exception as e:

        return {

            "IPO": str(row.get("Symbol", "")),

            "Signal": "ANALYSIS ERROR",

            "Error": str(e)

        }


# =========================================================
# TABS
# =========================================================

tab1, tab2, tab3 = st.tabs([

    "📊 MASTER SCANNER",

    "🪤 LIQUIDITY SWEEP",

    "🚀 IPO RADAR"

])


# =========================================================
# TAB 1
# =========================================================

with tab1:

    st.header("MASTER STOCK INTELLIGENCE")

    st.caption(
        "Original Master Strategy + Independent Pre-Breakout Engine"
    )

    if st.button(
        "🚀 SCAN FULL NIFTY 500",
        type="primary",
        use_container_width=True
    ):

        try:

            with st.spinner(
                "Analysing NIFTY 500..."
            ):

                results = scan_market()

            st.session_state["v9_data"] = results

            save_history(
                results["original"]
            )

            st.success(
                "NIFTY 500 Analysis Completed."
            )

        except Exception as e:

            st.error(
                f"Scan Error: {e}"
            )

    if "v9_data" in st.session_state:

        results = st.session_state["v9_data"]

        original = results["original"]

        pre = results["prebreakout"]

        missing = results["missing"]

        st.divider()

        st.subheader("ORIGINAL MASTER STRATEGY")

        if not original.empty:

            buy = original[
                original["Signal"].isin([
                    "BUY",
                    "BUY + BREAKOUT"
                ])
            ]

            breakout = original[
                original["Signal"].isin([
                    "BREAKOUT",
                    "BUY + BREAKOUT"
                ])
            ]

            exits = original[
                original["Signal"] == "EXIT"
            ]

            watch = original[
                original["Signal"] == "WATCH"
            ]

            c1, c2, c3, c4 = st.columns(4)

            c1.metric("BUY", len(buy))

            c2.metric("BREAKOUT", len(breakout))

            c3.metric("WATCH", len(watch))

            c4.metric("EXIT", len(exits))

            st.subheader("🏆 ORIGINAL TOP 10")

            top10 = (
                original.sort_values(
                    ["Smart Score", "Volume Ratio"],
                    ascending=False
                )
                .head(10)
            )

            st.dataframe(
                top10,
                use_container_width=True,
                hide_index=True
            )

            with st.expander(
                "VIEW ALL ORIGINAL BUY STOCKS"
            ):

                st.dataframe(
                    buy,
                    use_container_width=True,
                    hide_index=True
                )

            with st.expander(
                "VIEW ALL BREAKOUT STOCKS"
            ):

                st.dataframe(
                    breakout,
                    use_container_width=True,
                    hide_index=True
                )

            with st.expander(
                "VIEW EXIT ALERTS"
            ):

                st.dataframe(
                    exits,
                    use_container_width=True,
                    hide_index=True
                )

            st.download_button(
                "DOWNLOAD ORIGINAL REPORT",
                original.to_csv(
                    index=False
                ).encode("utf-8-sig"),
                "ANAND_MASTER_REPORT.csv",
                "text/csv"
            )

        else:

            st.warning(
                "No Original Master Candidates."
            )

        # PREBREAKOUT

        st.divider()

        st.subheader(
            "⭐ PRE-BREAKOUT / EARLY ACCUMULATION"
        )

        if not pre.empty:

            pre_top = (
                pre.sort_values(
                    "Research Score",
                    ascending=False
                )
                .head(10)
                .reset_index(drop=True)
            )

            pre_top.insert(
                0,
                "Rank",
                range(1, len(pre_top) + 1)
            )

            st.dataframe(
                pre_top,
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "DOWNLOAD PRE-BREAKOUT TOP 10",
                pre_top.to_csv(
                    index=False
                ).encode("utf-8-sig"),
                "ANAND_PREBREAKOUT_TOP10.csv",
                "text/csv"
            )

        else:

            st.info(
                "No qualifying Pre-Breakout candidates."
            )

        # SCAN STATUS

        st.divider()

        st.subheader("SCAN STATUS")

        a, b, c = st.columns(3)

        a.metric(
            "NIFTY 500 UNIVERSE",
            results["total"]
        )

        b.metric(
            "ANALYSED",
            len(original)
        )

        c.metric(
            "MISSING",
            len(missing)
        )

        with st.expander(
            "VIEW MISSING STOCKS"
        ):

            st.dataframe(
                missing,
                use_container_width=True,
                hide_index=True
            )


# =========================================================
# TAB 2
# =========================================================

with tab2:

    st.header(
        "LIQUIDITY SWEEP INTELLIGENCE"
    )

    st.caption(
        "Automatic Bullish Sweep / Bearish Sweep Detection"
    )

    if "v9_data" not in st.session_state:

        st.info(
            "પહેલા Tab 1માં NIFTY 500 Scan ચલાવો."
        )

    else:

        sweep = st.session_state[
            "v9_data"
        ]["sweep"]

        if not sweep.empty:

            sweep = sweep.sort_values(
                "Sweep Score",
                ascending=False
            ).head(10).reset_index(drop=True)

            sweep.insert(
                0,
                "Rank",
                range(1, len(sweep) + 1)
            )

            bullish = sweep[
                sweep["Setup"] == "BULLISH LIQUIDITY SWEEP"
            ]

            bearish = sweep[
                sweep["Setup"] == "BEARISH LIQUIDITY SWEEP"
            ]

            a, b = st.columns(2)

            a.metric(
                "BULLISH SETUPS",
                len(bullish)
            )

            b.metric(
                "BEARISH SETUPS",
                len(bearish)
            )

            st.subheader(
                "🏆 TOP 10 LIQUIDITY SWEEP"
            )

            st.dataframe(
                sweep,
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "DOWNLOAD LIQUIDITY REPORT",
                sweep.to_csv(
                    index=False
                ).encode("utf-8-sig"),
                "ANAND_LIQUIDITY_TOP10.csv",
                "text/csv"
            )

        else:

            st.warning(
                "હાલમાં કોઈ qualifying Liquidity Sweep મળ્યો નથી."
            )


# =========================================================
# TAB 3
# =========================================================

with tab3:

    st.header(
        "🚀 IPO RADAR INTELLIGENCE"
    )

    st.caption(
        "Automatic Discovery + Manual IPO Watchlist + Momentum Analysis"
    )

    # AUTOMATIC DISCOVERY

    st.subheader(
        "1. AUTOMATIC IPO DISCOVERY"
    )

    if st.button(
        "🔍 DISCOVER NSE IPOs",
        use_container_width=True
    ):

        with st.spinner(
            "Discovering NSE IPOs..."
        ):

            discovered = discover_nse_ipos()

        if not discovered.empty:

            old = load_ipo_watchlist()

            combined = pd.concat(
                [old, discovered],
                ignore_index=True
            )

            combined = combined.drop_duplicates(
                subset=["Symbol"],
                keep="first"
            )

            save_ipo_watchlist(
                combined[IPO_COLUMNS]
            )

            st.success(
                f"{len(discovered)} IPO records discovered."
            )

            st.rerun()

        else:

            st.warning(
                "NSE IPO Discovery Data unavailable. "
                "Manual IPO Addition is available."
            )

    st.caption(
        "Automatic Discovery NSEના ઉપલબ્ધ Current/Upcoming IPO records પર આધારિત છે. "
        "જૂના Listed IPOની સંપૂર્ણ Historical Discovery માટે અલગ Historical IPO Database જરૂરી છે."
    )

    st.divider()

    # MANUAL ADD

    st.subheader(
        "2. MANUAL IPO ADD"
    )

    with st.form("ipo_add_form"):

        col1, col2, col3 = st.columns(3)

        symbol = col1.text_input(
            "NSE Symbol",
            placeholder="Example: ABC"
        )

        issue_price = col2.number_input(
            "Issue Price",
            min_value=0.0,
            value=0.0
        )

        listing_date = col3.date_input(
            "Listing Date",
            value=date.today()
        )

        subscription = st.number_input(
            "Total Subscription (x)",
            min_value=0.0,
            value=0.0
        )

        col4, col5, col6 = st.columns(3)

        qib = col4.number_input(
            "QIB Subscription",
            min_value=0.0,
            value=0.0
        )

        nii = col5.number_input(
            "NII Subscription",
            min_value=0.0,
            value=0.0
        )

        retail = col6.number_input(
            "Retail Subscription",
            min_value=0.0,
            value=0.0
        )

        submitted = st.form_submit_button(
            "ADD IPO",
            use_container_width=True
        )

        if submitted:

            if not symbol.strip():

                st.error(
                    "IPO Symbol જરૂરી છે."
                )

            else:

                watchlist = load_ipo_watchlist()

                new_row = pd.DataFrame([{

                    "Symbol": symbol.strip().upper(),

                    "Issue Price": issue_price if issue_price > 0 else np.nan,

                    "Listing Date": str(listing_date),

                    "Subscription": subscription if subscription > 0 else np.nan,

                    "QIB": qib if qib > 0 else np.nan,

                    "NII": nii if nii > 0 else np.nan,

                    "Retail": retail if retail > 0 else np.nan

                }])

                watchlist = watchlist[
                    watchlist["Symbol"].astype(str).str.upper()
                    != symbol.strip().upper()
                ]

                watchlist = pd.concat(
                    [watchlist, new_row],
                    ignore_index=True
                )

                save_ipo_watchlist(
                    watchlist[IPO_COLUMNS]
                )

                st.success(
                    "IPO Successfully Added."
                )

                st.rerun()

    st.divider()

    # WATCHLIST

    st.subheader(
        "3. IPO WATCHLIST"
    )

    ipo_list = load_ipo_watchlist()

    if not ipo_list.empty:

        st.dataframe(
            ipo_list,
            use_container_width=True,
            hide_index=True
        )

        if st.button(
            "DELETE ALL IPOs"
        ):

            save_ipo_watchlist(
                pd.DataFrame(
                    columns=IPO_COLUMNS
                )
            )

            st.session_state.pop(
                "ipo_results",
                None
            )

            st.rerun()

        st.divider()

        # IPO SCAN

        if st.button(
            "🚀 SCAN ALL IPOs",
            type="primary",
            use_container_width=True
        ):

            results = []

            progress = st.progress(0)

            status = st.empty()

            total = len(ipo_list)

            for index, (_, row) in enumerate(
                ipo_list.iterrows()
            ):

                status.write(
                    f"Analysing {row['Symbol']}..."
                )

                result = analyse_ipo(row)

                if result:
                    results.append(result)

                progress.progress(
                    (index + 1) / total
                )

                time.sleep(0.2)

            progress.empty()

            status.empty()

            result_df = pd.DataFrame(
                results
            )

            st.session_state[
                "ipo_results"
            ] = result_df

            st.success(
                "IPO Analysis Completed."
            )

    else:

        st.info(
            "IPO Watchlist ખાલી છે. "
            "Automatic Discovery અથવા Manual Add કરો."
        )

    # IPO RESULTS

    if "ipo_results" in st.session_state:

        result_df = st.session_state[
            "ipo_results"
        ]

        if not result_df.empty:

            st.divider()

            st.subheader(
                "🏆 TOP 10 IPO MOMENTUM"
            )

            if "Score" in result_df.columns:

                valid = result_df[
                    result_df["Score"].notna()
                ].copy()

                valid = valid.sort_values(
                    "Score",
                    ascending=False
                )

                top10 = valid.head(10)

                top10.insert(
                    0,
                    "Rank",
                    range(1, len(top10) + 1)
                )

                st.dataframe(
                    top10,
                    use_container_width=True,
                    hide_index=True
                )

                st.subheader(
                    "⚡ SHORT TERM OPPORTUNITY"
                )

                short = valid[
                    valid["Short Term"].isin([
                        "STRONG",
                        "MODERATE"
                    ])
                ].head(10)

                st.dataframe(
                    short,
                    use_container_width=True,
                    hide_index=True
                )

                st.subheader(
                    "📈 SWING MOMENTUM"
                )

                swing = valid[
                    valid["Score"] >= 65
                ].head(10)

                st.dataframe(
                    swing,
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.dataframe(
                    result_df,
                    use_container_width=True,
                    hide_index=True
                )

            st.download_button(
                "DOWNLOAD IPO REPORT",
                result_df.to_csv(
                    index=False
                ).encode("utf-8-sig"),
                "ANAND_IPO_RADAR.csv",
                "text/csv"
            )

    st.divider()

    st.warning(
        "IPO Intraday Historical VWAP, Day 1–3 Behaviour અને "
        "Delivery Data આ વર્ઝનમાં સંપૂર્ણ રીતે ઉપલબ્ધ નથી. "
        "હાલનું Momentum Analysis Daily Data આધારિત છે. "
        "Subscription Data Manual રીતે ઉમેરેલું હોય ત્યારે જ "
        "તેના આધારે વિશ્લેષણ કરી શકાય છે."
    )


# =========================================================
# DAILY HISTORY
# =========================================================

st.divider()

with st.expander(
    "📅 DAILY MASTER SCAN HISTORY"
):

    if os.path.exists(HISTORY_FILE):

        try:

            history = pd.read_csv(
                HISTORY_FILE
            )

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
                "ANAND_HISTORY.csv",
                "text/csv"
            )

        except Exception:

            st.warning(
                "History unavailable."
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
    "ANAND STOCK SCANNER PRO V9.0 | "
    "THREE INDEPENDENT INTELLIGENCE ENGINES | "
    "TECHNICAL RESEARCH SYSTEM"
)

st.caption(
    "Data accuracy depends on external providers. "
    "All outputs require independent verification."
)
