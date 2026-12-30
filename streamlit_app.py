# ============================================================
# ANAND STOCK SCANNER PRO V8.3
# MASTER PROTECTED PROFESSIONAL EDITION
# PART 1 - FOUNDATION & ORIGINAL MASTER STRATEGY
# ============================================================

import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
import time
import os
import json
import uuid

from datetime import datetime, date, timedelta
from io import StringIO


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="ANAND STOCK SCANNER PRO V8.3",
    page_icon="📈",
    layout="wide"
)

st.title("📈 ANAND STOCK SCANNER PRO V8.3")

st.subheader(
    "MASTER PROTECTED SWING TRADING SYSTEM"
)

st.info(
    "ORIGINAL BUY STRATEGY | "
    "SMART RANKING | "
    "TRADE TRACKING | "
    "STRATEGY PERFORMANCE"
)


# ============================================================
# FILE MANAGEMENT
# ============================================================

HISTORY_FILE = "scan_history.csv"
IPO_FILE = "ipo_watchlist.csv"
TRADE_FILE = "trade_history.csv"
TOP10_FILE = "top10_history.csv"
DISCOVERY_FILE = "swing_discovery_history.csv"


# ============================================================
# CSV DATABASE INITIALIZATION
# ============================================================

def initialize_database():

    files = {

        HISTORY_FILE: [],

        TRADE_FILE: [
            "Trade ID",
            "Scan Date",
            "Stock",
            "Entry Price",
            "Stop Loss",
            "Target 1",
            "Target 2",
            "Smart Score",
            "Signal",
            "Highest Price",
            "Lowest Price",
            "Trade Status",
            "Exit Price",
            "Actual Return %",
            "Exit Date"
        ],

        TOP10_FILE: [],

        DISCOVERY_FILE: [],

        IPO_FILE: [
            "Symbol",
            "Issue Price",
            "Listing Date"
        ]
    }

    for filename, columns in files.items():

        if not os.path.exists(filename):

            pd.DataFrame(
                columns=columns
            ).to_csv(
                filename,
                index=False
            )


initialize_database()


# ============================================================
# SAFE CSV LOADER
# ============================================================

def load_csv_safe(filename):

    try:

        if os.path.exists(filename):

            return pd.read_csv(filename)

    except Exception as e:

        st.warning(
            f"Database read warning: {filename}: {e}"
        )

    return pd.DataFrame()


# ============================================================
# NIFTY 500 STOCK LIST
# ============================================================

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
                headers={
                    "User-Agent": "Mozilla/5.0"
                },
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
                    symbol + ".NS"
                    for symbol in symbols
                ]

        except Exception:

            continue

    raise ValueError(
        "NIFTY 500 list unavailable"
    )


# ============================================================
# ORIGINAL RSI CALCULATION - PROTECTED
# ============================================================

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
        0,
        np.nan
    )

    return 100 - (
        100 / (1 + rs)
    )


# ============================================================
# YFINANCE DATA EXTRACTION
# ============================================================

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


# ============================================================
# ORIGINAL MASTER ANALYSIS
# BUY STRATEGY - PROTECTED
# ============================================================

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
            subset=[
                "Close",
                "High",
                "Low"
            ]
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

        price = float(
            close.iloc[-1]
        )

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

        avg_volume = (
            volume.rolling(20).mean().iloc[-1]
        )

        volume_ratio = (
            float(
                volume.iloc[-1] / avg_volume
            )
            if avg_volume > 0 else 0
        )

        previous_high = float(
            high.iloc[-253:-1].max()
        )

        high52 = float(
            high.tail(252).max()
        )

        e21 = float(
            ema21.iloc[-1]
        )

        e50 = float(
            ema50.iloc[-1]
        )

        d50 = float(
            dma50.iloc[-1]
        )

        d200 = float(
            dma200.iloc[-1]
        )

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

        breakout_score = (
            20 if breakout else 0
        )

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

            "Stock": symbol.replace(
                ".NS",
                ""
            ),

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

            "Volume Ratio": round(
                volume_ratio,
                2
            ),

            "52W High": round(
                high52,
                2
            ),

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


# ============================================================
# PART 1 COMPLETED
# ============================================================
# ============================================================
# PART 2 - AUTOMATIC TRADE TRACKING ENGINE
# ============================================================


# ============================================================
# TRADE DATABASE
# ============================================================

TRADE_COLUMNS = [
    "Trade ID",
    "Scan Date",
    "Stock",
    "Entry Price",
    "Stop Loss",
    "Target 1",
    "Target 2",
    "Smart Score",
    "Signal",
    "Highest Price",
    "Lowest Price",
    "Trade Status",
    "Exit Price",
    "Actual Return %",
    "Exit Date"
]


# ============================================================
# LOAD TRADE HISTORY
# ============================================================

def load_trade_history():

    df = load_csv_safe(TRADE_FILE)

    for col in TRADE_COLUMNS:

        if col not in df.columns:

            df[col] = np.nan

    return df[TRADE_COLUMNS]


# ============================================================
# SAVE TRADE HISTORY
# ============================================================

def save_trade_history(df):

    backup_file = TRADE_FILE + ".bak"

    if os.path.exists(TRADE_FILE):

        try:

            import shutil

            shutil.copy2(
                TRADE_FILE,
                backup_file
            )

        except Exception:

            pass

    df.to_csv(
        TRADE_FILE,
        index=False
    )


# ============================================================
# CHECK ACTIVE TRADE
# ============================================================

def get_active_trade(stock):

    trades = load_trade_history()

    if trades.empty:

        return None

    active = trades[
        (trades["Stock"].astype(str) == str(stock))
        &
        (trades["Trade Status"] == "ACTIVE")
    ]

    if active.empty:

        return None

    return active.iloc[-1]


# ============================================================
# CREATE NEW BUY TRADE
# ============================================================

def create_new_trade(row):

    stock = str(row["Stock"])

    # Existing active trade protection

    active_trade = get_active_trade(stock)

    if active_trade is not None:

        return False

    trades = load_trade_history()

    trade_id = str(uuid.uuid4())

    new_trade = {

        "Trade ID": trade_id,

        "Scan Date": datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        ),

        "Stock": stock,

        "Entry Price": float(row["Entry"]),

        "Stop Loss": float(row["Stop Loss"]),

        "Target 1": float(row["Target 1"]),

        "Target 2": float(row["Target 2"]),

        "Smart Score": int(row["Smart Score"]),

        "Signal": str(row["Signal"]),

        "Highest Price": float(row["Entry"]),

        "Lowest Price": float(row["Entry"]),

        "Trade Status": "ACTIVE",

        "Exit Price": np.nan,

        "Actual Return %": np.nan,

        "Exit Date": None

    }

    trades = pd.concat(
        [
            trades,
            pd.DataFrame([new_trade])
        ],
        ignore_index=True
    )

    save_trade_history(trades)

    return True


# ============================================================
# REGISTER BUY SIGNALS
# ============================================================

def register_buy_signals(df):

    if df is None or df.empty:

        return 0

    buy_df = df[
        df["Signal"].isin([
            "BUY",
            "BUY + BREAKOUT"
        ])
    ]

    created = 0

    for _, row in buy_df.iterrows():

        if create_new_trade(row):

            created += 1

    return created


# ============================================================
# UPDATE TRADE PRICE TRACKING
# ============================================================

def update_trade_tracking(raw_data_map):

    trades = load_trade_history()

    if trades.empty:

        return trades

    for index, trade in trades.iterrows():

        if trade["Trade Status"] != "ACTIVE":

            continue

        stock = str(trade["Stock"])

        symbol = stock + ".NS"

        if symbol not in raw_data_map:

            continue

        data = raw_data_map[symbol]

        if data is None or data.empty:

            continue

        entry = float(trade["Entry Price"])

        stop = float(trade["Stop Loss"])

        target1 = float(trade["Target 1"])

        target2 = float(trade["Target 2"])

        highest = float(trade["Highest Price"])

        lowest = float(trade["Lowest Price"])

        # Only candles after the trade-entry date.
        # The entry date is excluded because the signal may
        # have been generated using that day's closing price.

        entry_date = pd.to_datetime(
            trade["Scan Date"]
        ).date()

        dates = pd.to_datetime(
            data.index
        ).date

        future_data = data[
            np.array(dates) > entry_date
        ]

        if future_data.empty:

            continue

        status = "ACTIVE"

        exit_price = np.nan

        exit_date = None

        for candle_date, candle in future_data.iterrows():

            candle_high = float(candle["High"])

            candle_low = float(candle["Low"])

            highest = max(
                highest,
                candle_high
            )

            lowest = min(
                lowest,
                candle_low
            )

            hit_stop = candle_low <= stop

            hit_target1 = candle_high >= target1

            hit_target2 = candle_high >= target2

            # Ambiguous: both SL and target touched
            # in the same daily candle.

            if hit_stop and (
                hit_target1 or hit_target2
            ):

                status = "AMBIGUOUS"

                exit_date = str(
                    candle_date.date()
                )

                break

            if hit_stop:

                status = "STOP LOSS HIT"

                exit_price = stop

                exit_date = str(
                    candle_date.date()
                )

                break

            if hit_target2:

                status = "TARGET 2 HIT"

                exit_price = target2

                exit_date = str(
                    candle_date.date()
                )

                break

            if hit_target1:

                status = "TARGET 1 HIT"

                exit_price = target1

                exit_date = str(
                    candle_date.date()
                )

                break

        trades.at[
            index,
            "Highest Price"
        ] = highest

        trades.at[
            index,
            "Lowest Price"
        ] = lowest

        trades.at[
            index,
            "Trade Status"
        ] = status

        if status != "ACTIVE":

            trades.at[
                index,
                "Exit Date"
            ] = exit_date

            if status != "AMBIGUOUS":

                trades.at[
                    index,
                    "Exit Price"
                ] = exit_price

                actual_return = (
                    (exit_price - entry)
                    / entry
                ) * 100

                trades.at[
                    index,
                    "Actual Return %"
                ] = round(
                    actual_return,
                    2
                )

    save_trade_history(trades)

    return trades


# ============================================================
# MANUAL TRADE HISTORY DOWNLOAD
# ============================================================

def trade_history_download():

    trades = load_trade_history()

    return trades.to_csv(
        index=False
    ).encode("utf-8-sig")


# ============================================================
# PART 2 COMPLETED
# ============================================================
# ============================================================
# PART 3 - STRATEGY PERFORMANCE ENGINE
# ============================================================


# ============================================================
# PERFORMANCE SUMMARY
# ============================================================

def calculate_strategy_performance():

    trades = load_trade_history()

    if trades.empty:

        return {

            "Total BUY Trades": 0,
            "Target 1 Hit": 0,
            "Target 2 Hit": 0,
            "Stop Loss Hit": 0,
            "Active Trades": 0,
            "Ambiguous Trades": 0,
            "Win Rate %": 0,
            "Average Return %": 0,
            "Total Profit / Loss %": 0

        }

    total = len(trades)

    target1 = (
        trades["Trade Status"] == "TARGET 1 HIT"
    ).sum()

    target2 = (
        trades["Trade Status"] == "TARGET 2 HIT"
    ).sum()

    stop_loss = (
        trades["Trade Status"] == "STOP LOSS HIT"
    ).sum()

    active = (
        trades["Trade Status"] == "ACTIVE"
    ).sum()

    ambiguous = (
        trades["Trade Status"] == "AMBIGUOUS"
    ).sum()

    completed = trades[
        trades["Trade Status"].isin([
            "TARGET 1 HIT",
            "TARGET 2 HIT",
            "STOP LOSS HIT"
        ])
    ].copy()

    wins = (
        (completed["Trade Status"] == "TARGET 1 HIT")
        |
        (completed["Trade Status"] == "TARGET 2 HIT")
    ).sum()

    decisive = len(completed)

    win_rate = (
        wins / decisive * 100
        if decisive > 0
        else 0
    )

    returns = pd.to_numeric(
        completed["Actual Return %"],
        errors="coerce"
    ).dropna()

    average_return = (
        returns.mean()
        if not returns.empty
        else 0
    )

    total_return = returns.sum()

    return {

        "Total BUY Trades": total,

        "Target 1 Hit": int(target1),

        "Target 2 Hit": int(target2),

        "Stop Loss Hit": int(stop_loss),

        "Active Trades": int(active),

        "Ambiguous Trades": int(ambiguous),

        "Win Rate %": round(
            win_rate,
            2
        ),

        "Average Return %": round(
            average_return,
            2
        ),

        "Total Profit / Loss %": round(
            total_return,
            2
        )

    }


# ============================================================
# TOP 10 HISTORY DATABASE
# ============================================================

TOP10_COLUMNS = [

    "Scan ID",
    "Scan Date",
    "Rank",
    "Stock",
    "Entry",
    "Stop Loss",
    "Target 1",
    "Target 2",
    "Smart Score",
    "Trade Status",
    "Actual Return %"

]


def load_top10_history():

    df = load_csv_safe(
        TOP10_FILE
    )

    for col in TOP10_COLUMNS:

        if col not in df.columns:

            df[col] = np.nan

    return df[TOP10_COLUMNS]


def save_top10_history(df):

    df.to_csv(
        TOP10_FILE,
        index=False
    )


# ============================================================
# RECORD TOP 10 OF EACH SCAN
# ============================================================

def record_top10(top10):

    if top10 is None or top10.empty:

        return

    history = load_top10_history()

    scan_id = str(uuid.uuid4())

    scan_date = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    rows = []

    for rank, (_, row) in enumerate(
        top10.iterrows(),
        start=1
    ):

        rows.append({

            "Scan ID": scan_id,

            "Scan Date": scan_date,

            "Rank": rank,

            "Stock": row["Stock"],

            "Entry": row["Entry"],

            "Stop Loss": row["Stop Loss"],

            "Target 1": row["Target 1"],

            "Target 2": row["Target 2"],

            "Smart Score": row["Smart Score"],

            "Trade Status": "ACTIVE",

            "Actual Return %": np.nan

        })

    new_history = pd.DataFrame(rows)

    history = pd.concat(
        [
            history,
            new_history
        ],
        ignore_index=True
    )

    save_top10_history(history)


# ============================================================
# UPDATE TOP 10 PERFORMANCE
# ============================================================

def update_top10_performance():

    top10 = load_top10_history()

    trades = load_trade_history()

    if top10.empty or trades.empty:

        return top10

    for index, row in top10.iterrows():

        matching = trades[
            (
                trades["Stock"].astype(str)
                == str(row["Stock"])
            )
            &
            (
                pd.to_datetime(
                    trades["Scan Date"]
                ).dt.strftime("%Y-%m-%d %H:%M:%S")
                == str(row["Scan Date"])
            )
        ]

        if matching.empty:

            continue

        trade = matching.iloc[-1]

        top10.at[
            index,
            "Trade Status"
        ] = trade["Trade Status"]

        top10.at[
            index,
            "Actual Return %"
        ] = trade["Actual Return %"]

    save_top10_history(top10)

    return top10


# ============================================================
# TOP 10 PERFORMANCE SUMMARY
# ============================================================

def calculate_top10_performance():

    top10 = update_top10_performance()

    if top10.empty:

        return {

            "Total": 0,
            "Target 1": 0,
            "Target 2": 0,
            "Stop Loss": 0,
            "Active": 0,
            "Ambiguous": 0

        }

    return {

        "Total": len(top10),

        "Target 1": int(
            (
                top10["Trade Status"]
                == "TARGET 1 HIT"
            ).sum()
        ),

        "Target 2": int(
            (
                top10["Trade Status"]
                == "TARGET 2 HIT"
            ).sum()
        ),

        "Stop Loss": int(
            (
                top10["Trade Status"]
                == "STOP LOSS HIT"
            ).sum()
        ),

        "Active": int(
            (
                top10["Trade Status"]
                == "ACTIVE"
            ).sum()
        ),

        "Ambiguous": int(
            (
                top10["Trade Status"]
                == "AMBIGUOUS"
            ).sum()
        )

    }


# ============================================================
# FLUOROCHEM BENCHMARK COMPARISON
# ============================================================

def fluorochem_comparison():

    trades = load_trade_history()

    if trades.empty:

        return pd.DataFrame()

    fluorochem = trades[
        trades["Stock"].astype(str).str.upper()
        == "FLUOROCHEM"
    ]

    if fluorochem.empty:

        return pd.DataFrame()

    benchmark = fluorochem.iloc[-1]

    comparison = trades.copy()

    comparison["Score Difference"] = (
        pd.to_numeric(
            comparison["Smart Score"],
            errors="coerce"
        )
        -
        pd.to_numeric(
            benchmark["Smart Score"],
            errors="coerce"
        )
    )

    comparison["Return Difference %"] = (
        pd.to_numeric(
            comparison["Actual Return %"],
            errors="coerce"
        )
        -
        pd.to_numeric(
            pd.Series([
                benchmark["Actual Return %"]
            ]),
            errors="coerce"
        ).iloc[0]
    )

    comparison["Benchmark"] = np.where(
        comparison["Stock"].astype(str).str.upper()
        == "FLUOROCHEM",
        "YES",
        "NO"
    )

    return comparison


# ============================================================
# PERFORMANCE CSV EXPORT
# ============================================================

def performance_csv():

    trades = load_trade_history()

    return trades.to_csv(
        index=False
    ).encode("utf-8-sig")


# ============================================================
# PART 3 COMPLETED
# ============================================================
# ============================================================
# PART 4 - SWING MOMENTUM DISCOVERY
# ============================================================


# ============================================================
# DISCOVERY DATABASE COLUMNS
# ============================================================

DISCOVERY_COLUMNS = [

    "Scan ID",
    "Scan Date",
    "Stock",
    "Price",
    "Smart Score",
    "RSI",
    "Volume Ratio",
    "Trend Score",
    "Breakout Score",
    "EMA Score",
    "Signal",
    "Discovery Status"

]


# ============================================================
# LOAD DISCOVERY HISTORY
# ============================================================

def load_discovery_history():

    df = load_csv_safe(
        DISCOVERY_FILE
    )

    for col in DISCOVERY_COLUMNS:

        if col not in df.columns:

            df[col] = np.nan

    return df[DISCOVERY_COLUMNS]


# ============================================================
# SAVE DISCOVERY HISTORY
# ============================================================

def save_discovery_history(df):

    df.to_csv(
        DISCOVERY_FILE,
        index=False
    )


# ============================================================
# SWING MOMENTUM DISCOVERY
# ============================================================

def analyse_swing_discovery(df):

    if df is None or df.empty:

        return pd.DataFrame()

    data = df.copy()

    # Original BUY stocks excluded.
    # Their records remain in the Original BUY section.

    original_buy = data[
        data["Signal"].isin([
            "BUY",
            "BUY + BREAKOUT"
        ])
    ]

    discovery = data[
        ~data["Signal"].isin([
            "BUY",
            "BUY + BREAKOUT"
        ])
    ].copy()

    if discovery.empty:

        return pd.DataFrame()

    # ========================================================
    # DISCOVERY CONDITIONS
    # ========================================================

    discovery["Discovery Status"] = np.select(

        [

            (
                (discovery["Trend Score"] >= 30)
                &
                (discovery["RSI"] >= 50)
                &
                (discovery["RSI"] <= 70)
                &
                (discovery["Volume Ratio"] >= 1.2)
            ),

            (
                (discovery["Trend Score"] >= 15)
                &
                (discovery["RSI"] >= 50)
                &
                (discovery["RSI"] <= 70)
                &
                (discovery["Volume Ratio"] >= 1.5)
            )

        ],

        [

            "STRONG SWING DISCOVERY",

            "MOMENTUM DISCOVERY"

        ],

        default="WATCH DISCOVERY"

    )

    # ========================================================
    # REMOVE WEAK DISCOVERY STOCKS
    # ========================================================

    discovery = discovery[
        discovery["Discovery Status"].isin([
            "STRONG SWING DISCOVERY",
            "MOMENTUM DISCOVERY"
        ])
    ].copy()

    if discovery.empty:

        return pd.DataFrame()

    # ========================================================
    # RANKING
    # ========================================================

    discovery = discovery.sort_values(

        [
            "Smart Score",
            "Volume Ratio",
            "Trend Score"
        ],

        ascending=[
            False,
            False,
            False
        ]

    )

    discovery = (
        discovery
        .head(10)
        .reset_index(drop=True)
    )

    return discovery


# ============================================================
# RECORD SWING DISCOVERY
# ============================================================

def record_swing_discovery(discovery):

    if discovery is None or discovery.empty:

        return

    history = load_discovery_history()

    scan_id = str(
        uuid.uuid4()
    )

    scan_date = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    new_rows = []

    for _, row in discovery.iterrows():

        new_rows.append({

            "Scan ID": scan_id,

            "Scan Date": scan_date,

            "Stock": row["Stock"],

            "Price": row["Price"],

            "Smart Score": row["Smart Score"],

            "RSI": row["RSI"],

            "Volume Ratio": row["Volume Ratio"],

            "Trend Score": row["Trend Score"],

            "Breakout Score": row["Breakout Score"],

            "EMA Score": row["EMA Score"],

            "Signal": row["Signal"],

            "Discovery Status": row["Discovery Status"]

        })

    new_df = pd.DataFrame(
        new_rows
    )

    history = pd.concat(
        [
            history,
            new_df
        ],
        ignore_index=True
    )

    save_discovery_history(history)


# ============================================================
# FLUOROCHEM DISCOVERY COMPARISON
# ============================================================

def compare_discovery_with_fluorochem(discovery):

    if discovery is None or discovery.empty:

        return pd.DataFrame()

    benchmark = discovery[
        discovery["Stock"].astype(str).str.upper()
        == "FLUOROCHEM"
    ]

    if benchmark.empty:

        return discovery.copy()

    benchmark_score = float(
        benchmark.iloc[0]["Smart Score"]
    )

    result = discovery.copy()

    result["FLUOROCHEM Score Difference"] = (
        result["Smart Score"]
        - benchmark_score
    )

    result["Benchmark Stock"] = np.where(

        result["Stock"].astype(str).str.upper()
        == "FLUOROCHEM",

        "YES",

        "NO"

    )

    return result


# ============================================================
# DISCOVERY HISTORY EXPORT
# ============================================================

def discovery_history_download():

    history = load_discovery_history()

    return history.to_csv(
        index=False
    ).encode("utf-8-sig")


# ============================================================
# PART 4 COMPLETED
# ============================================================
# ============================================================
# PART 5 - FLUOROCHEM ADVANCED BENCHMARK COMPARISON
# ============================================================


# ============================================================
# BENCHMARK STOCK
# ============================================================

BENCHMARK_STOCK = "FLUOROCHEM"


# ============================================================
# LOAD ORIGINAL BUY DATA
# ============================================================

def get_original_buy_stocks(df):

    if df is None or df.empty:

        return pd.DataFrame()

    return df[
        df["Signal"].isin([
            "BUY",
            "BUY + BREAKOUT"
        ])
    ].copy()


# ============================================================
# FLUOROCHEM COMPARISON
# ============================================================

def advanced_fluorochem_comparison(df):

    if df is None or df.empty:

        return pd.DataFrame()

    buy_df = get_original_buy_stocks(df)

    if buy_df.empty:

        return pd.DataFrame()

    # Benchmark must exist in today's BUY list.

    benchmark = buy_df[
        buy_df["Stock"].astype(str).str.upper()
        == BENCHMARK_STOCK
    ]

    if benchmark.empty:

        return pd.DataFrame()

    benchmark_row = benchmark.iloc[0]

    benchmark_score = float(
        benchmark_row["Smart Score"]
    )

    benchmark_rsi = float(
        benchmark_row["RSI"]
    )

    benchmark_volume = float(
        benchmark_row["Volume Ratio"]
    )

    benchmark_trend = float(
        benchmark_row["Trend Score"]
    )

    benchmark_breakout = float(
        benchmark_row["Breakout Score"]
    )

    benchmark_ema = float(
        benchmark_row["EMA Score"]
    )

    comparison = buy_df.copy()

    # ========================================================
    # SCORE DIFFERENCES
    # ========================================================

    comparison["Smart Score Difference"] = (
        comparison["Smart Score"]
        - benchmark_score
    )

    comparison["RSI Difference"] = (
        comparison["RSI"]
        - benchmark_rsi
    )

    comparison["Volume Difference"] = (
        comparison["Volume Ratio"]
        - benchmark_volume
    )

    comparison["Trend Difference"] = (
        comparison["Trend Score"]
        - benchmark_trend
    )

    comparison["Breakout Difference"] = (
        comparison["Breakout Score"]
        - benchmark_breakout
    )

    comparison["EMA Difference"] = (
        comparison["EMA Score"]
        - benchmark_ema
    )

    # ========================================================
    # BENCHMARK IDENTIFICATION
    # ========================================================

    comparison["Benchmark"] = np.where(

        comparison["Stock"].astype(str).str.upper()
        == BENCHMARK_STOCK,

        "BENCHMARK",

        "COMPARISON"

    )

    # ========================================================
    # COMPARISON RANKING
    # ========================================================

    comparison = comparison.sort_values(

        [
            "Volume Ratio",
            "Trend Score",
            "Smart Score"
        ],

        ascending=[
            False,
            False,
            False
        ]

    ).reset_index(drop=True)

    comparison.insert(

        0,

        "Comparison Rank",

        range(
            1,
            len(comparison) + 1
        )

    )

    return comparison


# ============================================================
# HISTORICAL ACTUAL PERFORMANCE COMPARISON
# ============================================================

def fluorochem_actual_performance():

    trades = load_trade_history()

    if trades.empty:

        return pd.DataFrame()

    trades["Actual Return %"] = pd.to_numeric(
        trades["Actual Return %"],
        errors="coerce"
    )

    trades["Smart Score"] = pd.to_numeric(
        trades["Smart Score"],
        errors="coerce"
    )

    completed = trades[
        trades["Trade Status"].isin([
            "TARGET 1 HIT",
            "TARGET 2 HIT",
            "STOP LOSS HIT"
        ])
    ].copy()

    if completed.empty:

        return pd.DataFrame()

    summary = completed.groupby(
        "Stock"
    ).agg(

        Total_Trades=(
            "Trade ID",
            "count"
        ),

        Average_Return=(
            "Actual Return %",
            "mean"
        ),

        Average_Smart_Score=(
            "Smart Score",
            "mean"
        )

    ).reset_index()

    summary = summary.rename(

        columns={

            "Total_Trades": "Completed Trades",

            "Average_Return": "Average Return %",

            "Average_Smart_Score": "Average Smart Score"

        }

    )

    benchmark = summary[
        summary["Stock"].astype(str).str.upper()
        == BENCHMARK_STOCK
    ]

    if not benchmark.empty:

        benchmark_return = float(
            benchmark.iloc[0]["Average Return %"]
        )

        summary["Return Difference vs FLUOROCHEM"] = (
            summary["Average Return %"]
            - benchmark_return
        )

    else:

        summary["Return Difference vs FLUOROCHEM"] = np.nan

    summary = summary.sort_values(

        "Average Return %",

        ascending=False

    ).reset_index(drop=True)

    return summary


# ============================================================
# BENCHMARK PERFORMANCE RANKING
# ============================================================

def benchmark_performance_ranking(df):

    if df is None or df.empty:

        return pd.DataFrame()

    comparison = advanced_fluorochem_comparison(df)

    if comparison.empty:

        return pd.DataFrame()

    columns = [

        "Comparison Rank",
        "Stock",
        "Smart Score",
        "RSI",
        "Volume Ratio",
        "Trend Score",
        "Breakout Score",
        "EMA Score",
        "Smart Score Difference",
        "Volume Difference",
        "Benchmark"

    ]

    available = [

        col for col in columns

        if col in comparison.columns

    ]

    return comparison[available].copy()


# ============================================================
# BENCHMARK CSV EXPORT
# ============================================================

def benchmark_csv_download(df):

    comparison = advanced_fluorochem_comparison(df)

    return comparison.to_csv(
        index=False
    ).encode("utf-8-sig")


# ============================================================
# PART 5 COMPLETED
# ============================================================
# ============================================================
# PART 6 - DAILY SCAN HISTORY SYSTEM
# ============================================================

import uuid

# ============================================================
# FILE CONFIGURATION
# ============================================================

SCAN_HISTORY_FILE = "anand_daily_scan_history.csv"

TOP10_HISTORY_FILE = "anand_top10_history.csv"


# ============================================================
# SAFE CSV LOADER
# ============================================================

def load_csv_safe(file_path):

    try:

        if os.path.exists(file_path):

            return pd.read_csv(file_path)

    except Exception:

        pass

    return pd.DataFrame()


# ============================================================
# SAVE DAILY SCAN HISTORY
# ============================================================

def save_daily_scan_history(df):

    if df is None or df.empty:

        return None

    scan_id = str(uuid.uuid4())

    scan_date = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    history = df.copy()

    history.insert(
        0,
        "Scan ID",
        scan_id
    )

    history.insert(
        1,
        "Scan Date",
        scan_date
    )

    old_history = load_csv_safe(
        SCAN_HISTORY_FILE
    )

    updated_history = pd.concat(
        [
            old_history,
            history
        ],
        ignore_index=True
    )

    updated_history.to_csv(
        SCAN_HISTORY_FILE,
        index=False
    )

    return scan_id


# ============================================================
# SAVE TOP 10 HISTORY
# ============================================================

def save_top10_history(df, scan_id):

    if df is None or df.empty:

        return

    history = df.copy()

    history.insert(
        0,
        "Scan ID",
        scan_id
    )

    history.insert(
        1,
        "Scan Date",
        datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )
    )

    old_history = load_csv_safe(
        TOP10_HISTORY_FILE
    )

    updated_history = pd.concat(
        [
            old_history,
            history
        ],
        ignore_index=True
    )

    updated_history.to_csv(
        TOP10_HISTORY_FILE,
        index=False
    )


# ============================================================
# LOAD DAILY HISTORY
# ============================================================

def get_daily_scan_history():

    return load_csv_safe(
        SCAN_HISTORY_FILE
    )


# ============================================================
# LOAD TOP 10 HISTORY
# ============================================================

def get_top10_scan_history():

    return load_csv_safe(
        TOP10_HISTORY_FILE
    )


# ============================================================
# STOCK WISE HISTORY
# ============================================================

def get_stock_history(stock_symbol):

    history = get_daily_scan_history()

    if history.empty:

        return pd.DataFrame()

    return history[
        history["Stock"].astype(str).str.upper()
        == stock_symbol.upper()
    ].copy()


# ============================================================
# FLUOROCHEM HISTORICAL SCANS
# ============================================================

def get_fluorochem_history():

    return get_stock_history(
        "FLUOROCHEM"
    )


# ============================================================
# HISTORY CSV DOWNLOAD
# ============================================================

def download_daily_history():

    history = get_daily_scan_history()

    return history.to_csv(
        index=False
    ).encode("utf-8-sig")


def download_top10_history():

    history = get_top10_scan_history()

    return history.to_csv(
        index=False
    ).encode("utf-8-sig")


# ============================================================
# HISTORY SUMMARY
# ============================================================

def get_history_summary():

    history = get_daily_scan_history()

    if history.empty:

        return {

            "Total Scans": 0,

            "Total Records": 0,

            "Unique Stocks": 0

        }

    return {

        "Total Scans": history["Scan ID"].nunique(),

        "Total Records": len(history),

        "Unique Stocks": history["Stock"].nunique()

    }


# ============================================================
# PART 6 COMPLETED
# ============================================================
============================================================

ANAND STOCK SCANNER PRO V8.3

PART 7 - ADVANCED STRATEGY VALIDATION ENGINE

============================================================

============================================================

VALIDATION SETTINGS

============================================================

VALIDATION_STATUSES = [
"TARGET 1 HIT",
"TARGET 2 HIT",
"STOP LOSS HIT",
"ACTIVE",
"AMBIGUOUS"
]

============================================================

LOAD VALIDATION DATA

============================================================

def load_validation_data():

trades = load_trade_history()

if trades.empty:
    return pd.DataFrame()

trades = trades.copy()

trades["Smart Score"] = pd.to_numeric(
    trades["Smart Score"],
    errors="coerce"
)

trades["Actual Return %"] = pd.to_numeric(
    trades["Actual Return %"],
    errors="coerce"
)

trades["Entry Price"] = pd.to_numeric(
    trades["Entry Price"],
    errors="coerce"
)

return trades

============================================================

COMPLETED TRADE VALIDATION

============================================================

def get_completed_validation_trades():

trades = load_validation_data()

if trades.empty:
    return pd.DataFrame()

completed = trades[
    trades["Trade Status"].isin([
        "TARGET 1 HIT",
        "TARGET 2 HIT",
        "STOP LOSS HIT"
    ])
].copy()

return completed

============================================================

STRATEGY SUCCESS RATE

============================================================

def calculate_advanced_success_rate():

trades = load_validation_data()

if trades.empty:

    return {
        "Total Trades": 0,
        "Completed Trades": 0,
        "Winning Trades": 0,
        "Losing Trades": 0,
        "Active Trades": 0,
        "Ambiguous Trades": 0,
        "Success Rate %": 0,
        "Average Return %": 0,
        "Total Return %": 0
    }

completed = trades[
    trades["Trade Status"].isin([
        "TARGET 1 HIT",
        "TARGET 2 HIT",
        "STOP LOSS HIT"
    ])
].copy()

wins = completed[
    completed["Trade Status"].isin([
        "TARGET 1 HIT",
        "TARGET 2 HIT"
    ])
]

losses = completed[
    completed["Trade Status"] == "STOP LOSS HIT"
]

active = trades[
    trades["Trade Status"] == "ACTIVE"
]

ambiguous = trades[
    trades["Trade Status"] == "AMBIGUOUS"
]

decisive = len(completed)

success_rate = (
    len(wins) / decisive * 100
    if decisive > 0 else 0
)

returns = pd.to_numeric(
    completed["Actual Return %"],
    errors="coerce"
).dropna()

average_return = (
    returns.mean()
    if not returns.empty else 0
)

total_return = (
    returns.sum()
    if not returns.empty else 0
)

return {

    "Total Trades": len(trades),

    "Completed Trades": len(completed),

    "Winning Trades": len(wins),

    "Losing Trades": len(losses),

    "Active Trades": len(active),

    "Ambiguous Trades": len(ambiguous),

    "Success Rate %": round(
        success_rate, 2
    ),

    "Average Return %": round(
        average_return, 2
    ),

    "Total Return %": round(
        total_return, 2
    )

}

============================================================

STOCK WISE PERFORMANCE

============================================================

def calculate_stock_wise_performance():

completed = get_completed_validation_trades()

if completed.empty:
    return pd.DataFrame()

result = completed.groupby(
    "Stock"
).agg(

    Total_Trades=(
        "Trade ID",
        "count"
    ),

    Average_Return=(
        "Actual Return %",
        "mean"
    ),

    Total_Return=(
        "Actual Return %",
        "sum"
    ),

    Average_Score=(
        "Smart Score",
        "mean"
    )

).reset_index()

wins = completed[
    completed["Trade Status"].isin([
        "TARGET 1 HIT",
        "TARGET 2 HIT"
    ])
].groupby("Stock").size()

result["Winning Trades"] = (
    result["Stock"]
    .map(wins)
    .fillna(0)
    .astype(int)
)

result["Success Rate %"] = (
    result["Winning Trades"]
    / result["Total_Trades"]
    * 100
)

result.rename(

    columns={

        "Total_Trades": "Completed Trades",

        "Average_Return": "Average Return %",

        "Total_Return": "Total Return %",

        "Average_Score": "Average Smart Score"

    },

    inplace=True

)

return result.sort_values(
    "Success Rate %",
    ascending=False
).reset_index(drop=True)

============================================================

SMART SCORE PERFORMANCE ANALYSIS

============================================================

def calculate_score_wise_performance():

completed = get_completed_validation_trades()

if completed.empty:
    return pd.DataFrame()

completed["Score Category"] = pd.cut(

    completed["Smart Score"],

    bins=[
        -1,
        50,
        60,
        70,
        80,
        90,
        101
    ],

    labels=[
        "Below 50",
        "50-60",
        "60-70",
        "70-80",
        "80-90",
        "90-100"
    ]

)

result = completed.groupby(
    "Score Category",
    observed=False
).agg(

    Total_Trades=(
        "Trade ID",
        "count"
    ),

    Average_Return=(
        "Actual Return %",
        "mean"
    )

).reset_index()

wins = completed[
    completed["Trade Status"].isin([
        "TARGET 1 HIT",
        "TARGET 2 HIT"
    ])
].groupby("Score Category", observed=False).size()

result["Winning Trades"] = (
    result["Score Category"]
    .map(wins)
    .fillna(0)
    .astype(int)
)

result["Success Rate %"] = np.where(

    result["Total_Trades"] > 0,

    result["Winning Trades"]
    / result["Total_Trades"]
    * 100,

    0

)

return result

============================================================

FLUOROCHEM HISTORICAL BENCHMARK

============================================================

def calculate_fluorochem_benchmark_performance():

completed = get_completed_validation_trades()

if completed.empty:
    return pd.DataFrame()

completed["Stock"] = (
    completed["Stock"]
    .astype(str)
    .str.upper()
)

benchmark = completed[
    completed["Stock"] == "FLUOROCHEM"
]

if benchmark.empty:
    return pd.DataFrame()

benchmark_win_rate = (
    benchmark["Trade Status"].isin([
        "TARGET 1 HIT",
        "TARGET 2 HIT"
    ]).mean() * 100
)

benchmark_average_return = (
    benchmark["Actual Return %"].mean()
)

comparison = completed.groupby(
    "Stock"
).agg(

    Total_Trades=(
        "Trade ID",
        "count"
    ),

    Average_Return=(
        "Actual Return %",
        "mean"
    )

).reset_index()

comparison["Success Rate %"] = (

    comparison["Stock"].map(

        completed[
            completed["Trade Status"].isin([
                "TARGET 1 HIT",
                "TARGET 2 HIT"
            ])
        ].groupby("Stock").size()

    ).fillna(0)

    /

    comparison["Total_Trades"]

    * 100

)

comparison["Return Difference vs FLUOROCHEM"] = (

    comparison["Average_Return"]
    - benchmark_average_return

)

comparison["Success Difference vs FLUOROCHEM"] = (

    comparison["Success Rate %"]
    - benchmark_win_rate

)

return comparison.sort_values(
    "Average_Return",
    ascending=False
).reset_index(drop=True)

============================================================

TRADE STATUS SUMMARY

============================================================

def calculate_trade_status_summary():

trades = load_validation_data()

if trades.empty:
    return pd.DataFrame()

summary = (
    trades["Trade Status"]
    .value_counts()
    .rename_axis("Trade Status")
    .reset_index(name="Count")
)

return summary

============================================================

VALIDATION CSV DOWNLOAD

============================================================

def download_validation_report():

report = load_validation_data()

return report.to_csv(
    index=False
).encode("utf-8-sig")

============================================================

PART 7 COMPLETED

============================================================
# ============================================================
# ANAND STOCK SCANNER PRO V8.3
# PART 12 - MASTER DUPLICATE TRADE PROTECTION
# ============================================================

import os
import uuid
import pandas as pd
import numpy as np
from datetime import datetime


# ============================================================
# MASTER TRADE DATABASE LOCK
# ============================================================

TRADE_LOCK_FILE = TRADE_FILE + ".lock"


# ============================================================
# NORMALIZE STOCK SYMBOL
# ============================================================

def normalize_stock_symbol(stock):

    return str(stock).strip().upper().replace(".NS", "")


# ============================================================
# CHECK ACTIVE TRADE
# ============================================================

def master_get_active_trade(stock):

    stock = normalize_stock_symbol(stock)

    trades = load_trade_history()

    if trades.empty:
        return None

    active = trades[
        (
            trades["Stock"]
            .apply(normalize_stock_symbol)
            == stock
        )
        &
        (
            trades["Trade Status"]
            == "ACTIVE"
        )
    ]

    if active.empty:
        return None

    return active.iloc[-1]


# ============================================================
# MASTER TRADE CREATION
# ============================================================

def master_create_new_trade(row):

    stock = normalize_stock_symbol(
        row["Stock"]
    )

    # --------------------------------------------------------
    # DUPLICATE LOCK
    # --------------------------------------------------------

    try:

        lock_fd = os.open(
            TRADE_LOCK_FILE,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY
        )

    except FileExistsError:

        return False

    try:

        trades = load_trade_history()

        # ----------------------------------------------------
        # EXISTING ACTIVE TRADE CHECK
        # ----------------------------------------------------

        if not trades.empty:

            active = trades[
                (
                    trades["Stock"]
                    .apply(normalize_stock_symbol)
                    == stock
                )
                &
                (
                    trades["Trade Status"]
                    == "ACTIVE"
                )
            ]

            if not active.empty:

                return False

        # ----------------------------------------------------
        # VALIDATE ENTRY
        # ----------------------------------------------------

        entry = float(row["Entry"])

        stop = float(row["Stop Loss"])

        target1 = float(row["Target 1"])

        target2 = float(row["Target 2"])

        if not (
            entry > stop > 0
            and target1 > entry
            and target2 > target1
        ):

            return False

        # ----------------------------------------------------
        # CREATE NEW TRADE
        # ----------------------------------------------------

        new_trade = {

            "Trade ID": str(uuid.uuid4()),

            "Scan Date": datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            ),

            "Stock": stock,

            "Entry Price": entry,

            "Stop Loss": stop,

            "Target 1": target1,

            "Target 2": target2,

            "Smart Score": int(
                row["Smart Score"]
            ),

            "Signal": str(
                row["Signal"]
            ),

            "Highest Price": entry,

            "Lowest Price": entry,

            "Trade Status": "ACTIVE",

            "Exit Price": np.nan,

            "Actual Return %": np.nan,

            "Exit Date": None

        }

        trades = pd.concat(
            [
                trades,
                pd.DataFrame([new_trade])
            ],
            ignore_index=True
        )

        save_trade_history(trades)

        return True

    except Exception as e:

        st.error(
            f"Trade creation error: {stock}: {e}"
        )

        return False

    finally:

        os.close(lock_fd)

        try:

            os.remove(TRADE_LOCK_FILE)

        except OSError:

            pass


# ============================================================
# MASTER BUY REGISTRATION
# ============================================================

def master_register_buy_signals(df):

    if df is None or df.empty:

        return 0

    buy_df = df[
        df["Signal"].isin([
            "BUY",
            "BUY + BREAKOUT"
        ])
    ]

    created = 0

    for _, row in buy_df.iterrows():

        if master_create_new_trade(row):

            created += 1

    return created


# ============================================================
# MASTER ACTIVE TRADE REPORT
# ============================================================

def master_active_trade_report():

    trades = load_trade_history()

    if trades.empty:

        return pd.DataFrame()

    return trades[
        trades["Trade Status"] == "ACTIVE"
    ].copy()


# ============================================================
# MASTER COMPLETED TRADE REPORT
# ============================================================

def master_completed_trade_report():

    trades = load_trade_history()

    if trades.empty:

        return pd.DataFrame()

    return trades[
        trades["Trade Status"].isin([
            "TARGET 1 HIT",
            "TARGET 2 HIT",
            "STOP LOSS HIT"
        ])
    ].copy()


# ============================================================
# MASTER DUPLICATE AUDIT
# ============================================================

def master_duplicate_audit():

    trades = load_trade_history()

    if trades.empty:

        return pd.DataFrame()

    active = trades[
        trades["Trade Status"] == "ACTIVE"
    ].copy()

    if active.empty:

        return pd.DataFrame()

    active["Normalized Stock"] = (
        active["Stock"]
        .apply(normalize_stock_symbol)
    )

    duplicates = active[
        active.duplicated(
            subset=["Normalized Stock"],
            keep=False
        )
    ]

    return duplicates


# ============================================================
# MASTER TRADE STATISTICS
# ============================================================

def master_trade_statistics():

    trades = load_trade_history()

    if trades.empty:

        return {

            "Total Trades": 0,
            "Active Trades": 0,
            "Completed Trades": 0,
            "Duplicate Active Stocks": 0

        }

    active = trades[
        trades["Trade Status"] == "ACTIVE"
    ]

    completed = master_completed_trade_report()

    duplicates = master_duplicate_audit()

    return {

        "Total Trades": len(trades),

        "Active Trades": len(active),

        "Completed Trades": len(completed),

        "Duplicate Active Stocks": (
            duplicates["Normalized Stock"].nunique()
            if not duplicates.empty else 0
        )

    }


# ============================================================
# MASTER PROTECTION STATUS
# ============================================================

def master_protection_status():

    statistics = master_trade_statistics()

    if statistics["Duplicate Active Stocks"] == 0:

        return "MASTER PROTECTION ACTIVE"

    return "WARNING - DUPLICATE ACTIVE TRADES FOUND"


# ============================================================
# PART 12 COMPLETED
# ============================================================
# ============================================================
# ANAND STOCK SCANNER PRO V8.3
# PART 8 - ADVANCED SWING PERFORMANCE DASHBOARD
# ============================================================


# ============================================================
# PART 8 CONFIGURATION
# ============================================================

P8_DASHBOARD_TITLE = (
    "ADVANCED SWING STRATEGY PERFORMANCE"
)


# ============================================================
# SAFE NUMERIC CONVERSION
# ============================================================

def p8_safe_number(value):

    try:

        number = float(value)

        if np.isfinite(number):
            return number

        return 0.0

    except Exception:

        return 0.0


# ============================================================
# LOAD DASHBOARD DATA
# ============================================================

def p8_load_dashboard_data():

    trades = load_trade_history()

    if trades.empty:
        return pd.DataFrame()

    trades = trades.copy()

    numeric_columns = [

        "Entry Price",
        "Stop Loss",
        "Target 1",
        "Target 2",
        "Smart Score",
        "Actual Return %",
        "Highest Price",
        "Lowest Price"

    ]

    for col in numeric_columns:

        if col in trades.columns:

            trades[col] = pd.to_numeric(
                trades[col],
                errors="coerce"
            )

    trades["Stock"] = (
        trades["Stock"]
        .astype(str)
        .str.upper()
        .str.strip()
    )

    trades["Trade Status"] = (
        trades["Trade Status"]
        .astype(str)
        .str.upper()
        .str.strip()
    )

    return trades


# ============================================================
# DASHBOARD SUMMARY
# ============================================================

def p8_calculate_dashboard_summary():

    trades = p8_load_dashboard_data()

    if trades.empty:

        return {

            "Total Trades": 0,
            "Completed Trades": 0,
            "Winning Trades": 0,
            "Losing Trades": 0,
            "Active Trades": 0,
            "Ambiguous Trades": 0,
            "Success Rate %": 0,
            "Average Return %": 0,
            "Total Return %": 0

        }

    completed = trades[
        trades["Trade Status"].isin([
            "TARGET 1 HIT",
            "TARGET 2 HIT",
            "STOP LOSS HIT"
        ])
    ]

    winning = completed[
        completed["Trade Status"].isin([
            "TARGET 1 HIT",
            "TARGET 2 HIT"
        ])
    ]

    losing = completed[
        completed["Trade Status"] == "STOP LOSS HIT"
    ]

    active = trades[
        trades["Trade Status"] == "ACTIVE"
    ]

    ambiguous = trades[
        trades["Trade Status"] == "AMBIGUOUS"
    ]

    returns = pd.to_numeric(
        completed["Actual Return %"],
        errors="coerce"
    ).dropna()

    success_rate = (

        len(winning) / len(completed) * 100

        if len(completed) > 0

        else 0

    )

    average_return = (

        returns.mean()

        if not returns.empty

        else 0

    )

    total_return = (

        returns.sum()

        if not returns.empty

        else 0

    )

    return {

        "Total Trades": len(trades),

        "Completed Trades": len(completed),

        "Winning Trades": len(winning),

        "Losing Trades": len(losing),

        "Active Trades": len(active),

        "Ambiguous Trades": len(ambiguous),

        "Success Rate %": round(
            success_rate, 2
        ),

        "Average Return %": round(
            average_return, 2
        ),

        "Total Return %": round(
            total_return, 2
        )

    }


# ============================================================
# MONTHLY PERFORMANCE
# ============================================================

def p8_monthly_performance():

    trades = p8_load_dashboard_data()

    if trades.empty:
        return pd.DataFrame()

    completed = trades[
        trades["Trade Status"].isin([
            "TARGET 1 HIT",
            "TARGET 2 HIT",
            "STOP LOSS HIT"
        ])
    ].copy()

    if completed.empty:
        return pd.DataFrame()

    completed["Exit Date"] = pd.to_datetime(
        completed["Exit Date"],
        errors="coerce"
    )

    completed = completed.dropna(
        subset=["Exit Date"]
    )

    if completed.empty:
        return pd.DataFrame()

    completed["Month"] = (
        completed["Exit Date"]
        .dt.to_period("M")
        .astype(str)
    )

    completed["Is Winner"] = (
        completed["Trade Status"].isin([
            "TARGET 1 HIT",
            "TARGET 2 HIT"
        ])
    )

    monthly = completed.groupby(
        "Month"
    ).agg(

        Total_Trades=(
            "Trade ID",
            "count"
        ),

        Average_Return=(
            "Actual Return %",
            "mean"
        ),

        Total_Return=(
            "Actual Return %",
            "sum"
        ),

        Winning_Trades=(
            "Is Winner",
            "sum"
        )

    ).reset_index()

    monthly["Success Rate %"] = (

        monthly["Winning_Trades"]
        / monthly["Total_Trades"]
        * 100

    )

    monthly.rename(

        columns={

            "Total_Trades": "Completed Trades",

            "Average_Return": "Average Return %",

            "Total_Return": "Total Return %",

            "Winning_Trades": "Winning Trades"

        },

        inplace=True

    )

    return monthly.round(2)


# ============================================================
# TOP PERFORMING STOCKS
# ============================================================

def p8_top_performing_stocks():

    result = calculate_stock_wise_performance()

    if result.empty:
        return pd.DataFrame()

    return result.sort_values(

        [
            "Success Rate %",
            "Average Return %"
        ],

        ascending=[
            False,
            False
        ]

    ).head(10).reset_index(drop=True)


# ============================================================
# LOW PERFORMING STOCKS
# ============================================================

def p8_low_performing_stocks():

    result = calculate_stock_wise_performance()

    if result.empty:
        return pd.DataFrame()

    return result.sort_values(

        "Average Return %",

        ascending=True

    ).head(10).reset_index(drop=True)


# ============================================================
# FLUOROCHEM BENCHMARK SUMMARY
# ============================================================

def p8_benchmark_summary():

    result = (
        calculate_fluorochem_benchmark_performance()
    )

    if result.empty:
        return pd.DataFrame()

    return result.copy()


# ============================================================
# PERFORMANCE DASHBOARD
# ============================================================

def p8_render_performance_dashboard():

    st.divider()

    st.title(
        "📊 PART 8 - SWING PERFORMANCE DASHBOARD"
    )

    st.caption(
        "ORIGINAL V8.3 STRATEGY PERFORMANCE VALIDATION"
    )

    summary = p8_calculate_dashboard_summary()

    # ========================================================
    # MAIN METRICS
    # ========================================================

    st.subheader(
        "📈 Overall Strategy Performance"
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Trades",
        summary["Total Trades"]
    )

    c2.metric(
        "Completed Trades",
        summary["Completed Trades"]
    )

    c3.metric(
        "Winning Trades",
        summary["Winning Trades"]
    )

    c4.metric(
        "Losing Trades",
        summary["Losing Trades"]
    )

    c5, c6, c7, c8 = st.columns(4)

    c5.metric(
        "Success Rate",
        f'{summary["Success Rate %"]}%'
    )

    c6.metric(
        "Average Return",
        f'{summary["Average Return %"]}%'
    )

    c7.metric(
        "Active Trades",
        summary["Active Trades"]
    )

    c8.metric(
        "Ambiguous Trades",
        summary["Ambiguous Trades"]
    )

    st.metric(
        "Total Return %",
        f'{summary["Total Return %"]}%'
    )

    st.info(
        "Success Rate is calculated only from completed "
        "and decisive trades. Active and ambiguous trades "
        "are excluded."
    )

    # ========================================================
    # TABS
    # ========================================================

    tab1, tab2, tab3, tab4, tab5 = st.tabs([

        "🏆 Stock Performance",

        "🎯 Score Analysis",

        "🥇 FLUOROCHEM Benchmark",

        "📅 Monthly Performance",

        "📋 Trade History"

    ])

    # ========================================================
    # TAB 1 - STOCK PERFORMANCE
    # ========================================================

    with tab1:

        st.subheader(
            "Top 10 Performing Stocks"
        )

        top_stocks = p8_top_performing_stocks()

        if not top_stocks.empty:

            st.dataframe(
                top_stocks,
                use_container_width=True,
                hide_index=True
            )

        else:

            st.warning(
                "Completed trade data not available."
            )

        st.subheader(
            "Lowest Performing Stocks"
        )

        low_stocks = p8_low_performing_stocks()

        if not low_stocks.empty:

            st.dataframe(
                low_stocks,
                use_container_width=True,
                hide_index=True
            )

    # ========================================================
    # TAB 2 - SMART SCORE ANALYSIS
    # ========================================================

    with tab2:

        st.subheader(
            "Smart Score vs Success Rate"
        )

        score_data = (
            calculate_score_wise_performance()
        )

        if not score_data.empty:

            st.dataframe(
                score_data,
                use_container_width=True,
                hide_index=True
            )

            if (
                "Score Category" in score_data.columns
                and "Success Rate %" in score_data.columns
            ):

                chart_data = score_data.set_index(
                    "Score Category"
                )[["Success Rate %"]]

                st.bar_chart(
                    chart_data
                )

        else:

            st.warning(
                "Score performance data not available."
            )

    # ========================================================
    # TAB 3 - FLUOROCHEM BENCHMARK
    # ========================================================

    with tab3:

        st.subheader(
            "FLUOROCHEM Historical Benchmark"
        )

        benchmark = p8_benchmark_summary()

        if not benchmark.empty:

            st.dataframe(
                benchmark,
                use_container_width=True,
                hide_index=True
            )

            fluorochem = benchmark[
                benchmark["Stock"] == "FLUOROCHEM"
            ]

            if not fluorochem.empty:

                st.success(
                    "FLUOROCHEM historical benchmark "
                    "data is available."
                )

        else:

            st.warning(
                "FLUOROCHEM completed trade history "
                "is not available yet."
            )

    # ========================================================
    # TAB 4 - MONTHLY PERFORMANCE
    # ========================================================

    with tab4:

        st.subheader(
            "Monthly Strategy Performance"
        )

        monthly = p8_monthly_performance()

        if not monthly.empty:

            st.dataframe(
                monthly,
                use_container_width=True,
                hide_index=True
            )

            st.bar_chart(

                monthly.set_index(
                    "Month"
                )[["Average Return %"]]

            )

        else:

            st.info(
                "Monthly performance will appear "
                "after completed trades are recorded."
            )

    # ========================================================
    # TAB 5 - TRADE HISTORY
    # ========================================================

    with tab5:

        st.subheader(
            "Complete Trade History"
        )

        trades = p8_load_dashboard_data()

        if not trades.empty:

            st.dataframe(
                trades,
                use_container_width=True,
                hide_index=True
            )

            st.download_button(

                label="📥 Download Complete Trade History",

                data=trades.to_csv(
                    index=False
                ).encode("utf-8-sig"),

                file_name="ANAND_V8_3_TRADE_HISTORY.csv",

                mime="text/csv",

                key="p8_trade_history_download"

            )

        else:

            st.warning(
                "No trade history available."
            )

    # ========================================================
    # COMPLETE PERFORMANCE REPORT
    # ========================================================

    st.divider()

    st.subheader(
        "📥 Download Performance Report"
    )

    report = p8_load_dashboard_data()

    if not report.empty:

        st.download_button(

            label="Download Strategy Performance CSV",

            data=report.to_csv(
                index=False
            ).encode("utf-8-sig"),

            file_name="ANAND_V8_3_PERFORMANCE_REPORT.csv",

            mime="text/csv",

            key="p8_performance_download"

        )

    st.success(
        "PART 8 - PERFORMANCE DASHBOARD LOADED"
    )


# ============================================================
# RUN PART 8 DASHBOARD
# ============================================================

p8_render_performance_dashboard()


# ============================================================
# PART 8 COMPLETED
# ============================================================
# ============================================================
# ANAND STOCK SCANNER PRO V8.3
# PART 9 - ADVANCED CAPITAL & RISK MANAGEMENT ENGINE
# ============================================================


# ============================================================
# PART 9 CONFIGURATION
# ============================================================

P9_TITLE = "ADVANCED CAPITAL & RISK MANAGEMENT"


# ============================================================
# SAFE NUMBER CONVERSION
# ============================================================

def p9_number(value):

    try:

        number = float(value)

        if np.isfinite(number):
            return number

        return 0.0

    except Exception:

        return 0.0


# ============================================================
# CAPITAL SETTINGS
# ============================================================

def p9_get_capital_settings():

    if "p9_capital" not in st.session_state:

        st.session_state["p9_capital"] = 100000.0

    if "p9_risk_percent" not in st.session_state:

        st.session_state["p9_risk_percent"] = 1.0

    return {

        "Capital": p9_number(
            st.session_state["p9_capital"]
        ),

        "Risk Percent": p9_number(
            st.session_state["p9_risk_percent"]
        )

    }


# ============================================================
# LOAD ACTIVE TRADES
# ============================================================

def p9_load_active_trades():

    trades = load_trade_history()

    if trades.empty:

        return pd.DataFrame()

    trades = trades.copy()

    trades["Trade Status"] = (
        trades["Trade Status"]
        .astype(str)
        .str.upper()
        .str.strip()
    )

    active = trades[
        trades["Trade Status"] == "ACTIVE"
    ].copy()

    numeric_columns = [

        "Entry Price",
        "Stop Loss",
        "Target 1",
        "Target 2",
        "Smart Score"

    ]

    for col in numeric_columns:

        active[col] = pd.to_numeric(
            active[col],
            errors="coerce"
        )

    return active


# ============================================================
# POSITION SIZE CALCULATOR
# ============================================================

def p9_calculate_position_size(
    capital,
    risk_percent,
    entry,
    stop
):

    capital = p9_number(capital)

    risk_percent = p9_number(risk_percent)

    entry = p9_number(entry)

    stop = p9_number(stop)

    if capital <= 0:

        return 0

    if entry <= 0 or stop <= 0:

        return 0

    if entry <= stop:

        return 0

    if risk_percent <= 0:

        return 0

    risk_amount = (
        capital * risk_percent / 100
    )

    risk_per_share = entry - stop

    quantity = int(
        risk_amount / risk_per_share
    )

    affordable_quantity = int(
        capital / entry
    )

    return max(
        0,
        min(
            quantity,
            affordable_quantity
        )
    )


# ============================================================
# ACTIVE TRADE RISK ANALYSIS
# ============================================================

def p9_calculate_risk_report():

    trades = p9_load_active_trades()

    if trades.empty:

        return pd.DataFrame()

    settings = p9_get_capital_settings()

    capital = settings["Capital"]

    risk_percent = settings["Risk Percent"]

    results = []

    for _, row in trades.iterrows():

        entry = p9_number(
            row["Entry Price"]
        )

        stop = p9_number(
            row["Stop Loss"]
        )

        target1 = p9_number(
            row["Target 1"]
        )

        target2 = p9_number(
            row["Target 2"]
        )

        if entry <= 0 or stop <= 0:

            continue

        if entry <= stop:

            continue

        quantity = p9_calculate_position_size(

            capital,

            risk_percent,

            entry,

            stop

        )

        investment = entry * quantity

        risk_amount = (
            entry - stop
        ) * quantity

        target1_profit = (
            target1 - entry
        ) * quantity

        target2_profit = (
            target2 - entry
        ) * quantity

        results.append({

            "Stock": row["Stock"],

            "Entry Price": round(entry, 2),

            "Stop Loss": round(stop, 2),

            "Target 1": round(target1, 2),

            "Target 2": round(target2, 2),

            "Quantity": quantity,

            "Investment": round(
                investment, 2
            ),

            "Risk Amount": round(
                risk_amount, 2
            ),

            "Target 1 Potential": round(
                target1_profit, 2
            ),

            "Target 2 Potential": round(
                target2_profit, 2
            ),

            "Smart Score": row["Smart Score"]

        })

    return pd.DataFrame(results)


# ============================================================
# PORTFOLIO RISK SUMMARY
# ============================================================

def p9_portfolio_summary():

    settings = p9_get_capital_settings()

    capital = settings["Capital"]

    report = p9_calculate_risk_report()

    if report.empty:

        return {

            "Capital": capital,

            "Total Investment": 0,

            "Available Capital": capital,

            "Total Risk": 0,

            "Capital Used %": 0,

            "Portfolio Risk %": 0,

            "Active Positions": 0

        }

    investment = report["Investment"].sum()

    risk = report["Risk Amount"].sum()

    available = capital - investment

    utilization = (

        investment / capital * 100

        if capital > 0 else 0

    )

    portfolio_risk = (

        risk / capital * 100

        if capital > 0 else 0

    )

    return {

        "Capital": round(capital, 2),

        "Total Investment": round(
            investment, 2
        ),

        "Available Capital": round(
            available, 2
        ),

        "Total Risk": round(
            risk, 2
        ),

        "Capital Used %": round(
            utilization, 2
        ),

        "Portfolio Risk %": round(
            portfolio_risk, 2
        ),

        "Active Positions": len(report)

    }


# ============================================================
# PORTFOLIO RISK STATUS
# ============================================================

def p9_risk_status():

    summary = p9_portfolio_summary()

    risk = summary["Portfolio Risk %"]

    if risk <= 2:

        return "LOW PORTFOLIO RISK"

    elif risk <= 5:

        return "MODERATE PORTFOLIO RISK"

    else:

        return "HIGH PORTFOLIO RISK"


# ============================================================
# CAPITAL MANAGEMENT DASHBOARD
# ============================================================

def p9_render_capital_dashboard():

    st.divider()

    st.title(
        "💰 PART 9 - CAPITAL & RISK MANAGEMENT"
    )

    st.caption(
        "ADVANCED SWING PORTFOLIO ANALYSIS"
    )

    # ========================================================
    # CAPITAL INPUT
    # ========================================================

    st.subheader(
        "Capital Configuration"
    )

    c1, c2 = st.columns(2)

    with c1:

        capital = st.number_input(

            "Total Trading Capital (₹)",

            min_value=1000.0,

            value=float(
                st.session_state.get(
                    "p9_capital",
                    100000.0
                )
            ),

            step=5000.0,

            key="p9_capital_input"

        )

        st.session_state["p9_capital"] = capital

    with c2:

        risk_percent = st.number_input(

            "Risk Per Trade (%)",

            min_value=0.1,

            max_value=5.0,

            value=float(
                st.session_state.get(
                    "p9_risk_percent",
                    1.0
                )
            ),

            step=0.1,

            key="p9_risk_input"

        )

        st.session_state["p9_risk_percent"] = risk_percent

    # ========================================================
    # SUMMARY
    # ========================================================

    summary = p9_portfolio_summary()

    st.subheader(
        "Portfolio Overview"
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(

        "Total Capital",

        f'₹{summary["Capital"]:,.2f}'

    )

    c2.metric(

        "Total Investment",

        f'₹{summary["Total Investment"]:,.2f}'

    )

    c3.metric(

        "Available Capital",

        f'₹{summary["Available Capital"]:,.2f}'

    )

    c4.metric(

        "Active Positions",

        summary["Active Positions"]

    )

    c5, c6, c7 = st.columns(3)

    c5.metric(

        "Total Portfolio Risk",

        f'₹{summary["Total Risk"]:,.2f}'

    )

    c6.metric(

        "Capital Utilization",

        f'{summary["Capital Used %"]}%'

    )

    c7.metric(

        "Portfolio Risk %",

        f'{summary["Portfolio Risk %"]}%'

    )

    # ========================================================
    # RISK STATUS
    # ========================================================

    status = p9_risk_status()

    if status == "LOW PORTFOLIO RISK":

        st.success(status)

    elif status == "MODERATE PORTFOLIO RISK":

        st.warning(status)

    else:

        st.error(status)

    # ========================================================
    # POSITION REPORT
    # ========================================================

    st.divider()

    st.subheader(
        "Active Position Risk Analysis"
    )

    report = p9_calculate_risk_report()

    if not report.empty:

        st.dataframe(

            report,

            use_container_width=True,

            hide_index=True

        )

        # ====================================================
        # DOWNLOAD REPORT
        # ====================================================

        st.download_button(

            label="📥 Download Capital Risk Report",

            data=report.to_csv(
                index=False
            ).encode("utf-8-sig"),

            file_name="ANAND_V8_3_CAPITAL_RISK_REPORT.csv",

            mime="text/csv",

            key="p9_capital_download"

        )

    else:

        st.info(
            "Active trade data is not available yet."
        )

    # ========================================================
    # CAPITAL UTILIZATION CHART
    # ========================================================

    st.divider()

    st.subheader(
        "Capital Utilization Analysis"
    )

    chart = pd.DataFrame({

        "Category": [

            "Invested Capital",

            "Available Capital"

        ],

        "Amount": [

            summary["Total Investment"],

            max(
                0,
                summary["Available Capital"]
            )

        ]

    })

    st.bar_chart(

        chart.set_index(
            "Category"
        )

    )

    # ========================================================
    # RISK DISCLAIMER
    # ========================================================

    st.info(
        "Position quantities are mathematical estimates "
        "based on the configured capital and stop-loss. "
        "They do not account for brokerage, taxes, slippage, "
        "price gaps or execution differences. "
        "This module does not place orders."
    )

    st.success(
        "PART 9 - CAPITAL & RISK MANAGEMENT LOADED"
    )


# ============================================================
# RUN PART 9
# ============================================================

p9_render_capital_dashboard()


# ============================================================
# PART 9 COMPLETED
# ============================================================
# ============================================================
# ANAND STOCK SCANNER PRO V8.3
# PART 9 - ADVANCED STRATEGY VALIDATION DASHBOARD
# ============================================================


# ============================================================
# VALIDATION DASHBOARD
# ============================================================

def display_validation_dashboard():

    st.header("📊 ADVANCED STRATEGY VALIDATION")

    st.info(
        "Original V8.3 BUY Strategy Performance Testing"
    )

    # --------------------------------------------------------
    # OVERALL PERFORMANCE
    # --------------------------------------------------------

    performance = calculate_advanced_success_rate()

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Trades",
        performance["Total Trades"]
    )

    col2.metric(
        "Completed Trades",
        performance["Completed Trades"]
    )

    col3.metric(
        "Success Rate",
        f'{performance["Success Rate %"]}%'
    )

    col4, col5, col6 = st.columns(3)

    col4.metric(
        "Winning Trades",
        performance["Winning Trades"]
    )

    col5.metric(
        "Losing Trades",
        performance["Losing Trades"]
    )

    col6.metric(
        "Active Trades",
        performance["Active Trades"]
    )

    col7, col8, col9 = st.columns(3)

    col7.metric(
        "Average Return",
        f'{performance["Average Return %"]}%'
    )

    col8.metric(
        "Total Return",
        f'{performance["Total Return %"]}%'
    )

    col9.metric(
        "Ambiguous Trades",
        performance["Ambiguous Trades"]
    )

    st.divider()

    # --------------------------------------------------------
    # STOCK WISE PERFORMANCE
    # --------------------------------------------------------

    st.subheader("🏆 STOCK WISE PERFORMANCE")

    stock_performance = (
        calculate_stock_wise_performance()
    )

    if not stock_performance.empty:

        st.dataframe(
            stock_performance,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.warning(
            "Completed trade data is not available."
        )

    st.divider()

    # --------------------------------------------------------
    # SMART SCORE PERFORMANCE
    # --------------------------------------------------------

    st.subheader("🎯 SMART SCORE PERFORMANCE")

    score_performance = (
        calculate_score_wise_performance()
    )

    if not score_performance.empty:

        st.dataframe(
            score_performance,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.warning(
            "Smart Score performance data is not available."
        )

    st.divider()

    # --------------------------------------------------------
    # FLUOROCHEM BENCHMARK
    # --------------------------------------------------------

    st.subheader(
        "🥇 FLUOROCHEM BENCHMARK PERFORMANCE"
    )

    benchmark = (
        calculate_fluorochem_benchmark_performance()
    )

    if not benchmark.empty:

        st.dataframe(
            benchmark,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "FLUOROCHEM completed trade history is not available."
        )

    st.divider()

    # --------------------------------------------------------
    # TRADE STATUS SUMMARY
    # --------------------------------------------------------

    st.subheader("📋 TRADE STATUS SUMMARY")

    status_summary = (
        calculate_trade_status_summary()
    )

    if not status_summary.empty:

        st.dataframe(
            status_summary,
            use_container_width=True,
            hide_index=True
        )

    st.divider()

    # --------------------------------------------------------
    # DOWNLOAD VALIDATION REPORT
    # --------------------------------------------------------

    st.subheader("📥 DOWNLOAD VALIDATION REPORT")

    report = download_validation_report()

    st.download_button(
        label="Download Strategy Validation CSV",
        data=report,
        file_name="anand_strategy_validation.csv",
        mime="text/csv"
    )


# ============================================================
# PART 9 COMPLETED
# ============================================================
============================================================

ANAND STOCK SCANNER PRO V8.3

PART 10 - MASTER TRADE MANAGEMENT DASHBOARD

============================================================

============================================================

MASTER TRADE MANAGEMENT DASHBOARD

============================================================

def display_master_trade_dashboard():

st.header("📊 MASTER TRADE MANAGEMENT")

st.info(
    "V8.3 ORIGINAL BUY STRATEGY | "
    "ACTIVE TRADE PROTECTION | "
    "TRADE MONITORING"
)

# --------------------------------------------------------
# MASTER STATISTICS
# --------------------------------------------------------

statistics = master_trade_statistics()

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Total Trades",
    statistics["Total Trades"]
)

col2.metric(
    "Active Trades",
    statistics["Active Trades"]
)

col3.metric(
    "Completed Trades",
    statistics["Completed Trades"]
)

col4.metric(
    "Duplicate Active Stocks",
    statistics["Duplicate Active Stocks"]
)

st.divider()

# --------------------------------------------------------
# MASTER PROTECTION STATUS
# --------------------------------------------------------

st.subheader("🔒 MASTER DUPLICATE PROTECTION")

protection = master_protection_status()

if protection == "MASTER PROTECTION ACTIVE":

    st.success(protection)

else:

    st.error(protection)

st.divider()

# --------------------------------------------------------
# ACTIVE TRADE REPORT
# --------------------------------------------------------

st.subheader("🟢 ACTIVE TRADES")

active_trades = master_active_trade_report()

if not active_trades.empty:

    st.dataframe(
        active_trades,
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        label="📥 Download Active Trades",
        data=active_trades.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="anand_active_trades.csv",
        mime="text/csv"
    )

else:

    st.info("Currently no active trades.")

st.divider()

# --------------------------------------------------------
# COMPLETED TRADE REPORT
# --------------------------------------------------------

st.subheader("🏁 COMPLETED TRADES")

completed_trades = master_completed_trade_report()

if not completed_trades.empty:

    st.dataframe(
        completed_trades,
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        label="📥 Download Completed Trades",
        data=completed_trades.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="anand_completed_trades.csv",
        mime="text/csv"
    )

else:

    st.info("No completed trades available.")
# ============================================================
# ANAND STOCK SCANNER PRO V8.3
# PART 10 - ADVANCED STOCK RANKING ENGINE
# ============================================================


# ============================================================
# CONFIGURATION
# ============================================================

P10_TITLE = "ADVANCED SWING STOCK RANKING"

P10_TOP_LIMIT = 10


# ============================================================
# SAFE NUMERIC CONVERSION
# ============================================================

def p10_number(value):

    try:

        value = float(value)

        if np.isfinite(value):
            return value

        return 0.0

    except Exception:

        return 0.0


# ============================================================
# LOAD SCAN DATA
# ============================================================

def p10_prepare_data(df):

    if df is None or df.empty:

        return pd.DataFrame()

    data = df.copy()

    required_columns = [

        "Stock",
        "Price",
        "Entry",
        "Stop Loss",
        "Target 1",
        "Target 2",
        "RSI",
        "Volume Ratio",
        "Smart Score",
        "Trend Score",
        "Breakout Score",
        "EMA Score",
        "Signal"

    ]

    for col in required_columns:

        if col not in data.columns:

            return pd.DataFrame()

    numeric_columns = [

        "Price",
        "Entry",
        "Stop Loss",
        "Target 1",
        "Target 2",
        "RSI",
        "Volume Ratio",
        "Smart Score",
        "Trend Score",
        "Breakout Score",
        "EMA Score"

    ]

    for col in numeric_columns:

        data[col] = pd.to_numeric(
            data[col],
            errors="coerce"
        )

    data = data.dropna(
        subset=[
            "Stock",
            "Price",
            "Smart Score"
        ]
    )

    data["Stock"] = (
        data["Stock"]
        .astype(str)
        .str.upper()
        .str.strip()
    )

    data["Signal"] = (
        data["Signal"]
        .astype(str)
        .str.upper()
        .str.strip()
    )

    data = data.drop_duplicates(
        subset=["Stock"],
        keep="last"
    )

    return data


# ============================================================
# STOCK ELIGIBILITY
# ============================================================

def p10_eligible_stocks(df):

    data = p10_prepare_data(df)

    if data.empty:

        return pd.DataFrame()

    eligible_signals = [

        "BUY",

        "BUY + BREAKOUT",

        "BREAKOUT",

        "WATCH"

    ]

    data = data[
        data["Signal"].isin(
            eligible_signals
        )
    ].copy()

    data = data[
        (data["Price"] > 0)
        &
        (data["Entry"] > data["Stop Loss"])
        &
        (data["Target 1"] > data["Entry"])
        &
        (data["Target 2"] > data["Target 1"])
    ].copy()

    return data


# ============================================================
# RANKING ENGINE
# ============================================================

def p10_rank_stocks(df):

    data = p10_eligible_stocks(df)

    if data.empty:

        return pd.DataFrame()

    # --------------------------------------------------------
    # SIGNAL PRIORITY
    # --------------------------------------------------------

    signal_priority = {

        "BUY + BREAKOUT": 4,

        "BUY": 3,

        "BREAKOUT": 2,

        "WATCH": 1

    }

    data["Signal Priority"] = (
        data["Signal"]
        .map(signal_priority)
        .fillna(0)
    )

    # --------------------------------------------------------
    # MOMENTUM CLASSIFICATION
    # --------------------------------------------------------

    data["Momentum Status"] = np.select(

        [

            (
                (data["RSI"] >= 50)
                &
                (data["RSI"] <= 65)
                &
                (data["Volume Ratio"] >= 1.5)
            ),

            (
                (data["RSI"] >= 45)
                &
                (data["RSI"] <= 70)
                &
                (data["Volume Ratio"] >= 1.2)
            )

        ],

        [

            "STRONG MOMENTUM",

            "GOOD MOMENTUM"

        ],

        default="NORMAL MOMENTUM"

    )

    # --------------------------------------------------------
    # RANKING
    # --------------------------------------------------------

    data = data.sort_values(

        [

            "Signal Priority",

            "Smart Score",

            "Trend Score",

            "Volume Ratio",

            "RSI"

        ],

        ascending=[

            False,

            False,

            False,

            False,

            False

        ]

    ).reset_index(drop=True)

    data.insert(

        0,

        "Rank",

        range(
            1,
            len(data) + 1
        )

    )

    # --------------------------------------------------------
    # RANKING CATEGORY
    # --------------------------------------------------------

    data["Ranking Category"] = np.select(

        [

            data["Rank"] <= 3,

            data["Rank"] <= 5,

            data["Rank"] <= 10

        ],

        [

            "TOP 3",

            "TOP 5",

            "TOP 10"

        ],

        default="OTHER"

    )

    return data


# ============================================================
# FINAL TOP 10
# ============================================================

def p10_get_top10(df):

    ranked = p10_rank_stocks(df)

    if ranked.empty:

        return pd.DataFrame()

    return ranked.head(
        P10_TOP_LIMIT
    ).copy()


# ============================================================
# FLUOROCHEM COMPARISON
# ============================================================

def p10_fluorochem_comparison(df):

    top10 = p10_get_top10(df)

    if top10.empty:

        return pd.DataFrame()

    benchmark = top10[
        top10["Stock"] == "FLUOROCHEM"
    ]

    if benchmark.empty:

        return top10.copy()

    benchmark_score = float(
        benchmark.iloc[0]["Smart Score"]
    )

    result = top10.copy()

    result["Score Difference vs FLUOROCHEM"] = (

        result["Smart Score"]
        - benchmark_score

    )

    result["Benchmark Status"] = np.where(

        result["Stock"] == "FLUOROCHEM",

        "BENCHMARK",

        "COMPARISON"

    )

    return result


# ============================================================
# RANKING SUMMARY
# ============================================================

def p10_ranking_summary(df):

    ranked = p10_rank_stocks(df)

    if ranked.empty:

        return {

            "Eligible Stocks": 0,

            "BUY Stocks": 0,

            "Breakout Stocks": 0,

            "Watch Stocks": 0,

            "Top 10 Available": 0

        }

    return {

        "Eligible Stocks": len(ranked),

        "BUY Stocks": int(
            ranked["Signal"].isin([
                "BUY",
                "BUY + BREAKOUT"
            ]).sum()
        ),

        "Breakout Stocks": int(
            (
                ranked["Signal"]
                == "BREAKOUT"
            ).sum()
        ),

        "Watch Stocks": int(
            (
                ranked["Signal"]
                == "WATCH"
            ).sum()
        ),

        "Top 10 Available": min(
            len(ranked),
            10
        )

    }


# ============================================================
# CSV EXPORT
# ============================================================

def p10_download_top10(df):

    top10 = p10_get_top10(df)

    return top10.to_csv(
        index=False
    ).encode("utf-8-sig")


# ============================================================
# RANKING DASHBOARD
# ============================================================

def p10_render_ranking_dashboard(df):

    st.divider()

    st.title(
        "🏆 PART 10 - ADVANCED SWING STOCK RANKING"
    )

    st.caption(
        "ANAND ORIGINAL V8.3 STRATEGY - STOCK SELECTION"
    )

    top10 = p10_get_top10(df)

    summary = p10_ranking_summary(df)

    # ========================================================
    # SUMMARY METRICS
    # ========================================================

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Eligible Stocks",
        summary["Eligible Stocks"]
    )

    c2.metric(
        "BUY Stocks",
        summary["BUY Stocks"]
    )

    c3.metric(
        "Breakout Stocks",
        summary["Breakout Stocks"]
    )

    c4.metric(
        "Top 10",
        summary["Top 10 Available"]
    )

    # ========================================================
    # TOP 10 TABLE
    # ========================================================

    st.subheader(
        "🥇 TOP 10 SWING STOCKS"
    )

    if top10.empty:

        st.warning(
            "Eligible swing stock data is not available."
        )

        return

    display_columns = [

        "Rank",

        "Stock",

        "Price",

        "Entry",

        "Stop Loss",

        "Target 1",

        "Target 2",

        "RSI",

        "Volume Ratio",

        "Smart Score",

        "Signal",

        "Momentum Status"

    ]

    st.dataframe(

        top10[display_columns],

        use_container_width=True,

        hide_index=True

    )

    # ========================================================
    # FLUOROCHEM COMPARISON
    # ========================================================

    st.divider()

    st.subheader(
        "FLUOROCHEM BENCHMARK COMPARISON"
    )

    comparison = p10_fluorochem_comparison(df)

    if not comparison.empty:

        st.dataframe(

            comparison,

            use_container_width=True,

            hide_index=True

        )

    # ========================================================
    # SIGNAL DISTRIBUTION
    # ========================================================

    st.divider()

    st.subheader(
        "Signal Distribution"
    )

    signal_chart = (
        top10["Signal"]
        .value_counts()
        .rename_axis("Signal")
        .reset_index(name="Stocks")
    )

    st.bar_chart(

        signal_chart.set_index(
            "Signal"
        )

    )

    # ========================================================
    # SMART SCORE CHART
    # ========================================================

    st.subheader(
        "Smart Score Comparison"
    )

    score_chart = top10[
        ["Stock", "Smart Score"]
    ].set_index("Stock")

    st.bar_chart(
        score_chart
    )

    # ========================================================
    # CSV DOWNLOAD
    # ========================================================

    st.divider()

    st.download_button(

        label="📥 DOWNLOAD TOP 10 SWING STOCKS",

        data=p10_download_top10(df),

        file_name="ANAND_V8_3_TOP10_SWING_STOCKS.csv",

        mime="text/csv",

        key="p10_top10_download"

    )

    st.success(
        "PART 10 - ADVANCED RANKING ENGINE READY"
    )


# ============================================================
# PART 10 COMPLETED
# ============================================================
# ============================================================
# ANAND STOCK SCANNER PRO V8.3
# PART 11 - ADVANCED HISTORICAL PERFORMANCE DASHBOARD
# ============================================================


# ============================================================
# DAILY HISTORY DASHBOARD
# ============================================================

def display_daily_history_dashboard():

    st.header("📅 DAILY SCAN HISTORY")

    st.info(
        "HISTORICAL SCAN TRACKING | "
        "TOP 10 HISTORY | "
        "FLUOROCHEM BENCHMARK"
    )

    # --------------------------------------------------------
    # HISTORY SUMMARY
    # --------------------------------------------------------

    summary = get_history_summary()

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Scans",
        summary["Total Scans"]
    )

    col2.metric(
        "Total Records",
        summary["Total Records"]
    )

    col3.metric(
        "Unique Stocks",
        summary["Unique Stocks"]
    )

    st.divider()

    # --------------------------------------------------------
    # COMPLETE DAILY SCAN HISTORY
    # --------------------------------------------------------

    st.subheader("📚 COMPLETE DAILY SCAN HISTORY")

    history = get_daily_scan_history()

    if not history.empty:

        if "Scan Date" in history.columns:

            history["Scan Date"] = pd.to_datetime(
                history["Scan Date"],
                errors="coerce"
            )

            history = history.sort_values(
                "Scan Date",
                ascending=False
            )

        st.dataframe(
            history,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            label="📥 Download Daily Scan History",
            data=download_daily_history(),
            file_name="anand_daily_scan_history.csv",
            mime="text/csv"
        )

    else:

        st.info(
            "Daily scan history is not available yet."
        )

    st.divider()

    # --------------------------------------------------------
    # TOP 10 HISTORICAL PERFORMANCE
    # --------------------------------------------------------

    st.subheader("🏆 HISTORICAL TOP 10")

    top10_history = get_top10_scan_history()

    if not top10_history.empty:

        st.dataframe(
            top10_history,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            label="📥 Download Top 10 History",
            data=download_top10_history(),
            file_name="anand_top10_history.csv",
            mime="text/csv"
        )

    else:

        st.info(
            "Top 10 historical records are not available."
        )

    st.divider()

    # --------------------------------------------------------
    # STOCK WISE HISTORICAL SEARCH
    # --------------------------------------------------------

    st.subheader("🔎 STOCK WISE HISTORICAL SEARCH")

    stock_list = []

    if not history.empty and "Stock" in history.columns:

        stock_list = sorted(
            history["Stock"]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        )

    if stock_list:

        selected_stock = st.selectbox(
            "Select Stock",
            stock_list,
            key="part11_stock_search"
        )

        stock_history = get_stock_history(
            selected_stock
        )

        if not stock_history.empty:

            st.dataframe(
                stock_history,
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "No historical records for this stock."
            )

    else:

        st.info(
            "Stock history is not available."
        )

    st.divider()

    # --------------------------------------------------------
    # FLUOROCHEM HISTORICAL TRACKING
    # --------------------------------------------------------

    st.subheader(
        "🥇 FLUOROCHEM HISTORICAL BENCHMARK"
    )

    fluorochem_history = get_fluorochem_history()

    if not fluorochem_history.empty:

        st.success(
            "FLUOROCHEM historical records found."
        )

        st.dataframe(
            fluorochem_history,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            label="📥 Download FLUOROCHEM History",
            data=fluorochem_history.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name="fluorochem_history.csv",
            mime="text/csv"
        )

    else:

        st.warning(
            "FLUOROCHEM historical records are not available."
        )

    st.divider()

    # --------------------------------------------------------
    # HISTORICAL SIGNAL DISTRIBUTION
    # --------------------------------------------------------

    st.subheader("📊 HISTORICAL SIGNAL DISTRIBUTION")

    if (
        not history.empty
        and "Signal" in history.columns
    ):

        signal_summary = (
            history["Signal"]
            .value_counts()
            .rename_axis("Signal")
            .reset_index(name="Count")
        )

        st.dataframe(
            signal_summary,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "Signal history is not available."
        )


# ============================================================
# PART 11 COMPLETED
# ============================================================
