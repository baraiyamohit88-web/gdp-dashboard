# ==========================================
# ANAND STOCK SCANNER PRO V9.0
# PART 1 - FOUNDATION + DATABASE
# ==========================================

import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import sqlite3
import requests
import time
import os
import json

from datetime import datetime, date, timedelta
from io import StringIO

# ==========================================
# PAGE CONFIG
# ==========================================

st.set_page_config(
    page_title="ANAND STOCK SCANNER PRO V9.0",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("📈 ANAND STOCK SCANNER PRO V9.0")

st.subheader(
    "NIFTY 500 SMART SWING SCANNER + IPO RADAR"
)

st.info(
    "SMART BUY | TOP 10 | BREAKOUT | "
    "LIQUIDITY SWEEP | IPO RADAR | "
    "AUTOMATIC TRADE TRACKING | STRATEGY PERFORMANCE"
)

# ==========================================
# DATABASE CONFIGURATION
# ==========================================

DB_FILE = "anand_scanner_v9.db"

HISTORY_FILE = "scan_history.csv"

IPO_FILE = "ipo_watchlist.csv"


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():

    conn = sqlite3.connect(
        DB_FILE,
        timeout=30,
        check_same_thread=False
    )

    conn.execute("PRAGMA journal_mode=WAL")

    conn.execute("PRAGMA foreign_keys=ON")

    return conn


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def initialize_database():

    conn = get_connection()

    cursor = conn.cursor()

    # SCAN HISTORY

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS scan_history (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            scan_id TEXT,

            scan_date TEXT,

            stock TEXT,

            price REAL,

            entry REAL,

            stop_loss REAL,

            target1 REAL,

            target2 REAL,

            rsi REAL,

            volume_ratio REAL,

            trend_score INTEGER,

            rsi_score INTEGER,

            volume_score INTEGER,

            breakout_score INTEGER,

            ema_score INTEGER,

            smart_score INTEGER,

            signal TEXT

        )
    """)

    # AUTOMATIC TRADE TRACKING

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trades (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            trade_id TEXT UNIQUE,

            scan_id TEXT,

            scan_date TEXT,

            stock TEXT,

            entry_price REAL,

            stop_loss REAL,

            target1 REAL,

            target2 REAL,

            smart_score INTEGER,

            signal TEXT,

            highest_price REAL,

            lowest_price REAL,

            trade_status TEXT DEFAULT 'ACTIVE',

            exit_price REAL,

            actual_return REAL,

            exit_date TEXT,

            outcome TEXT,

            last_checked TEXT

        )
    """)

    # TOP 10 HISTORY

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS top10_history (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            scan_id TEXT,

            scan_date TEXT,

            stock TEXT,

            rank INTEGER,

            price REAL,

            entry REAL,

            stop_loss REAL,

            target1 REAL,

            target2 REAL,

            smart_score INTEGER,

            rsi REAL,

            volume_ratio REAL,

            signal TEXT

        )
    """)

    # IPO WATCHLIST

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ipo_watchlist (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            symbol TEXT UNIQUE,

            issue_price REAL,

            listing_date TEXT

        )
    """)

    # IPO RESULTS

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ipo_results (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            scan_date TEXT,

            symbol TEXT,

            issue_price REAL,

            current_price REAL,

            vwap REAL,

            volume_ratio REAL,

            rsi REAL,

            momentum REAL,

            score INTEGER,

            signal TEXT

        )
    """)

    # STRATEGY PERFORMANCE LOG

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS performance_log (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            trade_id TEXT,

            stock TEXT,

            entry_price REAL,

            exit_price REAL,

            actual_return REAL,

            outcome TEXT,

            recorded_date TEXT

        )
    """)

    # CREATE INDEXES

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_trades_stock
        ON trades(stock)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_trades_status
        ON trades(trade_status)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_history_scan
        ON scan_history(scan_id)
    """)

    conn.commit()

    conn.close()


initialize_database()


# ==========================================
# DATABASE SAVE FUNCTIONS
# ==========================================

def save_scan_history(df, scan_id):

    if df is None or df.empty:
        return

    conn = get_connection()

    scan_date = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    history = df.copy()

    history["scan_id"] = scan_id

    history["scan_date"] = scan_date

    history = history.rename(columns={

        "Stock": "stock",

        "Price": "price",

        "Entry": "entry",

        "Stop Loss": "stop_loss",

        "Target 1": "target1",

        "Target 2": "target2",

        "RSI": "rsi",

        "Volume Ratio": "volume_ratio",

        "Trend Score": "trend_score",

        "RSI Score": "rsi_score",

        "Volume Score": "volume_score",

        "Breakout Score": "breakout_score",

        "EMA Score": "ema_score",

        "Smart Score": "smart_score",

        "Signal": "signal"

    })

    columns = [

        "scan_id",

        "scan_date",

        "stock",

        "price",

        "entry",

        "stop_loss",

        "target1",

        "target2",

        "rsi",

        "volume_ratio",

        "trend_score",

        "rsi_score",

        "volume_score",

        "breakout_score",

        "ema_score",

        "smart_score",

        "signal"

    ]

    history = history[columns]

    history.to_sql(
        "scan_history",
        conn,
        if_exists="append",
        index=False
    )

    conn.close()


# ==========================================
# LOAD SCAN HISTORY
# ==========================================

def load_scan_history(limit=1000):

    conn = get_connection()

    df = pd.read_sql_query(
        """
        SELECT *
        FROM scan_history
        ORDER BY id DESC
        LIMIT ?
        """,
        conn,
        params=(limit,)
    )

    conn.close()

    return df


# ==========================================
# RSI CALCULATION
# ORIGINAL V8.3 FORMULA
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

    rs = avg_gain / avg_loss.replace(
        0,
        np.nan
    )

    return 100 - (
        100 / (1 + rs)
    )


# ==========================================
# NIFTY 500 STOCK LIST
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
        "NIFTY 500 STOCK LIST UNAVAILABLE"
    )


# ==========================================
# YFINANCE DATA EXTRACTION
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
# ORIGINAL V8.3 BUY STRATEGY
# DO NOT CHANGE CONDITIONS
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
            column in data.columns
            for column in required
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

            if avg_volume > 0

            else 0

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

        # TREND SCORE

        trend_score = 0

        if price > d200:
            trend_score += 15

        if d50 > d200:
            trend_score += 15

        # RSI SCORE

        rsi_score = 0

        if 50 <= rsi <= 65:

            rsi_score = 20

        elif 45 <= rsi < 50 or 65 < rsi <= 70:

            rsi_score = 12

        elif 40 <= rsi < 45:

            rsi_score = 5

        # VOLUME SCORE

        volume_score = 0

        if volume_ratio >= 2:

            volume_score = 20

        elif volume_ratio >= 1.5:

            volume_score = 15

        elif volume_ratio >= 1.2:

            volume_score = 10

        elif volume_ratio >= 1:

            volume_score = 5

        # BREAKOUT

        breakout = (

            price > previous_high

            and volume_ratio >= 1.2

        )

        breakout_score = (
            20 if breakout else 0
        )

        # EMA SCORE

        ema_score = 0

        if price > e21:
            ema_score += 5

        if price > e50:
            ema_score += 5

        # SMART SCORE

        total_score = (

            trend_score

            + rsi_score

            + volume_score

            + breakout_score

            + ema_score

        )

        # EXIT ALERT

        exit_alert = price < e50

        # TREND

        trend = (

            price > d50

            and price > d200

            and d50 > d200

        )

        # ORIGINAL BUY CONDITIONS

        buy = (

            trend

            and price > e21

            and price > e50

            and 50 <= rsi <= 70

            and volume_ratio >= 1.2

        )

        # SIGNAL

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

        # ENTRY

        entry = price

        # STOP LOSS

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

        # TARGETS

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
# SESSION STATE INITIALIZATION
# ==========================================

if "scanner_data" not in st.session_state:

    st.session_state["scanner_data"] = pd.DataFrame()


if "raw_data_map" not in st.session_state:

    st.session_state["raw_data_map"] = {}


if "missing_data" not in st.session_state:

    st.session_state["missing_data"] = pd.DataFrame()


if "ipo_results" not in st.session_state:

    st.session_state["ipo_results"] = pd.DataFrame()


if "current_scan_id" not in st.session_state:

    st.session_state["current_scan_id"] = None


# ==========================================
# PART 1 COMPLETED
# ==========================================
# ==========================================
# PART 2 - AUTOMATIC SCANNER + TOP 10
# ==========================================

# ==========================================
# SCAN MARKET WITH RETRY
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

                if data is not None and not data.empty:

                    if isinstance(data.columns, pd.MultiIndex):

                        data.columns = data.columns.get_level_values(0)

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
        symbol
        for symbol in missing
        if symbol not in retry_success
    ]

    progress.empty()

    status.empty()

    result_df = pd.DataFrame(results)

    missing_df = pd.DataFrame({
        "Missing Stock": missing
    })

    return (
        result_df,
        missing_df,
        total,
        len(retry_success),
        raw_data_map
    )


# ==========================================
# SAVE TOP 10 HISTORY
# ==========================================

def save_top10_history(top10, scan_id):

    if top10 is None or top10.empty:
        return

    conn = get_connection()

    scan_date = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    history = top10.copy()

    history["scan_id"] = scan_id

    history["scan_date"] = scan_date

    history["rank"] = range(
        1,
        len(history) + 1
    )

    history = history.rename(columns={

        "Stock": "stock",

        "Price": "price",

        "Entry": "entry",

        "Stop Loss": "stop_loss",

        "Target 1": "target1",

        "Target 2": "target2",

        "Smart Score": "smart_score",

        "RSI": "rsi",

        "Volume Ratio": "volume_ratio",

        "Signal": "signal"

    })

    columns = [

        "scan_id",

        "scan_date",

        "stock",

        "rank",

        "price",

        "entry",

        "stop_loss",

        "target1",

        "target2",

        "smart_score",

        "rsi",

        "volume_ratio",

        "signal"

    ]

    history[columns].to_sql(
        "top10_history",
        conn,
        if_exists="append",
        index=False
    )

    conn.close()


# ==========================================
# AUTOMATIC BUY TRADE REGISTRATION
# ==========================================

def register_buy_trades(df, scan_id):

    if df is None or df.empty:
        return

    buy_df = df[
        df["Signal"].isin([
            "BUY",
            "BUY + BREAKOUT"
        ])
    ].copy()

    if buy_df.empty:
        return

    conn = get_connection()

    cursor = conn.cursor()

    scan_date = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    for _, row in buy_df.iterrows():

        trade_id = (
            f"{scan_id}_{row['Stock']}"
        )

        cursor.execute(
            """
            INSERT OR IGNORE INTO trades (

                trade_id,
                scan_id,
                scan_date,
                stock,
                entry_price,
                stop_loss,
                target1,
                target2,
                smart_score,
                signal,
                highest_price,
                lowest_price,
                trade_status

            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (

                trade_id,

                scan_id,

                scan_date,

                row["Stock"],

                float(row["Entry"]),

                float(row["Stop Loss"]),

                float(row["Target 1"]),

                float(row["Target 2"]),

                int(row["Smart Score"]),

                row["Signal"],

                float(row["Entry"]),

                float(row["Entry"]),

                "ACTIVE"

            )
        )

    conn.commit()

    conn.close()


# ==========================================
# LOAD TOP 10 HISTORY
# ==========================================

def load_top10_history(limit=1000):

    conn = get_connection()

    df = pd.read_sql_query(
        """
        SELECT *
        FROM top10_history
        ORDER BY id DESC
        LIMIT ?
        """,
        conn,
        params=(limit,)
    )

    conn.close()

    return df


# ==========================================
# ORIGINAL SCANNER TAB
# ==========================================

tab_original, tab_sweep, tab_ipo, tab_performance, tab_tracking, tab_history = st.tabs([

    "📊 Market Summary",

    "🪤 Liquidity Sweep",

    "🚀 IPO Radar",

    "📈 Strategy Performance",

    "📋 Trade Tracking",

    "📅 Scan History"

])


with tab_original:

    st.subheader(
        "📊 NIFTY 500 SMART STOCK SCANNER"
    )

    if st.button(
        "🚀 SCAN FULL NIFTY 500",
        type="primary",
        use_container_width=True,
        key="scan_full_nifty500"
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

            scan_id = datetime.now().strftime(
                "%Y%m%d_%H%M%S_%f"
            )

            st.session_state["scanner_data"] = df

            st.session_state["missing_data"] = missing

            st.session_state["universe_total"] = total

            st.session_state["retry_count"] = retry_count

            st.session_state["raw_data_map"] = raw_data_map

            st.session_state["current_scan_id"] = scan_id

            if not df.empty:

                save_scan_history(
                    df,
                    scan_id
                )

                register_buy_trades(
                    df,
                    scan_id
                )

                top10 = (

                    df.sort_values(
                        [
                            "Smart Score",
                            "Volume Ratio"
                        ],
                        ascending=[
                            False,
                            False
                        ]
                    )

                    .head(10)

                    .reset_index(drop=True)

                )

                save_top10_history(
                    top10,
                    scan_id
                )

            st.success(
                "NIFTY 500 Scan Completed!"
            )

        except Exception as e:

            st.error(
                f"SCAN ERROR: {e}"
            )

    # ======================================
    # DISPLAY RESULTS
    # ======================================

    if not st.session_state["scanner_data"].empty:

        df = st.session_state["scanner_data"]

        missing = st.session_state["missing_data"]

        total = st.session_state.get(
            "universe_total",
            0
        )

        retry_count = st.session_state.get(
            "retry_count",
            0
        )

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
                [
                    "Smart Score",
                    "Volume Ratio"
                ],
                ascending=[
                    False,
                    False
                ]
            )

            .head(10)

            .reset_index(drop=True)

        )

        # MARKET SUMMARY

        st.subheader(
            "📊 MARKET SUMMARY"
        )

        a, b, c, d, e = st.columns(5)

        a.metric(
            "TOTAL STOCKS",
            total
        )

        b.metric(
            "ANALYSED",
            len(df)
        )

        c.metric(
            "BUY STOCKS",
            len(buy)
        )

        d.metric(
            "BREAKOUT",
            len(breakout)
        )

        e.metric(
            "EXIT ALERT",
            len(exits)
        )

        x, y, z = st.columns(3)

        x.metric(
            "WATCH",
            len(watch)
        )

        y.metric(
            "MISSING",
            len(missing)
        )

        z.metric(
            "RETRY SUCCESS",
            retry_count
        )

        # SMART BUY

        st.divider()

        st.subheader(
            "🟢 SMART BUY STOCKS"
        )

        if not buy.empty:

            st.dataframe(
                buy.sort_values(
                    "Smart Score",
                    ascending=False
                ),
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "હાલમાં કોઈ BUY Stock મળ્યો નથી."
            )

        # TOP 10

        st.divider()

        st.subheader(
            "🏆 TOP 10 SMART RANKING"
        )

        st.dataframe(
            top10,
            use_container_width=True,
            hide_index=True
        )

        # BREAKOUT

        st.divider()

        st.subheader(
            "🔵 BREAKOUT STOCKS"
        )

        st.dataframe(
            breakout,
            use_container_width=True,
            hide_index=True
        )

        # EXIT

        st.divider()

        st.subheader(
            "🔴 EXIT ALERT"
        )

        st.dataframe(
            exits,
            use_container_width=True,
            hide_index=True
        )

        # WATCH

        st.divider()

        st.subheader(
            "🟡 WATCH STOCKS"
        )

        st.dataframe(
            watch,
            use_container_width=True,
            hide_index=True
        )

        # AVOID

        st.divider()

        st.subheader(
            "⚪ AVOID STOCKS"
        )

        st.dataframe(
            avoid,
            use_container_width=True,
            hide_index=True
        )

        # MISSING

        st.divider()

        st.subheader(
            "⚠️ MISSING STOCKS"
        )

        st.dataframe(
            missing,
            use_container_width=True,
            hide_index=True
        )

        # DOWNLOAD FULL REPORT

        st.download_button(
            "📥 DOWNLOAD FULL REPORT",
            df.to_csv(
                index=False
            ).encode("utf-8-sig"),
            "ANAND_V9_FULL_REPORT.csv",
            "text/csv"
        )

        # DOWNLOAD TOP 10

        st.download_button(
            "📥 DOWNLOAD TOP 10",
            top10.to_csv(
                index=False
            ).encode("utf-8-sig"),
            "ANAND_V9_TOP10.csv",
            "text/csv"
        )

        # DOWNLOAD MISSING

        st.download_button(
            "📥 DOWNLOAD MISSING STOCKS",
            missing.to_csv(
                index=False
            ).encode("utf-8-sig"),
            "ANAND_V9_MISSING.csv",
            "text/csv"
        )
        # ==========================================
# PART 3 - AUTOMATIC TRADE TRACKING
# + TARGET / STOP LOSS MONITORING
# ==========================================

# ==========================================
# UPDATE TRADE PERFORMANCE
# ==========================================

def update_trade_performance():

    conn = get_connection()

    trades = pd.read_sql_query(
        """
        SELECT *
        FROM trades
        WHERE trade_status IN ('ACTIVE', 'TARGET 1 HIT')
        """,
        conn
    )

    if trades.empty:

        conn.close()

        return

    progress = st.progress(0)

    status = st.empty()

    total = len(trades)

    for index, trade in trades.iterrows():

        symbol = str(trade["stock"])

        ticker = symbol

        if not ticker.endswith(".NS"):

            ticker += ".NS"

        try:

            data = yf.download(
                ticker,
                period="2y",
                interval="1d",
                auto_adjust=True,
                progress=False,
                threads=False,
                timeout=25
            )

            if data is None or data.empty:

                continue

            if isinstance(data.columns, pd.MultiIndex):

                data.columns = (
                    data.columns.get_level_values(0)
                )

            required = [
                "High",
                "Low",
                "Close"
            ]

            if not all(
                col in data.columns
                for col in required
            ):

                continue

            data = data.dropna(
                subset=required
            )

            entry_date = pd.to_datetime(
                trade["scan_date"]
            ).date()

            # Ignore entry-day candles.
            # Entry is assumed at the scan closing price.

            data = data[
                pd.to_datetime(data.index).date
                > entry_date
            ]

            if data.empty:

                continue

            entry = float(
                trade["entry_price"]
            )

            stop = float(
                trade["stop_loss"]
            )

            target1 = float(
                trade["target1"]
            )

            target2 = float(
                trade["target2"]
            )

            highest = float(
                trade["highest_price"]
            )

            lowest = float(
                trade["lowest_price"]
            )

            current_status = str(
                trade["trade_status"]
            )

            exit_price = trade["exit_price"]

            actual_return = trade["actual_return"]

            outcome = trade["outcome"]

            exit_date = trade["exit_date"]

            for candle_date, candle in data.iterrows():

                candle_high = float(
                    candle["High"]
                )

                candle_low = float(
                    candle["Low"]
                )

                candle_close = float(
                    candle["Close"]
                )

                highest = max(
                    highest,
                    candle_high
                )

                lowest = min(
                    lowest,
                    candle_low
                )

                stop_hit = (
                    candle_low <= stop
                )

                target1_hit = (
                    candle_high >= target1
                )

                target2_hit = (
                    candle_high >= target2
                )

                # BOTH TARGET AND STOP IN SAME CANDLE

                if stop_hit and (
                    target1_hit or target2_hit
                ):

                    current_status = "AMBIGUOUS"

                    outcome = "AMBIGUOUS"

                    exit_price = None

                    actual_return = None

                    exit_date = str(
                        candle_date.date()
                    )

                    break

                # STOP LOSS

                if stop_hit:

                    current_status = "STOP LOSS HIT"

                    outcome = "LOSS"

                    exit_price = stop

                    actual_return = (
                        (stop - entry) / entry
                    ) * 100

                    exit_date = str(
                        candle_date.date()
                    )

                    break

                # TARGET 2

                if target2_hit:

                    current_status = "TARGET 2 HIT"

                    outcome = "WIN"

                    exit_price = target2

                    actual_return = (
                        (target2 - entry) / entry
                    ) * 100

                    exit_date = str(
                        candle_date.date()
                    )

                    break

                # TARGET 1

                if target1_hit:

                    current_status = "TARGET 1 HIT"

                    outcome = "PARTIAL WIN"

            # UPDATE DATABASE

            last_checked = datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            conn.execute(
                """
                UPDATE trades

                SET

                    highest_price = ?,

                    lowest_price = ?,

                    trade_status = ?,

                    exit_price = ?,

                    actual_return = ?,

                    outcome = ?,

                    exit_date = ?,

                    last_checked = ?

                WHERE trade_id = ?
                """,
                (

                    highest,

                    lowest,

                    current_status,

                    exit_price,

                    actual_return,

                    outcome,

                    exit_date,

                    last_checked,

                    trade["trade_id"]

                )
            )

            # SAVE FINAL PERFORMANCE

            if current_status in [
                "TARGET 2 HIT",
                "STOP LOSS HIT"
            ]:

                conn.execute(
                    """
                    INSERT INTO performance_log (

                        trade_id,

                        stock,

                        entry_price,

                        exit_price,

                        actual_return,

                        outcome,

                        recorded_date

                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT DO NOTHING
                    """,
                    (

                        trade["trade_id"],

                        symbol,

                        entry,

                        exit_price,

                        actual_return,

                        outcome,

                        last_checked

                    )
                )

            elif current_status == "AMBIGUOUS":

                conn.execute(
                    """
                    INSERT INTO performance_log (

                        trade_id,

                        stock,

                        entry_price,

                        exit_price,

                        actual_return,

                        outcome,

                        recorded_date

                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT DO NOTHING
                    """,
                    (

                        trade["trade_id"],

                        symbol,

                        entry,

                        None,

                        None,

                        "AMBIGUOUS",

                        last_checked

                    )
                )

            conn.commit()

        except Exception:

            continue

        progress.progress(
            (index + 1) / total
        )

        status.write(
            f"Updating {index + 1}/{total}: {symbol}"
        )

        time.sleep(0.3)

    progress.empty()

    status.empty()

    conn.close()


# ==========================================
# LOAD TRADE RECORDS
# ==========================================

def load_all_trades():

    conn = get_connection()

    df = pd.read_sql_query(
        """
        SELECT *
        FROM trades
        ORDER BY id DESC
        """,
        conn
    )

    conn.close()

    return df


# ==========================================
# LOAD ACTIVE TRADES
# ==========================================

def load_active_trades():

    conn = get_connection()

    df = pd.read_sql_query(
        """
        SELECT *
        FROM trades

        WHERE trade_status IN (
            'ACTIVE',
            'TARGET 1 HIT'
        )

        ORDER BY scan_date DESC
        """,
        conn
    )

    conn.close()

    return df


# ==========================================
# LOAD COMPLETED TRADES
# ==========================================

def load_completed_trades():

    conn = get_connection()

    df = pd.read_sql_query(
        """
        SELECT *
        FROM trades

        WHERE trade_status IN (
            'TARGET 2 HIT',
            'STOP LOSS HIT',
            'AMBIGUOUS'
        )

        ORDER BY scan_date DESC
        """,
        conn
    )

    conn.close()

    return df


# ==========================================
# LIQUIDITY SWEEP ANALYSIS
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

        if not all(
            col in data.columns
            for col in required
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

        prev_close = float(
            close.iloc[-2]
        )

        high_recent = float(
            high.tail(lookback_high).max()
        )

        high52 = float(
            high.tail(252).max()
        )

        avg_volume = (
            volume.rolling(20).mean().iloc[-1]
        )

        volume_ratio = (

            float(
                volume.iloc[-1] / avg_volume
            )

            if avg_volume > 0

            else 0.0

        )

        failed_breakout = (

            high_recent >= high52 * (
                1 - near_52w_pct
            )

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
            float(
                high.iloc[-1] - low.iloc[-1]
            ),
            1e-9
        )

        lower_wick = max(
            0.0,
            min(
                price,
                prev_close
            ) - float(low.iloc[-1])
        )

        wick_ratio = (
            lower_wick / candle_range
        )

        dist_52w_pct = (

            (
                (high52 - price) / high52
            ) * 100

            if high52 > 0

            else 999.0

        )

        near_52w = (
            dist_52w_pct <= (
                near_52w_pct * 100
            )
        )

        support_1 = round(
            float(
                low.tail(10).min()
            ),
            2
        )

        support_2 = round(
            float(
                low.tail(30).min()
            ),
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

            "Stock": symbol.replace(
                ".NS",
                ""
            ),

            "Setup": setup_status,

            "Price": round(price, 2),

            "Support 1": support_1,

            "Support 2": support_2,

            "Reclaim Level": reclaim_level,

            "Target (~7.5%)": projected_target,

            "52W High": round(high52, 2),

            "Dist 52W %": round(
                dist_52w_pct,
                2
            ),

            "Volume Ratio": round(
                volume_ratio,
                2
            ),

            "Sweep Score": score

        }

    except Exception:

        return None


# ==========================================
# LIQUIDITY SWEEP TAB
# ==========================================

with tab_sweep:

    st.subheader(
        "🪤 LIQUIDITY SWEEP / BEAR TRAP"
    )

    st.caption(
        "52W High Failed Breakout / Pullback Analysis"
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
            "પહેલા Market Summary માં Scan ચલાવો."
        )

    else:

        sweep_rows = []

        for sym, sym_df in raw_map.items():

            row = analyse_liquidity_sweep(
                sym,
                sym_df,
                lookback_high,
                near_52w_pct
            )

            if row:

                sweep_rows.append(row)

        if sweep_rows:

            sweep_df = pd.DataFrame(
                sweep_rows
            )

            sweep_df = (
                sweep_df.sort_values(
                    [
                        "Sweep Score",
                        "Volume Ratio"
                    ],
                    ascending=[
                        False,
                        False
                    ]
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
                "DOWNLOAD LIQUIDITY SWEEP TOP 10",
                sweep_df.to_csv(
                    index=False
                ).encode("utf-8-sig"),
                "ANAND_V9_LIQUIDITY_SWEEP.csv",
                "text/csv"
            )

        else:

            st.warning(
                "હાલના Filters મુજબ કોઈ Candidate મળ્યો નથી."
            )


# ==========================================
# PART 3 COMPLETED
# ==========================================
# ==========================================
# ANAND STOCK SCANNER PRO V9.0
# PART 4 - STRATEGY PERFORMANCE DASHBOARD
# ==========================================


# ==========================================
# LOAD ALL PERFORMANCE DATA
# ==========================================

def get_strategy_performance():

    conn = get_connection()

    trades = pd.read_sql_query(
        """
        SELECT *
        FROM trades
        ORDER BY id DESC
        """,
        conn
    )

    conn.close()

    if trades.empty:
        return trades

    return trades


# ==========================================
# CALCULATE PERFORMANCE METRICS
# ==========================================

def calculate_performance_metrics(df):

    if df is None or df.empty:

        return {
            "total": 0,
            "target1": 0,
            "target2": 0,
            "stoploss": 0,
            "active": 0,
            "ambiguous": 0,
            "win_rate": 0,
            "average_return": 0,
            "total_return": 0
        }

    total = len(df)

    target1 = len(
        df[
            df["trade_status"].isin([
                "TARGET 1 HIT",
                "TARGET 2 HIT"
            ])
        ]
    )

    target2 = len(
        df[
            df["trade_status"] == "TARGET 2 HIT"
        ]
    )

    stoploss = len(
        df[
            df["trade_status"] == "STOP LOSS HIT"
        ]
    )

    active = len(
        df[
            df["trade_status"].isin([
                "ACTIVE",
                "TARGET 1 HIT"
            ])
        ]
    )

    ambiguous = len(
        df[
            df["trade_status"] == "AMBIGUOUS"
        ]
    )

    completed = df[
        df["trade_status"].isin([
            "TARGET 2 HIT",
            "STOP LOSS HIT"
        ])
    ].copy()

    completed["actual_return"] = pd.to_numeric(
        completed["actual_return"],
        errors="coerce"
    )

    completed = completed.dropna(
        subset=["actual_return"]
    )

    wins = len(
        completed[
            completed["trade_status"] == "TARGET 2 HIT"
        ]
    )

    losses = len(
        completed[
            completed["trade_status"] == "STOP LOSS HIT"
        ]
    )

    decided = wins + losses

    win_rate = (
        (wins / decided) * 100
        if decided > 0
        else 0
    )

    average_return = (
        completed["actual_return"].mean()
        if not completed.empty
        else 0
    )

    total_return = (
        completed["actual_return"].sum()
        if not completed.empty
        else 0
    )

    return {

        "total": total,

        "target1": target1,

        "target2": target2,

        "stoploss": stoploss,

        "active": active,

        "ambiguous": ambiguous,

        "win_rate": win_rate,

        "average_return": average_return,

        "total_return": total_return

    }


# ==========================================
# TOP 10 PERFORMANCE
# ==========================================

def get_top10_performance():

    conn = get_connection()

    query = """
        SELECT

            h.stock,

            h.scan_id,

            h.scan_date,

            h.rank,

            h.smart_score,

            h.price,

            h.rsi,

            h.volume_ratio,

            t.trade_status,

            t.actual_return,

            t.exit_price

        FROM top10_history h

        LEFT JOIN trades t

        ON h.scan_id = t.scan_id

        AND h.stock = t.stock

        ORDER BY h.id DESC
    """

    df = pd.read_sql_query(
        query,
        conn
    )

    conn.close()

    return df


# ==========================================
# FLUOROCHEM COMPARISON
# ==========================================

def get_fluorochem_comparison():

    conn = get_connection()

    query = """
        SELECT

            h.stock,

            h.scan_date,

            h.price,

            h.rsi,

            h.volume_ratio,

            h.trend_score,

            h.breakout_score,

            h.ema_score,

            h.smart_score,

            h.signal,

            t.trade_status,

            t.entry_price,

            t.exit_price,

            t.actual_return

        FROM scan_history h

        LEFT JOIN trades t

        ON h.scan_id = t.scan_id

        AND h.stock = t.stock

        WHERE h.stock = 'FLUOROCHEM'

        ORDER BY h.id DESC
    """

    df = pd.read_sql_query(
        query,
        conn
    )

    conn.close()

    return df


# ==========================================
# TOP 10 PERFORMANCE SUMMARY
# ==========================================

def calculate_top10_metrics(df):

    if df is None or df.empty:

        return {
            "total": 0,
            "target1": 0,
            "target2": 0,
            "stoploss": 0,
            "active": 0,
            "ambiguous": 0
        }

    total = len(df)

    target1 = len(
        df[
            df["trade_status"].isin([
                "TARGET 1 HIT",
                "TARGET 2 HIT"
            ])
        ]
    )

    target2 = len(
        df[
            df["trade_status"] == "TARGET 2 HIT"
        ]
    )

    stoploss = len(
        df[
            df["trade_status"] == "STOP LOSS HIT"
        ]
    )

    active = len(
        df[
            df["trade_status"].isin([
                "ACTIVE",
                "TARGET 1 HIT"
            ])
        ]
    )

    ambiguous = len(
        df[
            df["trade_status"] == "AMBIGUOUS"
        ]
    )

    return {

        "total": total,

        "target1": target1,

        "target2": target2,

        "stoploss": stoploss,

        "active": active,

        "ambiguous": ambiguous

    }


# ==========================================
# STRATEGY PERFORMANCE TAB
# ==========================================

with tab_performance:

    st.subheader(
        "📈 STRATEGY PERFORMANCE DASHBOARD"
    )

    st.caption(
        "Automatic BUY Strategy Performance Analysis"
    )

    st.divider()

    # ======================================
    # UPDATE PERFORMANCE BUTTON
    # ======================================

    if st.button(
        "🔄 UPDATE ALL TRADE PERFORMANCE",
        type="primary",
        use_container_width=True,
        key="update_strategy_performance"
    ):

        try:

            with st.spinner(
                "Updating historical stock prices..."
            ):

                update_trade_performance()

            st.success(
                "Trade Performance Updated Successfully!"
            )

        except Exception as e:

            st.error(
                f"Performance Update Error: {e}"
            )

    st.divider()

    # ======================================
    # ALL BUY PERFORMANCE
    # ======================================

    st.subheader(
        "A. ALL BUY PERFORMANCE"
    )

    performance_df = get_strategy_performance()

    metrics = calculate_performance_metrics(
        performance_df
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "TOTAL BUY STOCKS",
        metrics["total"]
    )

    c2.metric(
        "TARGET 1 HIT",
        metrics["target1"]
    )

    c3.metric(
        "TARGET 2 HIT",
        metrics["target2"]
    )

    c4.metric(
        "STOP LOSS HIT",
        metrics["stoploss"]
    )

    c5, c6, c7, c8 = st.columns(4)

    c5.metric(
        "ACTIVE TRADES",
        metrics["active"]
    )

    c6.metric(
        "AMBIGUOUS",
        metrics["ambiguous"]
    )

    c7.metric(
        "WIN RATE",
        f"{metrics['win_rate']:.2f}%"
    )

    c8.metric(
        "AVERAGE RETURN",
        f"{metrics['average_return']:.2f}%"
    )

    st.metric(
        "TOTAL PROFIT / LOSS (SUM OF TRADE RETURNS)",
        f"{metrics['total_return']:.2f}%"
    )

    st.caption(
        "Win Rate = Target 2 Hits / "
        "(Target 2 Hits + Stop Loss Hits). "
        "Ambiguous અને Active Trades ગણતરીમાં સામેલ નથી."
    )

    st.divider()

    # ======================================
    # TOP 10 PERFORMANCE
    # ======================================

    st.subheader(
        "B. TOP 10 PERFORMANCE"
    )

    top10_df = get_top10_performance()

    top_metrics = calculate_top10_metrics(
        top10_df
    )

    t1, t2, t3, t4, t5, t6 = st.columns(6)

    t1.metric(
        "TOTAL",
        top_metrics["total"]
    )

    t2.metric(
        "TARGET 1",
        top_metrics["target1"]
    )

    t3.metric(
        "TARGET 2",
        top_metrics["target2"]
    )

    t4.metric(
        "STOP LOSS",
        top_metrics["stoploss"]
    )

    t5.metric(
        "ACTIVE",
        top_metrics["active"]
    )

    t6.metric(
        "AMBIGUOUS",
        top_metrics["ambiguous"]
    )

    if not top10_df.empty:

        display_top10 = top10_df.copy()

        display_top10["trade_status"] = (
            display_top10["trade_status"]
            .fillna("NOT REGISTERED")
        )

        st.dataframe(
            display_top10,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "📥 DOWNLOAD TOP 10 PERFORMANCE",
            display_top10.to_csv(
                index=False
            ).encode("utf-8-sig"),
            "ANAND_V9_TOP10_PERFORMANCE.csv",
            "text/csv"
        )

    else:

        st.info(
            "Top 10 History ઉપલબ્ધ નથી."
        )

    st.divider()

    # ======================================
    # FLUOROCHEM BENCHMARK
    # ======================================

    st.subheader(
        "C. FLUOROCHEM BENCHMARK COMPARISON"
    )

    st.caption(
        "FLUOROCHEM અને અન્ય BUY Stocks ની "
        "સમાન Strategy દ્વારા સરખામણી."
    )

    fluoro_df = get_fluorochem_comparison()

    if not fluoro_df.empty:

        st.success(
            "FLUOROCHEM Historical Records Found"
        )

        latest_fluoro = fluoro_df.iloc[0]

        f1, f2, f3, f4 = st.columns(4)

        f1.metric(
            "SMART SCORE",
            int(latest_fluoro["smart_score"])
        )

        f2.metric(
            "RSI",
            round(float(latest_fluoro["rsi"]), 2)
        )

        f3.metric(
            "VOLUME RATIO",
            round(
                float(latest_fluoro["volume_ratio"]),
                2
            )
        )

        f4.metric(
            "SIGNAL",
            str(latest_fluoro["signal"])
        )

        st.dataframe(
            fluoro_df,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "FLUOROCHEM નો BUY અથવા Scan History "
            "હાલમાં ઉપલબ્ધ નથી. આગામી Scan પછી "
            "આ વિભાગમાં રેકોર્ડ દેખાશે."
        )

    st.divider()

    # ======================================
    # BUY STOCK ACTUAL PERFORMANCE
    # ======================================

    st.subheader(
        "D. ALL BUY STOCK ACTUAL PERFORMANCE"
    )

    if not performance_df.empty:

        actual_df = performance_df.copy()

        actual_df = actual_df[
            actual_df["trade_status"].isin([
                "TARGET 2 HIT",
                "STOP LOSS HIT",
                "TARGET 1 HIT",
                "AMBIGUOUS",
                "ACTIVE"
            ])
        ]

        columns_to_show = [

            "scan_date",

            "stock",

            "entry_price",

            "stop_loss",

            "target1",

            "target2",

            "smart_score",

            "trade_status",

            "highest_price",

            "lowest_price",

            "exit_price",

            "actual_return",

            "outcome"

        ]

        actual_df = actual_df[
            columns_to_show
        ]

        st.dataframe(
            actual_df,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "📥 DOWNLOAD ALL BUY PERFORMANCE",
            actual_df.to_csv(
                index=False
            ).encode("utf-8-sig"),
            "ANAND_V9_ALL_BUY_PERFORMANCE.csv",
            "text/csv"
        )

    else:

        st.info(
            "હજુ કોઈ BUY Trade Record ઉપલબ્ધ નથી."
        )


# ==========================================
# PART 4 COMPLETED
# ==========================================
# =====================================================
# ANAND STOCK SCANNER PRO V9.0
# PART 5 - COMPLETE IPO RADAR SYSTEM
# =====================================================


# =====================================================
# IPO DATABASE FUNCTIONS
# =====================================================

def load_ipo_watchlist():

    conn = get_connection()

    df = pd.read_sql_query(
        """
        SELECT *
        FROM ipo_watchlist
        ORDER BY id DESC
        """,
        conn
    )

    conn.close()

    return df


# =====================================================
# ADD NEW IPO
# =====================================================

def add_new_ipo(symbol, issue_price, listing_date):

    symbol = str(symbol).strip().upper()

    if not symbol:
        return False, "IPO Symbol જરૂરી છે."

    if symbol.endswith(".NS"):
        symbol = symbol[:-3]

    try:

        issue_price = float(issue_price)

        if issue_price <= 0:
            return False, "Issue Price યોગ્ય નથી."

    except Exception:

        return False, "Issue Price યોગ્ય નથી."

    conn = get_connection()

    try:

        conn.execute(
            """
            INSERT INTO ipo_watchlist (
                symbol,
                issue_price,
                listing_date
            )
            VALUES (?, ?, ?)
            """,
            (
                symbol,
                issue_price,
                str(listing_date)
            )
        )

        conn.commit()

        return True, "IPO Successfully Added!"

    except sqlite3.IntegrityError:

        return False, "આ IPO પહેલેથી Watchlist માં છે."

    except Exception as e:

        return False, str(e)

    finally:

        conn.close()


# =====================================================
# DELETE INDIVIDUAL IPO
# =====================================================

def delete_ipo(symbol):

    conn = get_connection()

    conn.execute(
        """
        DELETE FROM ipo_watchlist
        WHERE symbol = ?
        """,
        (symbol,)
    )

    conn.commit()

    conn.close()


# =====================================================
# DELETE ALL IPO
# =====================================================

def delete_all_ipo():

    conn = get_connection()

    conn.execute(
        "DELETE FROM ipo_watchlist"
    )

    conn.commit()

    conn.close()


# =====================================================
# SAVE IPO SCAN RESULTS
# =====================================================

def save_ipo_results(df):

    if df is None or df.empty:
        return

    conn = get_connection()

    scan_date = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    records = df.copy()

    records["scan_date"] = scan_date

    records = records.rename(
        columns={

            "Symbol": "symbol",

            "Issue Price": "issue_price",

            "Current Price": "current_price",

            "VWAP": "vwap",

            "Volume Ratio": "volume_ratio",

            "RSI": "rsi",

            "Momentum": "momentum",

            "Score": "score",

            "Signal": "signal"

        }
    )

    columns = [

        "scan_date",

        "symbol",

        "issue_price",

        "current_price",

        "vwap",

        "volume_ratio",

        "rsi",

        "momentum",

        "score",

        "signal"

    ]

    records[columns].to_sql(
        "ipo_results",
        conn,
        if_exists="append",
        index=False
    )

    conn.close()


# =====================================================
# LOAD IPO HISTORY
# =====================================================

def load_ipo_history(limit=1000):

    conn = get_connection()

    df = pd.read_sql_query(
        """
        SELECT *
        FROM ipo_results
        ORDER BY id DESC
        LIMIT ?
        """,
        conn,
        params=(limit,)
    )

    conn.close()

    return df


# =====================================================
# IPO TECHNICAL ANALYSIS
# =====================================================

def analyse_ipo(symbol, issue_price, data):

    try:

        if data is None or data.empty:
            return None

        required = [

            "Open",

            "High",

            "Low",

            "Close",

            "Volume"

        ]

        if not all(
            col in data.columns
            for col in required
        ):
            return None

        data = data.dropna(
            subset=[
                "High",
                "Low",
                "Close"
            ]
        )

        if len(data) < 5:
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

        # =====================================
        # RSI
        # =====================================

        rsi_series = calculate_rsi(close)

        rsi = float(rsi_series.iloc[-1])

        if not np.isfinite(rsi):

            rsi = 50.0

        # =====================================
        # VWAP
        # =====================================

        typical_price = (

            data["High"].astype(float)

            + data["Low"].astype(float)

            + close

        ) / 3

        total_volume = volume.sum()

        if total_volume > 0:

            vwap = float(
                (
                    typical_price * volume
                ).sum() / total_volume
            )

        else:

            vwap = price

        # =====================================
        # VOLUME ANALYSIS
        # =====================================

        avg_volume = float(
            volume.tail(20).mean()
        )

        current_volume = float(
            volume.iloc[-1]
        )

        volume_ratio = (

            current_volume / avg_volume

            if avg_volume > 0

            else 0

        )

        # =====================================
        # MOMENTUM
        # =====================================

        previous_price = float(
            close.iloc[-5]
        )

        momentum = (

            (
                (price - previous_price)
                / previous_price
            ) * 100

            if previous_price > 0

            else 0

        )

        # =====================================
        # ISSUE PRICE PERFORMANCE
        # =====================================

        issue_gain = (

            (
                (price - issue_price)
                / issue_price
            ) * 100

            if issue_price > 0

            else 0

        )

        # =====================================
        # IPO SCORE
        # =====================================

        score = 0

        if price > vwap:

            score += 25

        if volume_ratio >= 2:

            score += 20

        elif volume_ratio >= 1.5:

            score += 15

        elif volume_ratio >= 1:

            score += 10

        if 50 <= rsi <= 70:

            score += 20

        elif 45 <= rsi < 50:

            score += 10

        if momentum >= 5:

            score += 20

        elif momentum >= 2:

            score += 15

        elif momentum > 0:

            score += 10

        if price > float(
            close.ewm(
                span=21,
                adjust=False
            ).mean().iloc[-1]
        ):

            score += 15

        # =====================================
        # SIGNAL
        # =====================================

        if (
            score >= 75
            and price > vwap
            and momentum > 0
        ):

            signal = "STRONG"

        elif (
            score >= 55
            and price > vwap
        ):

            signal = "POSITIVE"

        elif score >= 35:

            signal = "WATCH"

        else:

            signal = "WEAK"

        # =====================================
        # ENTRY / STOP LOSS / TARGETS
        # =====================================

        entry = price

        recent_low = float(
            low.tail(10).min()
        )

        stop_loss = max(
            recent_low,
            entry * 0.95
        )

        risk = entry - stop_loss

        if risk <= 0:

            stop_loss = entry * 0.95

            risk = entry - stop_loss

        target1 = entry + risk * 2

        target2 = entry + risk * 3

        return {

            "Symbol": symbol,

            "Issue Price": round(
                issue_price,
                2
            ),

            "Current Price": round(
                price,
                2
            ),

            "Issue Gain %": round(
                issue_gain,
                2
            ),

            "VWAP": round(
                vwap,
                2
            ),

            "Volume Ratio": round(
                volume_ratio,
                2
            ),

            "RSI": round(
                rsi,
                2
            ),

            "Momentum": round(
                momentum,
                2
            ),

            "Entry": round(
                entry,
                2
            ),

            "Stop Loss": round(
                stop_loss,
                2
            ),

            "Target 1": round(
                target1,
                2
            ),

            "Target 2": round(
                target2,
                2
            ),

            "Score": score,

            "Signal": signal

        }

    except Exception:

        return None


# =====================================================
# SCAN ALL IPO
# =====================================================

def scan_all_ipos():

    watchlist = load_ipo_watchlist()

    if watchlist.empty:

        return pd.DataFrame()

    results = []

    progress = st.progress(0)

    status = st.empty()

    total = len(watchlist)

    for index, row in watchlist.iterrows():

        symbol = str(
            row["symbol"]
        )

        ticker = symbol

        if not ticker.endswith(".NS"):

            ticker += ".NS"

        issue_price = float(
            row["issue_price"]
        )

        try:

            data = yf.download(
                ticker,
                period="1y",
                interval="1d",
                auto_adjust=True,
                progress=False,
                threads=False,
                timeout=25
            )

            if data is not None and not data.empty:

                if isinstance(
                    data.columns,
                    pd.MultiIndex
                ):

                    data.columns = (
                        data.columns.get_level_values(0)
                    )

                result = analyse_ipo(
                    symbol,
                    issue_price,
                    data
                )

                if result:

                    results.append(result)

        except Exception:
            pass

        progress.progress(
            (index + 1) / total
        )

        status.write(
            f"Scanning IPO {index + 1}/{total}: {symbol}"
        )

        time.sleep(0.3)

    progress.empty()

    status.empty()

    result_df = pd.DataFrame(results)

    if not result_df.empty:

        result_df = result_df.sort_values(
            [
                "Score",
                "Momentum"
            ],
            ascending=[
                False,
                False
            ]
        ).reset_index(drop=True)

        save_ipo_results(
            result_df
        )

    return result_df


# =====================================================
# IPO RADAR TAB
# =====================================================

with tab_ipo:

    st.subheader(
        "🚀 IPO RADAR - COMPLETE ANALYSIS"
    )

    st.caption(
        "IPO Watchlist | Momentum | VWAP | "
        "Volume | RSI | Entry | Targets"
    )

    st.divider()

    # =====================================
    # ADD NEW IPO
    # =====================================

    st.subheader(
        "➕ ADD NEW IPO"
    )

    with st.form(
        "add_ipo_form",
        clear_on_submit=True
    ):

        c1, c2, c3 = st.columns(3)

        ipo_symbol = c1.text_input(
            "IPO NSE Symbol",
            placeholder="Example: NSE_SYMBOL"
        )

        ipo_issue_price = c2.number_input(
            "Issue Price",
            min_value=0.0,
            value=0.0,
            step=1.0
        )

        ipo_listing_date = c3.date_input(
            "Listing Date",
            value=date.today()
        )

        add_button = st.form_submit_button(
            "➕ ADD IPO",
            use_container_width=True
        )

        if add_button:

            success, message = add_new_ipo(
                ipo_symbol,
                ipo_issue_price,
                ipo_listing_date
            )

            if success:

                st.success(message)

            else:

                st.error(message)

    st.divider()

    # =====================================
    # IPO WATCHLIST
    # =====================================

    st.subheader(
        "📋 IPO WATCHLIST"
    )

    watchlist_df = load_ipo_watchlist()

    if not watchlist_df.empty:

        st.dataframe(
            watchlist_df,
            use_container_width=True,
            hide_index=True
        )

        # INDIVIDUAL DELETE

        st.markdown(
            "### 🗑️ DELETE INDIVIDUAL IPO"
        )

        selected_ipo = st.selectbox(
            "Select IPO to Delete",
            watchlist_df["symbol"].tolist(),
            key="delete_ipo_select"
        )

        if st.button(
            "🗑️ DELETE SELECTED IPO",
            key="delete_single_ipo"
        ):

            delete_ipo(
                selected_ipo
            )

            st.success(
                f"{selected_ipo} Deleted Successfully!"
            )

            st.rerun()

        # DELETE ALL

        st.markdown(
            "### ⚠️ DELETE ALL IPO"
        )

        confirm_delete = st.checkbox(
            "I confirm that I want to delete the entire IPO Watchlist",
            key="confirm_delete_all_ipo"
        )

        if st.button(
            "DELETE ALL IPO",
            key="delete_all_ipo_button",
            disabled=not confirm_delete
        ):

            delete_all_ipo()

            st.success(
                "All IPOs Deleted Successfully!"
            )

            st.rerun()

    else:

        st.info(
            "IPO Watchlist ખાલી છે. "
            "સૌપ્રથમ Add New IPO કરો."
        )

    st.divider()

    # =====================================
    # SCAN ALL IPO
    # =====================================

    st.subheader(
        "🔍 IPO MOMENTUM ANALYSIS"
    )

    if st.button(
        "🚀 SCAN ALL IPOs",
        type="primary",
        use_container_width=True,
        key="scan_all_ipo"
    ):

        if watchlist_df.empty:

            st.warning(
                "પહેલા IPO Watchlist માં IPO ઉમેરો."
            )

        else:

            with st.spinner(
                "Analysing All IPOs..."
            ):

                ipo_df = scan_all_ipos()

            st.session_state["ipo_results"] = ipo_df

            if not ipo_df.empty:

                st.success(
                    f"{len(ipo_df)} IPO Analysis Completed!"
                )

            else:

                st.warning(
                    "કોઈ IPO Data ઉપલબ્ધ નથી."
                )

    st.divider()

    # =====================================
    # IPO ANALYSIS RESULTS
    # =====================================

    st.subheader(
        "📊 IPO RADAR RESULTS"
    )

    ipo_results_df = st.session_state.get(
        "ipo_results",
        pd.DataFrame()
    )

    if not ipo_results_df.empty:

        strong = len(
            ipo_results_df[
                ipo_results_df["Signal"] == "STRONG"
            ]
        )

        positive = len(
            ipo_results_df[
                ipo_results_df["Signal"] == "POSITIVE"
            ]
        )

        watch = len(
            ipo_results_df[
                ipo_results_df["Signal"] == "WATCH"
            ]
        )

        weak = len(
            ipo_results_df[
                ipo_results_df["Signal"] == "WEAK"
            ]
        )

        a, b, c, d = st.columns(4)

        a.metric(
            "STRONG",
            strong
        )

        b.metric(
            "POSITIVE",
            positive
        )

        c.metric(
            "WATCH",
            watch
        )

        d.metric(
            "WEAK",
            weak
        )

        st.divider()

        st.dataframe(
            ipo_results_df,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "📥 DOWNLOAD IPO RADAR REPORT",
            ipo_results_df.to_csv(
                index=False
            ).encode("utf-8-sig"),
            "ANAND_V9_IPO_RADAR.csv",
            "text/csv"
        )

    else:

        st.info(
            "IPO Results જોવા માટે Scan All IPOs ચલાવો."
        )

    st.divider()

    # =====================================
    # IPO HISTORY
    # =====================================

    st.subheader(
        "📅 IPO SCAN HISTORY"
    )

    ipo_history_df = load_ipo_history()

    if not ipo_history_df.empty:

        st.dataframe(
            ipo_history_df,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "📥 DOWNLOAD IPO HISTORY",
            ipo_history_df.to_csv(
                index=False
            ).encode("utf-8-sig"),
            "ANAND_V9_IPO_HISTORY.csv",
            "text/csv"
        )

    else:

        st.info(
            "હજુ IPO Scan History ઉપલબ્ધ નથી."
        )


# =====================================================
# PART 5 COMPLETED
# =====================================================
# ==========================================
# PART 6 - DAILY SCAN HISTORY
# + TOP 10 HISTORY
# + CSV DOWNLOAD
# ==========================================


# ==========================================
# LOAD COMPLETE SCAN HISTORY
# ==========================================

def load_complete_scan_history():

    conn = get_connection()

    df = pd.read_sql_query(
        """
        SELECT *
        FROM scan_history
        ORDER BY id DESC
        """,
        conn
    )

    conn.close()

    return df


# ==========================================
# LOAD COMPLETE TOP 10 HISTORY
# ==========================================

def load_complete_top10_history():

    conn = get_connection()

    df = pd.read_sql_query(
        """
        SELECT *
        FROM top10_history
        ORDER BY id DESC
        """,
        conn
    )

    conn.close()

    return df


# ==========================================
# GET UNIQUE SCAN DATES
# ==========================================

def get_scan_dates():

    conn = get_connection()

    df = pd.read_sql_query(
        """
        SELECT DISTINCT scan_date
        FROM scan_history
        ORDER BY scan_date DESC
        """,
        conn
    )

    conn.close()

    if df.empty:
        return []

    return df["scan_date"].tolist()


# ==========================================
# GET INDIVIDUAL SCAN DETAILS
# ==========================================

def get_scan_details(scan_id):

    conn = get_connection()

    df = pd.read_sql_query(
        """
        SELECT *
        FROM scan_history
        WHERE scan_id = ?
        ORDER BY smart_score DESC
        """,
        conn,
        params=(scan_id,)
    )

    conn.close()

    return df


# ==========================================
# GET TOP 10 DETAILS
# ==========================================

def get_top10_details(scan_id):

    conn = get_connection()

    df = pd.read_sql_query(
        """
        SELECT *
        FROM top10_history
        WHERE scan_id = ?
        ORDER BY rank ASC
        """,
        conn,
        params=(scan_id,)
    )

    conn.close()

    return df


# ==========================================
# DAILY SCAN HISTORY TAB
# ==========================================

with tab_history:

    st.subheader(
        "📅 DAILY SCAN HISTORY"
    )

    st.caption(
        "Permanent historical records of every market scan."
    )

    history_df = load_complete_scan_history()

    top10_history_df = load_complete_top10_history()

    # ======================================
    # HISTORY SUMMARY
    # ======================================

    total_scans = (
        history_df["scan_id"].nunique()
        if not history_df.empty
        else 0
    )

    total_records = len(history_df)

    total_top10 = len(top10_history_df)

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "TOTAL SCANS",
        total_scans
    )

    c2.metric(
        "TOTAL STOCK RECORDS",
        total_records
    )

    c3.metric(
        "TOP 10 RECORDS",
        total_top10
    )

    st.divider()

    # ======================================
    # SELECT SCAN
    # ======================================

    if history_df.empty:

        st.info(
            "હજુ કોઈ Scan History ઉપલબ્ધ નથી. "
            "પહેલા NIFTY 500 Scan ચલાવો."
        )

    else:

        scan_options = (
            history_df[
                ["scan_id", "scan_date"]
            ]
            .drop_duplicates(
                subset=["scan_id"]
            )
            .reset_index(drop=True)
        )

        scan_options["display"] = (
            scan_options["scan_date"]
            + " | "
            + scan_options["scan_id"]
        )

        selected_scan = st.selectbox(
            "SELECT HISTORICAL SCAN",
            scan_options["display"].tolist(),
            key="history_scan_selector"
        )

        selected_scan_id = scan_options.loc[
            scan_options["display"] == selected_scan,
            "scan_id"
        ].iloc[0]

        # ==================================
        # SELECTED SCAN DATA
        # ==================================

        selected_df = get_scan_details(
            selected_scan_id
        )

        selected_top10 = get_top10_details(
            selected_scan_id
        )

        st.subheader(
            "📊 SELECTED SCAN SUMMARY"
        )

        total_stocks = len(selected_df)

        buy_count = len(
            selected_df[
                selected_df["signal"].isin([
                    "BUY",
                    "BUY + BREAKOUT"
                ])
            ]
        )

        breakout_count = len(
            selected_df[
                selected_df["signal"].isin([
                    "BREAKOUT",
                    "BUY + BREAKOUT"
                ])
            ]
        )

        a, b, c = st.columns(3)

        a.metric(
            "ANALYSED STOCKS",
            total_stocks
        )

        b.metric(
            "BUY SIGNALS",
            buy_count
        )

        c.metric(
            "BREAKOUT SIGNALS",
            breakout_count
        )

        # ==================================
        # HISTORICAL BUY STOCKS
        # ==================================

        st.divider()

        st.subheader(
            "🟢 HISTORICAL BUY STOCKS"
        )

        historical_buy = selected_df[
            selected_df["signal"].isin([
                "BUY",
                "BUY + BREAKOUT"
            ])
        ]

        if not historical_buy.empty:

            st.dataframe(
                historical_buy,
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "આ Scan માં BUY Stocks મળ્યા નહોતા."
            )

        # ==================================
        # HISTORICAL TOP 10
        # ==================================

        st.divider()

        st.subheader(
            "🏆 HISTORICAL TOP 10 RANKING"
        )

        if not selected_top10.empty:

            st.dataframe(
                selected_top10,
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "આ Scan માટે Top 10 History ઉપલબ્ધ નથી."
            )

        # ==================================
        # COMPLETE SCAN DATA
        # ==================================

        st.divider()

        st.subheader(
            "📋 COMPLETE HISTORICAL SCAN"
        )

        st.dataframe(
            selected_df,
            use_container_width=True,
            hide_index=True
        )

        # ==================================
        # DOWNLOAD SELECTED SCAN
        # ==================================

        st.download_button(
            "📥 DOWNLOAD SELECTED SCAN CSV",

            selected_df.to_csv(
                index=False
            ).encode("utf-8-sig"),

            f"SCAN_{selected_scan_id}.csv",

            "text/csv",

            key="download_selected_scan"
        )

        # ==================================
        # DOWNLOAD SELECTED TOP 10
        # ==================================

        st.download_button(
            "📥 DOWNLOAD SELECTED TOP 10 CSV",

            selected_top10.to_csv(
                index=False
            ).encode("utf-8-sig"),

            f"TOP10_{selected_scan_id}.csv",

            "text/csv",

            key="download_selected_top10"
        )

    # ======================================
    # COMPLETE HISTORY DOWNLOAD
    # ======================================

    st.divider()

    st.subheader(
        "📥 COMPLETE HISTORY BACKUP"
    )

    if not history_df.empty:

        st.download_button(
            "DOWNLOAD ALL SCAN HISTORY",

            history_df.to_csv(
                index=False
            ).encode("utf-8-sig"),

            "ANAND_V9_COMPLETE_SCAN_HISTORY.csv",

            "text/csv",

            key="download_all_scan_history"
        )

    if not top10_history_df.empty:

        st.download_button(
            "DOWNLOAD ALL TOP 10 HISTORY",

            top10_history_df.to_csv(
                index=False
            ).encode("utf-8-sig"),

            "ANAND_V9_COMPLETE_TOP10_HISTORY.csv",

            "text/csv",

            key="download_all_top10_history"
        )


# ==========================================
# PART 6 COMPLETED
# ==========================================
# ==========================================
# PART 7 - FLUOROCHEM BENCHMARK
# + BUY STOCK COMPARISON
# + ACTUAL PERFORMANCE
# ==========================================


# ==========================================
# LOAD FLUOROCHEM COMPARISON DATA
# ==========================================

def load_fluorochem_comparison():

    conn = get_connection()

    query = """
        SELECT
            stock,
            scan_date,
            smart_score,
            rsi,
            volume_ratio,
            trend_score,
            breakout_score,
            ema_score,
            signal

        FROM scan_history

        WHERE UPPER(stock) = 'FLUOROCHEM'

        ORDER BY id DESC
    """

    df = pd.read_sql_query(
        query,
        conn
    )

    conn.close()

    return df


# ==========================================
# LOAD ALL BUY STOCK COMPARISON
# ==========================================

def load_buy_comparison():

    conn = get_connection()

    query = """
        SELECT

            h.stock,
            h.scan_id,
            h.scan_date,
            h.price,
            h.smart_score,
            h.rsi,
            h.volume_ratio,
            h.trend_score,
            h.breakout_score,
            h.ema_score,
            h.signal,

            t.entry_price,
            t.stop_loss,
            t.target1,
            t.target2,
            t.trade_status,
            t.exit_price,
            t.actual_return,
            t.outcome

        FROM scan_history h

        LEFT JOIN trades t

        ON h.scan_id = t.scan_id

        AND h.stock = t.stock

        WHERE h.signal IN (
            'BUY',
            'BUY + BREAKOUT'
        )

        ORDER BY h.id DESC
    """

    df = pd.read_sql_query(
        query,
        conn
    )

    conn.close()

    return df


# ==========================================
# FLUOROCHEM ACTUAL PERFORMANCE
# ==========================================

def load_fluorochem_performance():

    conn = get_connection()

    query = """
        SELECT

            stock,
            scan_date,
            entry_price,
            stop_loss,
            target1,
            target2,
            smart_score,
            trade_status,
            exit_price,
            actual_return,
            outcome

        FROM trades

        WHERE UPPER(stock) = 'FLUOROCHEM'

        ORDER BY id DESC
    """

    df = pd.read_sql_query(
        query,
        conn
    )

    conn.close()

    return df


# ==========================================
# BENCHMARK COMPARISON TAB
# ==========================================

tab_benchmark = st.tabs([
    "🏆 FLUOROCHEM BENCHMARK"
])[0]


with tab_benchmark:

    st.subheader(
        "🏆 FLUOROCHEM VS OTHER BUY STOCKS"
    )

    st.caption(
        "Data-based comparison. No artificial score adjustment."
    )

    fluor_df = load_fluorochem_comparison()

    buy_df = load_buy_comparison()

    fluor_perf = load_fluorochem_performance()

    # ======================================
    # FLUOROCHEM LATEST RECORD
    # ======================================

    st.divider()

    st.subheader(
        "FLUOROCHEM LATEST SCAN"
    )

    if fluor_df.empty:

        st.warning(
            "FLUOROCHEM નો Scan History માં રેકોર્ડ મળ્યો નથી."
        )

    else:

        fluor_latest = fluor_df.iloc[0]

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "SMART SCORE",
            int(fluor_latest["smart_score"])
        )

        c2.metric(
            "RSI",
            round(float(fluor_latest["rsi"]), 2)
        )

        c3.metric(
            "VOLUME RATIO",
            round(float(fluor_latest["volume_ratio"]), 2)
        )

        c4, c5, c6 = st.columns(3)

        c4.metric(
            "TREND SCORE",
            int(fluor_latest["trend_score"])
        )

        c5.metric(
            "BREAKOUT SCORE",
            int(fluor_latest["breakout_score"])
        )

        c6.metric(
            "EMA SCORE",
            int(fluor_latest["ema_score"])
        )

        st.write(
            "Latest Signal:",
            fluor_latest["signal"]
        )

        st.write(
            "Scan Date:",
            fluor_latest["scan_date"]
        )

    # ======================================
    # BUY STOCK COMPARISON
    # ======================================

    st.divider()

    st.subheader(
        "📊 ALL BUY STOCKS COMPARISON"
    )

    if buy_df.empty:

        st.info(
            "હાલમાં Historical BUY Records ઉપલબ્ધ નથી."
        )

    else:

        comparison = buy_df.copy()

        comparison["Benchmark"] = np.where(
            comparison["stock"].str.upper()
            == "FLUOROCHEM",
            "FLUOROCHEM",
            "OTHER BUY STOCK"
        )

        comparison = comparison.rename(
            columns={

                "stock": "Stock",

                "scan_date": "Scan Date",

                "smart_score": "Smart Score",

                "rsi": "RSI",

                "volume_ratio": "Volume Ratio",

                "trend_score": "Trend Score",

                "breakout_score": "Breakout Score",

                "ema_score": "EMA Score",

                "trade_status": "Trade Status",

                "actual_return": "Actual Return %"

            }
        )

        display_columns = [

            "Stock",

            "Benchmark",

            "Scan Date",

            "Smart Score",

            "RSI",

            "Volume Ratio",

            "Trend Score",

            "Breakout Score",

            "EMA Score",

            "Trade Status",

            "Actual Return %"

        ]

        available_columns = [

            col for col in display_columns

            if col in comparison.columns

        ]

        st.dataframe(
            comparison[available_columns],
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "📥 DOWNLOAD BENCHMARK COMPARISON",

            comparison.to_csv(
                index=False
            ).encode("utf-8-sig"),

            "ANAND_V9_BENCHMARK_COMPARISON.csv",

            "text/csv",

            key="download_benchmark_comparison"
        )

    # ======================================
    # FLUOROCHEM PERFORMANCE HISTORY
    # ======================================

    st.divider()

    st.subheader(
        "📈 FLUOROCHEM ACTUAL TRADE PERFORMANCE"
    )

    if fluor_perf.empty:

        st.info(
            "FLUOROCHEM માટે Automatic Trade Record ઉપલબ્ધ નથી."
        )

    else:

        st.dataframe(
            fluor_perf,
            use_container_width=True,
            hide_index=True
        )

        completed = fluor_perf[
            fluor_perf["actual_return"].notna()
        ]

        if not completed.empty:

            avg_return = completed[
                "actual_return"
            ].mean()

            wins = len(
                completed[
                    completed["actual_return"] > 0
                ]
            )

            losses = len(
                completed[
                    completed["actual_return"] <= 0
                ]
            )

            a, b, c = st.columns(3)

            a.metric(
                "AVERAGE RETURN",
                f"{avg_return:.2f}%"
            )

            b.metric(
                "PROFITABLE TRADES",
                wins
            )

            c.metric(
                "LOSS TRADES",
                losses
            )

        st.download_button(
            "📥 DOWNLOAD FLUOROCHEM HISTORY",

            fluor_perf.to_csv(
                index=False
            ).encode("utf-8-sig"),

            "FLUOROCHEM_PERFORMANCE.csv",

            "text/csv",

            key="download_fluorochem_history"
        )


# ==========================================
# PART 7 COMPLETED
# ==========================================
