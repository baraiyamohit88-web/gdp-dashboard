import os
import time
import numpy as np
import pandas as pd
import requests
import streamlit as st
import yfinance as yf

from datetime import date, datetime
from io import StringIO


# ==================================================
# PAGE CONFIG
# ==================================================

st.set_page_config(
    page_title="ANAND STOCK SCANNER PRO V10.0",
    page_icon="📈",
    layout="wide"
)

st.title("📈 ANAND STOCK SCANNER PRO V10.0")

st.subheader("NIFTY 500 SMART SCANNER + IPO RADAR")

st.info(
    "SMART RANKING | TOP 10 | BREAKOUT | "
    "STOP LOSS EXIT | IPO MOMENTUM | FAST ENTRY"
)


# ==================================================
# FILES
# ==================================================

HISTORY_FILE = "scan_history.csv"
POSITION_FILE = "positions.csv"

IPO_FILE = "ipo_watchlist.csv"
IPO_POSITION_FILE = "ipo_positions.csv"


IPO_COLUMNS = [
    "Symbol",
    "Issue Price",
    "Listing Date",
    "Total Subscription",
    "QIB Subscription",
    "NII Subscription"
]

IPO_POSITION_COLUMNS = [
    "IPO",
    "Entry",
    "Target 1",
    "Target 2",
    "Stop Loss",
    "Status",
    "Last Price",
    "Last Checked"
]


# ==================================================
# STOCK LIST
# ==================================================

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


# ==================================================
# RSI
# ==================================================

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


# ==================================================
# YFINANCE DATA EXTRACTION
# ==================================================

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


# ==================================================
# STOCK ANALYSIS
# ==================================================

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


# ==================================================
# LIQUIDITY SWEEP
# ==================================================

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
            if avg_volume > 0 else 0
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
            or price < ema20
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
            if high52 > 0 else 999
        )

        near_52w = (
            dist_52w_pct <= near_52w_pct * 100
        )

        support1 = round(
            float(low.tail(10).min()),
            2
        )

        support2 = round(
            float(low.tail(30).min()),
            2
        )

        reclaim_level = round(high_recent, 2)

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
            setup = "Reclaimed Breakout"

        elif failed_breakout and shakeout_dip:
            setup = "Bear Trap / Sweep"

        else:
            setup = "Watch Shakeout"

        return {

            "Stock": symbol.replace(".NS", ""),
            "Setup": setup,
            "Price": round(price, 2),

            "Support 1": support1,
            "Support 2": support2,

            "Reclaim Level": reclaim_level,
            "Target (~7.5%)": projected_target,

            "52W High": round(high52, 2),
            "Dist 52W %": round(dist_52w_pct, 2),

            "Volume Ratio": round(volume_ratio, 2),
            "Sweep Score": score

        }

    except Exception:
        return None


# ==================================================
# STOCK POSITIONS
# ==================================================

def load_positions():

    columns = [
        "Stock",
        "Entry",
        "Stop Loss",
        "Target 1",
        "Target 2",
        "Status",
        "Last Checked"
    ]

    if os.path.exists(POSITION_FILE):

        try:

            df = pd.read_csv(POSITION_FILE)

            for col in columns:

                if col not in df.columns:
                    df[col] = np.nan

            return df[columns]

        except Exception:
            pass

    return pd.DataFrame(columns=columns)


def save_positions(df):

    df.to_csv(
        POSITION_FILE,
        index=False
    )


def update_positions(scan_df, raw_map):

    positions = load_positions()

    for _, row in scan_df.iterrows():

        stock = row["Stock"]

        existing = positions[
            positions["Stock"] == stock
        ]

        if existing.empty and row["Signal"] in [
            "BUY",
            "BUY + BREAKOUT"
        ]:

            new_position = pd.DataFrame([{

                "Stock": stock,
                "Entry": row["Entry"],
                "Stop Loss": row["Stop Loss"],

                "Target 1": row["Target 1"],
                "Target 2": row["Target 2"],

                "Status": "ACTIVE",

                "Last Checked": datetime.now().strftime(
                    "%Y-%m-%d %H:%M"
                )

            }])

            positions = pd.concat(
                [positions, new_position],
                ignore_index=True
            )

    for index, position in positions.iterrows():

        if position["Status"] != "ACTIVE":
            continue

        symbol = str(position["Stock"]) + ".NS"

        data = raw_map.get(symbol)

        if data is None or data.empty:
            continue

        last_low = float(data["Low"].iloc[-1])
        last_high = float(data["High"].iloc[-1])

        stop = float(position["Stop Loss"])
        target1 = float(position["Target 1"])
        target2 = float(position["Target 2"])

        if last_low <= stop:

            positions.at[index, "Status"] = "STOP LOSS EXIT"

        elif last_high >= target2:

            positions.at[index, "Status"] = "TARGET 2 HIT"

        elif last_high >= target1:

            positions.at[index, "Status"] = "TARGET 1 HIT"

        positions.at[index, "Last Checked"] = (
            datetime.now().strftime("%Y-%m-%d %H:%M")
        )

    save_positions(positions)

    return positions


# ==================================================
# STOCK MARKET SCAN
# ==================================================

def scan_market():

    stocks = get_stocks()

    results = []
    raw_map = {}
    missing = []

    total = len(stocks)

    progress = st.progress(0)
    status = st.empty()

    batch_size = 10

    for start in range(0, total, batch_size):

        batch = stocks[start:start + batch_size]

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
            downloaded = None

        for symbol in batch:

            data = extract_data(
                downloaded,
                symbol
            )

            result = analyse(symbol, data)

            if result:

                results.append(result)
                raw_map[symbol] = data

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

            result = analyse(symbol, data)

            if result:

                results.append(result)
                raw_map[symbol] = data
                retry_success.append(symbol)

        except Exception:
            pass

        time.sleep(0.2)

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
        len(retry_success),
        raw_map
    )


# ==================================================
# STOCK HISTORY
# ==================================================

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


# ==================================================
# IPO WATCHLIST V10
# ==================================================

def load_ipo_watchlist():

    if os.path.exists(IPO_FILE):

        try:

            df = pd.read_csv(IPO_FILE)

            for col in IPO_COLUMNS:

                if col not in df.columns:
                    df[col] = np.nan

            df = df[IPO_COLUMNS]

            df["Symbol"] = (
                df["Symbol"]
                .astype(str)
                .str.strip()
                .str.upper()
            )

            return df.drop_duplicates(
                subset=["Symbol"],
                keep="last"
            )

        except Exception:
            pass

    return pd.DataFrame(columns=IPO_COLUMNS)


def save_ipo_watchlist(df):

    df.to_csv(
        IPO_FILE,
        index=False
    )


# ==================================================
# NSE AUTO IPO DISCOVERY
# ==================================================

@st.cache_data(ttl=3600)
def discover_new_ipos():

    url = "https://www.nseindia.com/api/ipo-current-issue"

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json",
        "Referer": "https://www.nseindia.com/"
    }

    try:

        session = requests.Session()

        session.get(
            "https://www.nseindia.com",
            headers=headers,
            timeout=15
        )

        response = session.get(
            url,
            headers=headers,
            timeout=20
        )

        response.raise_for_status()

        payload = response.json()

        if isinstance(payload, dict):

            records = (
                payload.get("data")
                or payload.get("ipoData")
                or []
            )

        elif isinstance(payload, list):

            records = payload

        else:

            records = []

        discovered = []

        for item in records:

            if not isinstance(item, dict):
                continue

            name = str(
                item.get("symbol")
                or item.get("symbolName")
                or item.get("companyName")
                or ""
            ).strip().upper()

            if not name:
                continue

            issue_price = (
                item.get("issuePrice")
                or item.get("price")
            )

            listing_date = (
                item.get("listingDate")
                or item.get("listDate")
            )

            try:

                price = float(
                    str(issue_price).replace(",", "")
                )

            except Exception:

                price = np.nan

            try:

                parsed_date = pd.to_datetime(
                    listing_date,
                    dayfirst=True,
                    errors="coerce"
                )

                listing = (
                    str(parsed_date.date())
                    if pd.notna(parsed_date)
                    else ""
                )

            except Exception:

                listing = ""

            discovered.append({

                "Symbol": name,
                "Issue Price": price,
                "Listing Date": listing,

                "Total Subscription": np.nan,
                "QIB Subscription": np.nan,
                "NII Subscription": np.nan

            })

        return pd.DataFrame(
            discovered,
            columns=IPO_COLUMNS
        )

    except Exception:

        return pd.DataFrame(columns=IPO_COLUMNS)


def merge_auto_ipos():

    manual = load_ipo_watchlist()

    automatic = discover_new_ipos()

    if automatic.empty:
        return manual, 0

    combined = pd.concat(
        [manual, automatic],
        ignore_index=True
    )

    combined["Symbol"] = (
        combined["Symbol"]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    combined = combined.drop_duplicates(
        subset=["Symbol"],
        keep="first"
    )

    added = max(
        0,
        len(combined) - len(manual)
    )

    save_ipo_watchlist(combined)

    return combined, added


# ==================================================
# IPO VWAP
# ==================================================

def calculate_vwap(data):

    if data is None or data.empty:
        return None

    try:

        typical_price = (
            data["High"]
            + data["Low"]
            + data["Close"]
        ) / 3

        volume = data["Volume"].fillna(0)

        total_volume = volume.sum()

        if total_volume <= 0:
            return None

        return float(
            (typical_price * volume).sum()
            / total_volume
        )

    except Exception:
        return None


# ==================================================
# IPO MARKET TREND
# ==================================================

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

            data.columns = (
                data.columns.get_level_values(0)
            )

        close = data["Close"].dropna()

        if len(close) < 2:
            return "DATA UNAVAILABLE"

        if close.iloc[-1] > close.iloc[-2]:
            return "POSITIVE"

        elif close.iloc[-1] < close.iloc[-2]:
            return "NEGATIVE"

        return "SIDEWAYS"

    except Exception:

        return "DATA UNAVAILABLE"


# ==================================================
# IPO ANALYSIS
# ==================================================

def analyse_ipo(
    symbol,
    issue_price,
    listing_date,
    subscription=0,
    qib=0,
    nii=0
):

    try:

        ticker = symbol.strip().upper()

        if not ticker.endswith(".NS"):
            ticker += ".NS"

        daily = yf.download(
            ticker,
            period="6mo",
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

            daily.columns = (
                daily.columns.get_level_values(0)
            )

        daily = daily.dropna(
            subset=["Close", "High", "Low"]
        )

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

        day1 = listing_rows.iloc[0]

        day1_close = float(day1["Close"])
        day1_high = float(day1["High"])

        day2 = (
            listing_rows.iloc[1]
            if len(listing_rows) >= 2
            else None
        )

        day3 = (
            listing_rows.iloc[2]
            if len(listing_rows) >= 3
            else None
        )

        day1_change = (
            (day1_close - issue_price)
            / issue_price * 100
        )

        day2_change = (
            (
                float(day2["Close"]) - day1_close
            ) / day1_close * 100
            if day2 is not None
            else np.nan
        )

        day3_breakout = (
            float(day3["High"]) > day1_high
            if day3 is not None
            else False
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
                "Signal": "INTRADAY DATA UNAVAILABLE",
                "Data Status": "DATA UNAVAILABLE"
            }

        if isinstance(intraday.columns, pd.MultiIndex):

            intraday.columns = (
                intraday.columns.get_level_values(0)
            )

        intraday = intraday.dropna(
            subset=["Close", "High", "Low"]
        )

        if intraday.empty:
            return None

        intraday_close = intraday["Close"].astype(float)

        latest_time = pd.Timestamp(
            intraday.index[-1]
        )

        now = (
            pd.Timestamp.now(tz=latest_time.tz)
            if latest_time.tz is not None
            else pd.Timestamp.now()
        )

        age_minutes = (
            now - latest_time
        ).total_seconds() / 60

        data_status = (
            "DELAYED DATA"
            if age_minutes > 90
            else "INTRADAY DATA"
        )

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

        session_close = session_data["Close"].astype(float)

        session_volume = (
            session_data["Volume"]
            .fillna(0)
            .astype(float)
        )

        current_price = float(
            session_close.iloc[-1]
        )

        vwap = calculate_vwap(session_data)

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

        if not pd.isna(day2_change):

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
            and not pd.isna(day2_change)
            and day2_change > 0
        ):

            swing = "STRONG"

        elif score >= 65:

            swing = "WATCH"

        else:

            swing = "WEAK"

        return {

            "IPO": symbol,

            "Issue Price": issue_price,
            "Listing Date": str(listing_date),

            "Total Subscription": subscription,
            "QIB Subscription": qib,
            "NII Subscription": nii,

            "Current Price": round(current_price, 2),

            "Listing Change %": round(day1_change, 2),

            "Day 2 Change %": (
                round(day2_change, 2)
                if not pd.isna(day2_change)
                else np.nan
            ),

            "Day 3 Breakout": day3_breakout,

            "VWAP": (
                round(vwap, 2)
                if vwap is not None
                else np.nan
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


# ==================================================
# IPO POSITION TRACKING
# ==================================================

def load_ipo_positions():

    if os.path.exists(IPO_POSITION_FILE):

        try:

            df = pd.read_csv(IPO_POSITION_FILE)

            for col in IPO_POSITION_COLUMNS:

                if col not in df.columns:
                    df[col] = np.nan

            return df[IPO_POSITION_COLUMNS]

        except Exception:
            pass

    return pd.DataFrame(
        columns=IPO_POSITION_COLUMNS
    )


def save_ipo_positions(df):

    df.to_csv(
        IPO_POSITION_FILE,
        index=False
    )


def update_ipo_positions(results):

    positions = load_ipo_positions()

    if results.empty:
        return positions

    for _, row in results.iterrows():

        if row.get("Signal") not in [
            "FAST ENTRY",
            "ENTRY WATCH"
        ]:
            continue

        symbol = row["IPO"]

        existing = positions[
            positions["IPO"] == symbol
        ]

        if not existing.empty:
            continue

        required = [
            "Entry",
            "Target 1",
            "Target 2",
            "Stop Loss"
        ]

        if not all(
            pd.notna(row.get(x))
            for x in required
        ):
            continue

        new_position = pd.DataFrame([{

            "IPO": symbol,

            "Entry": row["Entry"],
            "Target 1": row["Target 1"],
            "Target 2": row["Target 2"],
            "Stop Loss": row["Stop Loss"],

            "Status": "ACTIVE",

            "Last Price": row["Current Price"],

            "Last Checked": datetime.now().strftime(
                "%Y-%m-%d %H:%M"
            )

        }])

        positions = pd.concat(
            [positions, new_position],
            ignore_index=True
        )

    save_ipo_positions(positions)

    return positions


# ==================================================
# IPO STOP LOSS MONITORING
# ==================================================

def monitor_ipo_positions():

    positions = load_ipo_positions()

    if positions.empty:
        return positions

    for index, row in positions.iterrows():

        if row["Status"] not in [
            "ACTIVE",
            "TARGET 1 HIT"
        ]:
            continue

        symbol = str(row["IPO"]).strip().upper()

        ticker = (
            symbol
            if symbol.endswith(".NS")
            else symbol + ".NS"
        )

        try:

            data = yf.download(
                ticker,
                period="5d",
                interval="1d",
                auto_adjust=False,
                progress=False,
                threads=False
            )

            if data is None or data.empty:
                continue

            if isinstance(data.columns, pd.MultiIndex):

                data.columns = (
                    data.columns.get_level_values(0)
                )

            latest = data.iloc[-1]

            low = float(latest["Low"])
            high = float(latest["High"])
            price = float(latest["Close"])

            stop = float(row["Stop Loss"])
            target1 = float(row["Target 1"])
            target2 = float(row["Target 2"])

            status = str(row["Status"])

            if low <= stop:

                positions.at[index, "Status"] = "STOP LOSS EXIT"

            elif high >= target2:

                positions.at[index, "Status"] = "TARGET 2 HIT"

            elif high >= target1 and status == "ACTIVE":

                positions.at[index, "Status"] = "TARGET 1 HIT"

            positions.at[index, "Last Price"] = price

            positions.at[index, "Last Checked"] = (
                datetime.now().strftime("%Y-%m-%d %H:%M")
            )

        except Exception:
            continue

    save_ipo_positions(positions)

    return positions


# ==================================================
# TWO MAIN TABS ONLY
# ==================================================

tab_stock, tab_ipo = st.tabs([
    "📊 STOCK SCANNER",
    "🚀 IPO RADAR"
])


# ==================================================
# TAB 1 - STOCK SCANNER
# ==================================================

with tab_stock:

    st.header("📊 NIFTY 500 SMART STOCK SCANNER")

    if st.button(
        "🔍 SCAN FULL NIFTY 500",
        type="primary",
        use_container_width=True
    ):

        try:

            with st.spinner("Scanning NIFTY 500..."):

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

            positions = update_positions(
                df,
                raw_data_map
            )

            st.session_state["positions"] = positions

            st.success("Scan Completed!")

        except Exception as e:

            st.error(str(e))

    if "scanner_data" in st.session_state:

        df = st.session_state["scanner_data"]

        missing = st.session_state["missing_data"]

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
            )

            st.subheader("MARKET SUMMARY")

            a, b, c, d = st.columns(4)

            a.metric("BUY", len(buy))
            b.metric("BREAKOUT", len(breakout))
            c.metric("WATCH", len(watch))
            d.metric("EXIT", len(exits))

            st.subheader("SCAN STATUS")

            x, y, z, w = st.columns(4)

            x.metric(
                "UNIVERSE",
                st.session_state["universe_total"]
            )

            y.metric("ANALYSED", len(df))
            z.metric("MISSING", len(missing))

            w.metric(
                "RETRY SUCCESS",
                st.session_state["retry_count"]
            )

            st.divider()

            st.subheader("🏆 TOP 10 SMART RANKING")

            st.dataframe(
                top10,
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "DOWNLOAD TOP 10",
                top10.to_csv(index=False).encode("utf-8-sig"),
                "ANAND_TOP10.csv",
                "text/csv"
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

            st.subheader("🟡 WATCH STOCKS")

            st.dataframe(
                watch,
                use_container_width=True,
                hide_index=True
            )

            st.subheader("🔴 STRATEGY EXIT")

            st.dataframe(
                exits,
                use_container_width=True,
                hide_index=True
            )

            st.subheader("⚪ AVOID STOCKS")

            st.dataframe(
                avoid,
                use_container_width=True,
                hide_index=True
            )

            st.divider()

            st.subheader("🪤 LIQUIDITY SWEEP / BEAR TRAP")

            c1, c2 = st.columns(2)

            lookback = c1.slider(
                "Swing High Lookback",
                10,
                60,
                20,
                5
            )

            proximity = c2.slider(
                "52W High Proximity (%)",
                1,
                20,
                5
            ) / 100

            raw_map = st.session_state.get(
                "raw_data_map",
                {}
            )

            sweep_rows = []

            for sym, sym_df in raw_map.items():

                row = analyse_liquidity_sweep(
                    sym,
                    sym_df,
                    lookback,
                    proximity
                )

                if row:
                    sweep_rows.append(row)

            if sweep_rows:

                sweep_df = pd.DataFrame(
                    sweep_rows
                ).sort_values(
                    ["Sweep Score", "Volume Ratio"],
                    ascending=[False, False]
                ).head(10)

                st.dataframe(
                    sweep_df,
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.info("No Liquidity Sweep Candidates.")

            st.divider()

            st.subheader("🚨 STOP LOSS / TARGET TRACKING")

            positions = load_positions()

            if not positions.empty:

                st.dataframe(
                    positions,
                    use_container_width=True,
                    hide_index=True
                )

                stop_exits = positions[
                    positions["Status"] == "STOP LOSS EXIT"
                ]

                target_hits = positions[
                    positions["Status"].isin([
                        "TARGET 1 HIT",
                        "TARGET 2 HIT"
                    ])
                ]

                st.subheader("🔴 STOP LOSS HIT")

                st.dataframe(
                    stop_exits,
                    use_container_width=True,
                    hide_index=True
                )

                st.subheader("🎯 TARGET HIT")

                st.dataframe(
                    target_hits,
                    use_container_width=True,
                    hide_index=True
                )

                st.download_button(
                    "DOWNLOAD POSITION REPORT",
                    positions.to_csv(index=False).encode("utf-8-sig"),
                    "ANAND_POSITION_REPORT.csv",
                    "text/csv"
                )

            else:

                st.info("No tracked positions.")

            st.divider()

            st.subheader("MISSING STOCKS")

            st.dataframe(
                missing,
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "DOWNLOAD FULL REPORT",
                df.to_csv(index=False).encode("utf-8-sig"),
                "ANAND_V10_FULL.csv",
                "text/csv"
            )

            st.download_button(
                "DOWNLOAD MISSING",
                missing.to_csv(index=False).encode("utf-8-sig"),
                "ANAND_V10_MISSING.csv",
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
                history.to_csv(index=False).encode("utf-8-sig"),
                "ANAND_HISTORY.csv",
                "text/csv"
            )

        except Exception:

            st.warning("History file unavailable.")

    else:

        st.info("History will appear after first scan.")


# ==================================================
# TAB 2 - IPO RADAR V10.0
# ==================================================

with tab_ipo:

    st.header("🚀 ANAND IPO RADAR V10.0")

    st.info(
        "MAINBOARD IPO | AUTO DISCOVERY | "
        "FAST ENTRY | TOP 10 | EXIT ALERT"
    )

    st.caption(
        "SME IPO સામેલ નથી."
    )

    # ----------------------------------------------
    # AUTOMATIC IPO DISCOVERY
    # ----------------------------------------------

    st.subheader("🔄 AUTOMATIC IPO DISCOVERY")

    if st.button(
        "🔍 FIND NEW MAINBOARD IPOs",
        use_container_width=True
    ):

        with st.spinner("Checking NSE IPO data..."):

            ipo_list, added = merge_auto_ipos()

        if added > 0:

            st.success(
                f"{added} નવા IPO ઉમેરાયા."
            )

        else:

            st.info(
                "નવા IPO મળ્યા નથી અથવા NSE ડેટા ઉપલબ્ધ નથી."
            )

        st.rerun()

    st.divider()

    # ----------------------------------------------
    # MANUAL IPO ENTRY
    # ----------------------------------------------

    st.subheader("➕ MANUAL IPO ADD")

    with st.form("v10_add_ipo"):

        c1, c2, c3 = st.columns(3)

        symbol = c1.text_input(
            "NSE Trading Symbol"
        )

        issue_price = c2.number_input(
            "Issue Price",
            min_value=0.0,
            value=0.0
        )

        listing_date = c3.date_input(
            "Listing Date",
            value=date.today()
        )

        c4, c5, c6 = st.columns(3)

        subscription = c4.number_input(
            "Total Subscription",
            min_value=0.0,
            value=0.0
        )

        qib = c5.number_input(
            "QIB Subscription",
            min_value=0.0,
            value=0.0
        )

        nii = c6.number_input(
            "NII Subscription",
            min_value=0.0,
            value=0.0
        )

        submitted = st.form_submit_button(
            "ADD IPO",
            use_container_width=True
        )

        if submitted:

            if not symbol.strip() or issue_price <= 0:

                st.error(
                    "Valid Symbol અને Issue Price જરૂરી છે."
                )

            else:

                watchlist = load_ipo_watchlist()

                new_row = pd.DataFrame([{

                    "Symbol": symbol.strip().upper(),

                    "Issue Price": issue_price,

                    "Listing Date": str(listing_date),

                    "Total Subscription": subscription,

                    "QIB Subscription": qib,

                    "NII Subscription": nii

                }])

                watchlist = watchlist[
                    watchlist["Symbol"].astype(str).str.upper()
                    != symbol.strip().upper()
                ]

                watchlist = pd.concat(
                    [watchlist, new_row],
                    ignore_index=True
                )

                save_ipo_watchlist(watchlist)

                st.success("IPO Added Successfully!")

                st.rerun()

    st.divider()

    # ----------------------------------------------
    # IPO WATCHLIST
    # ----------------------------------------------

    st.subheader("📋 IPO WATCHLIST")

    ipo_list = load_ipo_watchlist()

    if not ipo_list.empty:

        st.dataframe(
            ipo_list,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "DOWNLOAD IPO WATCHLIST",
            ipo_list.to_csv(index=False).encode("utf-8-sig"),
            "ANAND_IPO_WATCHLIST.csv",
            "text/csv"
        )

        if st.button("🗑 DELETE ALL IPOs"):

            save_ipo_watchlist(
                pd.DataFrame(columns=IPO_COLUMNS)
            )

            st.rerun()

    else:

        st.warning("હજુ IPO ઉમેરાયેલો નથી.")

    st.divider()

    # ----------------------------------------------
    # IPO SCANNER
    # ----------------------------------------------

    st.subheader("⚡ FAST IPO MOMENTUM SCANNER")

    if st.button(
        "🚀 SCAN ALL IPOs",
        type="primary",
        use_container_width=True
    ):

        results = []

        progress = st.progress(0)

        status = st.empty()

        total = len(ipo_list)

        if total == 0:

            st.warning("IPO Watchlist ખાલી છે.")

        else:

            for index, row in ipo_list.iterrows():

                symbol = str(row["Symbol"]).strip()

                status.write(
                    f"Scanning {symbol}..."
                )

                try:

                    result = analyse_ipo(
                        symbol,

                        float(row["Issue Price"]),

                        str(row["Listing Date"]),

                        float(row["Total Subscription"])
                        if pd.notna(row["Total Subscription"])
                        else 0,

                        float(row["QIB Subscription"])
                        if pd.notna(row["QIB Subscription"])
                        else 0,

                        float(row["NII Subscription"])
                        if pd.notna(row["NII Subscription"])
                        else 0
                    )

                    if result:
                        results.append(result)

                except Exception as e:

                    results.append({

                        "IPO": symbol,

                        "Signal": "DATA ERROR",

                        "Error": str(e)

                    })

                progress.progress(
                    (index + 1) / total
                )

                time.sleep(0.2)

            progress.empty()
            status.empty()

            result_df = pd.DataFrame(results)

            st.session_state["ipo_results_v10"] = result_df

            st.success("IPO Scan Completed!")

    # ----------------------------------------------
    # IPO RESULTS
    # ----------------------------------------------

    if "ipo_results_v10" in st.session_state:

        result_df = st.session_state["ipo_results_v10"]

        if not result_df.empty:

            st.divider()

            st.subheader("🏆 IPO MOMENTUM RANKING")

            if "Score" in result_df.columns:

                valid = result_df[
                    result_df["Score"].notna()
                ].copy()

                if not valid.empty:

                    valid["Signal"] = np.where(
                        (valid["Score"] >= 80)
                        & (
                            valid["Data Status"]
                            == "INTRADAY DATA"
                        ),

                        "FAST ENTRY",

                        np.where(
                            (valid["Score"] >= 65)
                            & (
                                valid["Data Status"]
                                == "INTRADAY DATA"
                            ),

                            "ENTRY WATCH",

                            valid["Signal"]
                        )
                    )

                    valid = valid.sort_values(
                        "Score",
                        ascending=False
                    )

                    st.subheader("🏆 TRENDING IPO TOP 10")

                    top10 = valid.head(10)

                    st.dataframe(
                        top10,
                        use_container_width=True,
                        hide_index=True
                    )

                    st.download_button(
                        "DOWNLOAD TOP 10 IPO",
                        top10.to_csv(index=False).encode("utf-8-sig"),
                        "ANAND_IPO_TOP10.csv",
                        "text/csv"
                    )

                    st.divider()

                    # FAST ENTRY

                    st.subheader("⚡ FAST ENTRY SIGNALS")

                    fast = valid[
                        valid["Signal"] == "FAST ENTRY"
                    ]

                    st.dataframe(
                        fast,
                        use_container_width=True,
                        hide_index=True
                    )

                    # ENTRY WATCH

                    st.subheader("👀 ENTRY WATCH")

                    entry_watch = valid[
                        valid["Signal"] == "ENTRY WATCH"
                    ]

                    st.dataframe(
                        entry_watch,
                        use_container_width=True,
                        hide_index=True
                    )

                    # POSITION TRACKING

                    st.divider()

                    if st.button(
                        "➕ TRACK FAST ENTRY POSITIONS"
                    ):

                        positions = update_ipo_positions(
                            valid
                        )

                        st.success(
                            "IPO Positions Updated."
                        )

                        st.rerun()

                    st.download_button(
                        "DOWNLOAD FULL IPO REPORT",
                        result_df.to_csv(index=False).encode("utf-8-sig"),
                        "ANAND_IPO_FULL_REPORT.csv",
                        "text/csv"
                    )

                else:

                    st.warning(
                        "Valid IPO Market Data ઉપલબ્ધ નથી."
                    )

            else:

                st.warning(
                    "IPO Score Data ઉપલબ્ધ નથી."
                )

            # DATA UNAVAILABLE

            if "Data Status" in result_df.columns:

                unavailable = result_df[
                    result_df["Data Status"] != "INTRADAY DATA"
                ]

                if not unavailable.empty:

                    st.subheader("⚠️ DATA UNAVAILABLE")

                    st.dataframe(
                        unavailable,
                        use_container_width=True,
                        hide_index=True
                    )

    # ----------------------------------------------
    # IPO EXIT MONITOR
    # ----------------------------------------------

    st.divider()

    st.subheader("🚨 IPO STOP LOSS / EXIT MONITOR")

    if st.button(
        "🔄 UPDATE IPO EXIT STATUS",
        use_container_width=True
    ):

        positions = monitor_ipo_positions()

        st.success(
            "IPO Exit Monitoring Updated."
        )

    positions = load_ipo_positions()

    if not positions.empty:

        st.dataframe(
            positions,
            use_container_width=True,
            hide_index=True
        )

        stop_exits = positions[
            positions["Status"] == "STOP LOSS EXIT"
        ]

        target_hits = positions[
            positions["Status"].isin([
                "TARGET 1 HIT",
                "TARGET 2 HIT"
            ])
        ]

        st.subheader("🔴 STOP LOSS EXIT ALERT")

        st.dataframe(
            stop_exits,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("🎯 TARGET HIT")

        st.dataframe(
            target_hits,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "DOWNLOAD IPO POSITION REPORT",
            positions.to_csv(index=False).encode("utf-8-sig"),
            "ANAND_IPO_POSITIONS.csv",
            "text/csv"
        )

    else:

        st.info("No IPO positions tracked.")

    # ----------------------------------------------
    # IPO FOOTER
    # ----------------------------------------------

    st.warning(
        "IPO signals are based on available market data. "
        "NSE auto discovery may fail if the exchange API "
        "changes or is unavailable. Verify symbols and "
        "issue prices before trading. "
        "Delayed data પર આધાર રાખીને ટ્રેડિંગ નિર્ણય ન લો."
    )


# ==================================================
# MAIN FOOTER
# ==================================================

st.divider()

st.caption(
    "ANAND STOCK SCANNER PRO V10.0 | "
    "NIFTY 500 SMART SCANNER | "
    "IPO RADAR | "
    "DATA BASED ANALYSIS"
)
