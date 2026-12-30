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
# PAGE CONFIG & FILE PATHS
# ==========================================
st.set_page_config(
    page_title="ANAND STOCK SCANNER V8.3",
    page_icon="📈",
    layout="wide"
)

st.title("ANAND STOCK SCANNER PRO V8.3")
st.subheader("NIFTY 500 SMART SWING SCANNER + IPO RADAR + STRATEGY PERFORMANCE")
st.info(
    "SMART RANKING | TOP 10 | BREAKOUT | EXIT ALERT | "
    "LIQUIDITY SWEEP | IPO RADAR | AUTO TRADE TRACKER"
)

HISTORY_FILE = "scan_history.csv"
TOP10_HISTORY_FILE = "top10_history.csv"
TRADES_FILE = "trade_tracker.csv"
IPO_FILE = "ipo_watchlist.csv"

TRADE_COLUMNS = [
    "Trade ID",
    "Scan ID",
    "Scan Date",
    "Stock",
    "Is Top 10",
    "Entry Price",
    "Stop Loss",
    "Target 1",
    "Target 2",
    "Smart Score",
    "Signal",
    "Highest Price After Entry",
    "Lowest Price After Entry",
    "Trade Status",
    "Exit Price",
    "Actual Return %",
    "Last Checked"
]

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
                StringIO(response.content.decode("utf-8-sig", errors="replace")),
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
                return [s + ".NS" for s in symbols]
        except Exception:
            continue
    raise ValueError("NIFTY 500 list unavailable")

# ==========================================
# RSI & DATA EXTRACTION
# ==========================================
def calculate_rsi(close):
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))

def extract_data(downloaded, symbol):
    if downloaded is None or downloaded.empty:
        return None
    if not isinstance(downloaded.columns, pd.MultiIndex):
        return downloaded.copy()

    for level in range(downloaded.columns.nlevels):
        if symbol in downloaded.columns.get_level_values(level):
            try:
                result = downloaded.xs(symbol, axis=1, level=level)
                if isinstance(result.columns, pd.MultiIndex):
                    result.columns = result.columns.get_level_values(-1)
                return result
            except Exception:
                pass
    return None

# ==========================================
# ORIGINAL BUY STRATEGY (UNCHANGED)
# ==========================================
def analyse(symbol, data):
    try:
        if data is None or data.empty:
            return None

        required = ["Close", "High", "Low", "Volume"]
        if not all(c in data.columns for c in required):
            return None

        data = data.dropna(subset=["Close", "High", "Low"])
        if len(data) < 252:
            return None

        close = data["Close"].astype(float)
        high = data["High"].astype(float)
        low = data["Low"].astype(float)
        volume = data["Volume"].fillna(0).astype(float)

        price = float(close.iloc[-1])
        ema21 = close.ewm(span=21, adjust=False).mean()
        ema50 = close.ewm(span=50, adjust=False).mean()
        dma50 = close.rolling(50).mean()
        dma200 = close.rolling(200).mean()

        rsi = float(calculate_rsi(close).iloc[-1])
        avg_volume = volume.rolling(20).mean().iloc[-1]
        volume_ratio = float(volume.iloc[-1] / avg_volume) if avg_volume > 0 else 0

        previous_high = float(high.iloc[-253:-1].max())
        high52 = float(high.tail(252).max())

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

        breakout = price > previous_high and volume_ratio >= 1.2
        breakout_score = 20 if breakout else 0

        ema_score = 0
        if price > e21:
            ema_score += 5
        if price > e50:
            ema_score += 5

        total_score = trend_score + rsi_score + volume_score + breakout_score + ema_score

        exit_alert = price < e50
        trend = price > d50 and price > d200 and d50 > d200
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
        recent_low = float(low.tail(20).min())
        stop = min(e50, entry * 0.95)
        stop = max(stop, recent_low)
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
def analyse_liquidity_sweep(symbol, data, lookback_high=20, near_52w_pct=0.05):
    try:
        if data is None or data.empty:
            return None
        required = ["Close", "High", "Low", "Volume"]
        if not all(c in data.columns for c in required):
            return None

        data = data.dropna(subset=["Close", "High", "Low"])
        if len(data) < 252:
            return None

        close = data["Close"].astype(float)
        high = data["High"].astype(float)
        low = data["Low"].astype(float)
        volume = data["Volume"].fillna(0).astype(float)

        price = float(close.iloc[-1])
        prev_close = float(close.iloc[-2])
        high_recent = float(high.tail(lookback_high).max())
        high52 = float(high.tail(252).max())
        avg_volume = volume.rolling(20).mean().iloc[-1]
        volume_ratio = float(volume.iloc[-1] / avg_volume) if avg_volume > 0 else 0.0

        failed_breakout = high_recent >= high52 * (1 - near_52w_pct) and price < high_recent
        ema20 = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
        shakeout_dip = (price < prev_close) or (price < ema20)

        candle_range = max(float(high.iloc[-1] - low.iloc[-1]), 1e-9)
        lower_wick = max(0.0, min(price, prev_close) - float(low.iloc[-1]))
        wick_ratio = lower_wick / candle_range

        dist_52w_pct = ((high52 - price) / high52) * 100 if high52 > 0 else 999.0
        near_52w = dist_52w_pct <= (near_52w_pct * 100)

        support_1 = round(float(low.tail(10).min()), 2)
        support_2 = round(float(low.tail(30).min()), 2)
        reclaim_level = round(high_recent, 2)
        projected_target = round(reclaim_level * 1.075, 2)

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
            stock_data = extract_data(downloaded, symbol)
            result = analyse(symbol, stock_data) if stock_data is not None else None
            if result:
                results.append(result)
                raw_data_map[symbol] = stock_data
            else:
                missing.append(symbol)

        completed = min(start + batch_size, total)
        progress.progress(completed / total)
        status.write(f"Scanning {completed}/{total} | Analysed {len(results)}")
        time.sleep(0.3)

    retry_success = []
    if missing:
        status.write(f"Retrying {len(missing)} missing stocks...")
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
                if data is not None and not data.empty:
                    result = analyse(symbol, data)
                    if result:
                        results.append(result)
                        raw_data_map[symbol] = data
                        retry_success.append(symbol)
            except Exception:
                pass
            time.sleep(0.5)

    missing = [s for s in missing if s not in retry_success]
    progress.empty()
    status.empty()

    return (
        pd.DataFrame(results),
        pd.DataFrame({"Missing Stock": missing}),
        total,
        len(retry_success),
        raw_data_map
    )

# ==========================================
# IPO & MARKET HELPERS
# ==========================================
def load_ipo_watchlist():
    columns = ["Symbol", "Issue Price", "Listing Date"]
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
    df[["Symbol", "Issue Price", "Listing Date"]].to_csv(IPO_FILE, index=False)

def calculate_vwap(data):
    if data is None or data.empty or "Volume" not in data.columns:
        return None
    try:
        typical_price = (data["High"] + data["Low"] + data["Close"]) / 3
        volume = data["Volume"].fillna(0)
        total_volume = volume.sum()
        if total_volume <= 0:
            return None
        return float((typical_price * volume).sum() / total_volume)
    except Exception:
        return None

@st.cache_data(ttl=60)
def get_market_trend():
    try:
        data = yf.download("^NSEI", period="5d", interval="5m", progress=False, threads=False)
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

def analyse_ipo(symbol, issue_price, listing_date):
    try:
        ticker = symbol.strip().upper()
        if not ticker.endswith(".NS"):
            ticker += ".NS"

        daily = yf.download(ticker, period="3mo", interval="1d", auto_adjust=False, progress=False, threads=False)
        if daily is None or daily.empty:
            return {"IPO": symbol, "Signal": "DATA UNAVAILABLE"}
        if isinstance(daily.columns, pd.MultiIndex):
            daily.columns = daily.columns.get_level_values(0)
        daily = daily.dropna(subset=["Close", "High", "Low"])
        if daily.empty:
            return None

        listing_day = pd.to_datetime(listing_date).date()
        available_dates = pd.to_datetime(daily.index).date
        listing_rows = daily[np.array(available_dates) >= listing_day]
        if listing_rows.empty:
            return {"IPO": symbol, "Signal": "LISTING DATA WAIT"}

        day1_close = float(listing_rows["Close"].iloc[0])
        day2_close = float(listing_rows["Close"].iloc[1]) if len(listing_rows) >= 2 else None
        day1_change = (day1_close - issue_price) / issue_price * 100
        day2_change = ((day2_close - day1_close) / day1_close * 100) if day2_close is not None else None

        intraday = yf.download(ticker, period="5d", interval="5m", auto_adjust=False, progress=False, threads=False)
        if intraday is None or intraday.empty:
            return {"IPO": symbol, "Signal": "INTRADAY DATA UNAVAILABLE"}
        if isinstance(intraday.columns, pd.MultiIndex):
            intraday.columns = intraday.columns.get_level_values(0)
        intraday = intraday.dropna(subset=["Close", "High", "Low"])
        if intraday.empty:
            return None

        latest_time = pd.Timestamp(intraday.index[-1])
        now = pd.Timestamp.now(tz=latest_time.tz) if latest_time.tz is not None else pd.Timestamp.now()
        age_minutes = (now - latest_time).total_seconds() / 60
        data_status = "DELAYED DATA" if age_minutes > 90 else "INTRADAY DATA"

        latest_session_date = latest_time.date()
        session_data = intraday.loc[pd.to_datetime(intraday.index).date == latest_session_date].copy()
        if session_data.empty:
            return None

        intraday_close = intraday["Close"].astype(float)
        session_close = session_data["Close"].astype(float)
        session_volume = session_data["Volume"].fillna(0).astype(float)
        current_price = float(session_close.iloc[-1])

        vwap = calculate_vwap(session_data)
        avg_volume = float(session_volume.mean())
        recent_volume = float(session_volume.tail(5).mean())
        volume_ratio = recent_volume / avg_volume if avg_volume > 0 else 0

        rsi_series = calculate_rsi(intraday_close)
        rsi = float(rsi_series.iloc[-1]) if not pd.isna(rsi_series.iloc[-1]) else 50

        ema9 = float(intraday_close.ewm(span=9, adjust=False).mean().iloc[-1])
        ema21 = float(intraday_close.ewm(span=21, adjust=False).mean().iloc[-1])

        momentum = (
            (intraday_close.iloc[-1] - intraday_close.iloc[-6]) / intraday_close.iloc[-6] * 100
            if len(intraday_close) >= 6 else 0
        )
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
        recent_low = float(session_data["Low"].tail(12).min())
        stop = min(recent_low, current_price * 0.97)
        risk = current_price - stop
        target1 = current_price + risk * 2 if risk > 0 else np.nan
        target2 = current_price + risk * 3 if risk > 0 else np.nan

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

        if score >= 80 and day2_change is not None and day2_change > 0:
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
            "Day 2 Change %": round(day2_change, 2) if day2_change is not None else None,
            "VWAP": round(vwap, 2) if vwap is not None else None,
            "Volume Ratio": round(volume_ratio, 2),
            "RSI": round(rsi, 2),
            "Momentum %": round(momentum, 2),
            "Market": market_trend,
            "Entry": round(entry, 2),
            "Stop Loss": round(stop, 2),
            "Target 1": round(target1, 2) if pd.notna(target1) else None,
            "Target 2": round(target2, 2) if pd.notna(target2) else None,
            "Score": score,
            "Short Term": short_term,
            "Swing": swing,
            "Signal": signal,
            "Data Status": data_status
        }
    except Exception as e:
        return {"IPO": symbol, "Signal": "ANALYSIS ERROR", "Error": str(e)}
# ==========================================
# PERMANENT HISTORY & TRADE TRACKER
# ==========================================
def save_history_with_meta(df, top10_df):
    if df is None or df.empty:
        return None

    scan_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    scan_date = datetime.now().strftime("%Y-%m-%d %H:%M")

    history = df.copy()
    history["Scan ID"] = scan_id
    history["Scan Date"] = scan_date

    top10_stocks = (
        set(top10_df["Stock"].astype(str).tolist())
        if (top10_df is not None and not top10_df.empty)
        else set()
    )
    history["Is Top 10"] = history["Stock"].astype(str).isin(top10_stocks)

    if os.path.exists(HISTORY_FILE):
        try:
            old = pd.read_csv(HISTORY_FILE)
            history = pd.concat([old, history], ignore_index=True)
        except Exception:
            pass
    history.to_csv(HISTORY_FILE, index=False)

    if top10_df is not None and not top10_df.empty:
        t10 = top10_df.copy()
        t10["Scan ID"] = scan_id
        t10["Scan Date"] = scan_date
        if os.path.exists(TOP10_HISTORY_FILE):
            try:
                old_t10 = pd.read_csv(TOP10_HISTORY_FILE)
                t10 = pd.concat([old_t10, t10], ignore_index=True)
            except Exception:
                pass
        t10.to_csv(TOP10_HISTORY_FILE, index=False)

    return scan_id

def load_trades():
    if os.path.exists(TRADES_FILE):
        try:
            df = pd.read_csv(TRADES_FILE)
            for col in TRADE_COLUMNS:
                if col not in df.columns:
                    df[col] = None
            return df[TRADE_COLUMNS]
        except Exception:
            pass
    return pd.DataFrame(columns=TRADE_COLUMNS)

def save_trades(df):
    df[TRADE_COLUMNS].to_csv(TRADES_FILE, index=False)

def record_buy_signals(df, top10_df, scan_id):
    if df is None or df.empty or not scan_id:
        return

    buy_df = df[df["Signal"].isin(["BUY", "BUY + BREAKOUT"])].copy()
    if buy_df.empty:
        return

    trades = load_trades()
    scan_date = datetime.now().strftime("%Y-%m-%d %H:%M")
    top10_set = (
        set(top10_df["Stock"].astype(str).tolist())
        if (top10_df is not None and not top10_df.empty)
        else set()
    )
    existing_active = (
        set(trades[trades["Trade Status"] == "ACTIVE"]["Stock"].astype(str))
        if not trades.empty
        else set()
    )

    new_rows = []
    for _, row in buy_df.iterrows():
        stock = str(row["Stock"])
        if stock in existing_active:
            continue
        entry = float(row["Entry"])
        new_rows.append({
            "Trade ID": f"{scan_id}_{stock}",
            "Scan ID": scan_id,
            "Scan Date": scan_date,
            "Stock": stock,
            "Is Top 10": stock in top10_set,
            "Entry Price": entry,
            "Stop Loss": float(row["Stop Loss"]),
            "Target 1": float(row["Target 1"]),
            "Target 2": float(row["Target 2"]),
            "Smart Score": row["Smart Score"],
            "Signal": row["Signal"],
            "Highest Price After Entry": entry,
            "Lowest Price After Entry": entry,
            "Trade Status": "ACTIVE",
            "Exit Price": np.nan,
            "Actual Return %": 0.0,
            "Last Checked": scan_date
        })

    if new_rows:
        trades = pd.concat([trades, pd.DataFrame(new_rows)], ignore_index=True)
        save_trades(trades)

def update_trade_tracker(raw_data_map=None):
    trades = load_trades()
    if trades.empty:
        return trades

    raw_data_map = raw_data_map or {}
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    active_indices = trades.index[trades["Trade Status"] == "ACTIVE"].tolist()
    if not active_indices:
        return trades

    missing_symbols = []
    for idx in active_indices:
        stock = str(trades.loc[idx, "Stock"])
        sym = f"{stock}.NS"
        if sym not in raw_data_map and stock not in raw_data_map:
            missing_symbols.append(sym)

    missing_symbols = sorted(set(missing_symbols))
    fetched_map = {}
    if missing_symbols:
        try:
            dl = yf.download(
                missing_symbols,
                period="3mo",
                interval="1d",
                group_by="ticker",
                auto_adjust=True,
                threads=False,
                progress=False,
                timeout=25
            )
            for sym in missing_symbols:
                extracted = extract_data(dl, sym)
                if extracted is not None and not extracted.empty:
                    fetched_map[sym] = extracted
        except Exception:
            pass

    for idx in active_indices:
        stock = str(trades.loc[idx, "Stock"])
        sym_ns = f"{stock}.NS"
        data = raw_data_map.get(sym_ns)
        if data is None:
            data = raw_data_map.get(stock)
        if data is None:
            data = fetched_map.get(sym_ns)

        if data is None or data.empty or not {"High", "Low", "Close"}.issubset(data.columns):
            continue

        scan_dt = pd.to_datetime(trades.loc[idx, "Scan Date"], errors="coerce")
        df_sub = data.copy()
        if pd.notna(scan_dt):
            idx_dt = pd.to_datetime(df_sub.index)
            if getattr(idx_dt, "tz", None) is not None:
                idx_dt = idx_dt.tz_localize(None)
            df_sub = df_sub[idx_dt >= scan_dt.normalize()]

        if df_sub.empty:
            continue

        entry = float(trades.loc[idx, "Entry Price"])
        sl = float(trades.loc[idx, "Stop Loss"])
        t1 = float(trades.loc[idx, "Target 1"])
        t2 = float(trades.loc[idx, "Target 2"])

        prev_high = trades.loc[idx, "Highest Price After Entry"]
        prev_low = trades.loc[idx, "Lowest Price After Entry"]
        highest = max(float(prev_high) if pd.notna(prev_high) else entry, float(df_sub["High"].max()))
        lowest = min(float(prev_low) if pd.notna(prev_low) else entry, float(df_sub["Low"].min()))

        trades.loc[idx, "Highest Price After Entry"] = round(highest, 2)
        trades.loc[idx, "Lowest Price After Entry"] = round(lowest, 2)
        trades.loc[idx, "Last Checked"] = now_str

        status = "ACTIVE"
        exit_price = np.nan

        for _, candle in df_sub.iterrows():
            c_high = float(candle["High"])
            c_low = float(candle["Low"])
            c_close = float(candle["Close"])

            hit_sl = c_low <= sl
            hit_t2 = c_high >= t2
            hit_t1 = c_high >= t1

            if hit_sl and (hit_t1 or hit_t2):
                status = "AMBIGUOUS"
                exit_price = c_close
                break
            elif hit_t2:
                status = "TARGET 2 HIT"
                exit_price = t2
                break
            elif hit_t1:
                status = "TARGET 1 HIT"
                exit_price = t1
                break
            elif hit_sl:
                status = "STOP LOSS HIT"
                exit_price = sl
                break

        if status == "ACTIVE":
            last_close = float(df_sub["Close"].iloc[-1])
            ret_pct = ((last_close - entry) / entry) * 100 if entry > 0 else 0.0
            trades.loc[idx, "Actual Return %"] = round(ret_pct, 2)
        else:
            trades.loc[idx, "Trade Status"] = status
            trades.loc[idx, "Exit Price"] = round(float(exit_price), 2)
            ret_pct = ((float(exit_price) - entry) / entry) * 100 if entry > 0 else 0.0
            trades.loc[idx, "Actual Return %"] = round(ret_pct, 2)

    save_trades(trades)
    return trades

def compute_performance_summary(trades_df):
    if trades_df is None or trades_df.empty:
        return {
            "total": 0, "t1": 0, "t2": 0, "sl": 0,
            "ambiguous": 0, "active": 0,
            "win_rate": 0.0, "avg_return": 0.0, "total_return": 0.0
        }

    total = len(trades_df)
    status = trades_df["Trade Status"].astype(str)
    t1 = int((status == "TARGET 1 HIT").sum())
    t2 = int((status == "TARGET 2 HIT").sum())
    sl = int((status == "STOP LOSS HIT").sum())
    ambiguous = int((status == "AMBIGUOUS").sum())
    active = int((status == "ACTIVE").sum())

    wins = t1 + t2
    decisive = wins + sl
    win_rate = (wins / decisive * 100) if decisive > 0 else 0.0

    returns = pd.to_numeric(trades_df["Actual Return %"], errors="coerce").dropna()
    avg_return = float(returns.mean()) if not returns.empty else 0.0
    total_return = float(returns.sum()) if not returns.empty else 0.0

    return {
        "total": total, "t1": t1, "t2": t2, "sl": sl,
        "ambiguous": ambiguous, "active": active,
        "win_rate": round(win_rate, 2),
        "avg_return": round(avg_return, 2),
        "total_return": round(total_return, 2)
    }

def build_fluorochem_comparison(df, trades_df):
    if df is None or df.empty:
        return pd.DataFrame(), None

    buy_df = df[df["Signal"].isin(["BUY", "BUY + BREAKOUT"])].copy()
    if buy_df.empty:
        buy_df = df.copy()

    perf_map = {}
    if trades_df is not None and not trades_df.empty:
        for stock, grp in trades_df.groupby("Stock"):
            latest = grp.iloc[-1]
            perf_map[str(stock)] = f"{latest['Trade Status']} ({latest['Actual Return %']}%)"

    cols = [
        "Stock", "Smart Score", "RSI", "Volume Ratio",
        "Trend Score", "Breakout Score", "EMA Score", "Signal"
    ]
    available = [c for c in cols if c in buy_df.columns]
    comp = buy_df[available].copy()
    comp["Actual Performance"] = comp["Stock"].map(perf_map).fillna("NOT TRACKED")

    fluoro_rows = df[df["Stock"].astype(str).str.upper() == "FLUOROCHEM"]
    benchmark = fluoro_rows.iloc[0].to_dict() if not fluoro_rows.empty else None

    return comp.sort_values("Smart Score", ascending=False).reset_index(drop=True), benchmark
# ==========================================
# 8-TAB DASHBOARD UI (NO EXTRA TABS)
# ==========================================
tab_summary, tab_buy, tab_top10, tab_breakout, tab_sweep, tab_ipo, tab_history, tab_perf = st.tabs([
    "1. Market Summary",
    "2. Smart BUY List",
    "3. Top 10 Smart Ranking",
    "4. Breakout Stocks",
    "5. Liquidity Sweep",
    "6. IPO Radar",
    "7. Daily Scan History",
    "8. Strategy Performance"
])

# 1. MARKET SUMMARY
with tab_summary:
    if st.button("SCAN FULL NIFTY 500", type="primary", use_container_width=True, key="btn_scan_v83"):
        try:
            with st.spinner("Scanning NIFTY 500..."):
                df, missing, total, retry_count, raw_data_map = scan_market()

            top10_now = (
                df.sort_values(["Smart Score", "Volume Ratio"], ascending=[False, False])
                .head(10)
                .reset_index(drop=True)
                if not df.empty else pd.DataFrame()
            )
            scan_id = save_history_with_meta(df, top10_now)
            record_buy_signals(df, top10_now, scan_id)
            update_trade_tracker(raw_data_map)

            st.session_state["scanner_data"] = df
            st.session_state["missing_data"] = missing
            st.session_state["universe_total"] = total
            st.session_state["retry_count"] = retry_count
            st.session_state["raw_data_map"] = raw_data_map
            st.success("Scan completed, history saved, and trades updated!")
        except Exception as e:
            st.error(str(e))

    df = st.session_state.get("scanner_data")
    if df is not None and not df.empty:
        buy = df[df["Signal"].isin(["BUY", "BUY + BREAKOUT"])]
        breakout = df[df["Signal"].isin(["BREAKOUT", "BUY + BREAKOUT"])]
        watch = df[df["Signal"] == "WATCH"]
        exits = df[df["Signal"] == "EXIT"]
        avoid = df[df["Signal"] == "AVOID"]

        st.subheader("MARKET SUMMARY")
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("BUY", len(buy))
        c2.metric("BREAKOUT", len(breakout))
        c3.metric("WATCH", len(watch))
        c4.metric("EXIT", len(exits))
        c5.metric("AVOID", len(avoid))

        st.subheader("SCAN STATUS")
        s1, s2, s3, s4 = st.columns(4)
        s1.metric("UNIVERSE", st.session_state.get("universe_total", 0))
        s2.metric("ANALYSED", len(df))
        s3.metric("MISSING", len(st.session_state.get("missing_data", pd.DataFrame())))
        s4.metric("RETRY SUCCESS", st.session_state.get("retry_count", 0))

        st.subheader("🔴 50 EMA EXIT ALERT")
        st.dataframe(exits, use_container_width=True, hide_index=True)

        st.subheader("🟡 WATCH STOCKS")
        st.dataframe(watch, use_container_width=True, hide_index=True)

        st.subheader("⚪ AVOID STOCKS")
        st.dataframe(avoid, use_container_width=True, hide_index=True)

        missing = st.session_state.get("missing_data", pd.DataFrame())
        st.subheader("MISSING STOCKS")
        st.dataframe(missing, use_container_width=True, hide_index=True)

        st.download_button(
            "DOWNLOAD FULL REPORT",
            df.to_csv(index=False).encode("utf-8-sig"),
            "ANAND_V83_FULL.csv",
            "text/csv",
            key="dl_full_v83"
        )
        if not missing.empty:
            st.download_button(
                "DOWNLOAD MISSING",
                missing.to_csv(index=False).encode("utf-8-sig"),
                "ANAND_V83_MISSING.csv",
                "text/csv",
                key="dl_missing_v83"
            )
    else:
        st.info("ઉપરનું 'SCAN FULL NIFTY 500' બટન દબાવીને સ્કેન શરૂ કરો.")

# 2. SMART BUY LIST
with tab_buy:
    df = st.session_state.get("scanner_data")
    if df is not None and not df.empty:
        buy = df[df["Signal"].isin(["BUY", "BUY + BREAKOUT"])].sort_values(
            ["Smart Score", "Volume Ratio"], ascending=[False, False]
        )
        st.subheader("🟢 SMART BUY LIST")
        st.dataframe(buy, use_container_width=True, hide_index=True)
        st.download_button(
            "DOWNLOAD BUY LIST",
            buy.to_csv(index=False).encode("utf-8-sig"),
            "ANAND_V83_BUY.csv",
            "text/csv",
            key="dl_buy_v83"
        )
    else:
        st.info("પહેલા 1. Market Summary માં Scan ચલાવો.")

# 3. TOP 10 SMART RANKING
with tab_top10:
    df = st.session_state.get("scanner_data")
    if df is not None and not df.empty:
        top10 = (
            df.sort_values(["Smart Score", "Volume Ratio"], ascending=[False, False])
            .head(10)
            .reset_index(drop=True)
        )
        st.subheader("🏆 TOP 10 SMART RANKING")
        st.dataframe(top10, use_container_width=True, hide_index=True)
        st.download_button(
            "DOWNLOAD TOP 10",
            top10.to_csv(index=False).encode("utf-8-sig"),
            "ANAND_V83_TOP10.csv",
            "text/csv",
            key="dl_top10_v83"
        )
    else:
        st.info("પહેલા 1. Market Summary માં Scan ચલાવો.")

# 4. BREAKOUT STOCKS
with tab_breakout:
    df = st.session_state.get("scanner_data")
    if df is not None and not df.empty:
        breakout = df[df["Signal"].isin(["BREAKOUT", "BUY + BREAKOUT"])].sort_values(
            ["Smart Score", "Volume Ratio"], ascending=[False, False]
        )
        st.subheader("🔵 BREAKOUT STOCKS")
        st.dataframe(breakout, use_container_width=True, hide_index=True)
    else:
        st.info("પહેલા 1. Market Summary માં Scan ચલાવો.")

# 5. LIQUIDITY SWEEP
with tab_sweep:
    st.subheader("🪤 LIQUIDITY SWEEP / BEAR TRAP — TOP 10")
    st.caption("52W High ની નજીક failed breakout / pullback પછી reclaim થતા સ્ટોક્સ.")

    c1, c2 = st.columns(2)
    lookback_high = c1.slider("Swing High Lookback (days)", 10, 60, 20, 5, key="sweep_lb")
    near_52w_pct = c2.slider("52W High Proximity (%)", 1, 20, 5, 1, key="sweep_52w") / 100.0

    raw_map = st.session_state.get("raw_data_map", {})
    if not raw_map:
        st.info("પહેલા 1. Market Summary માં Scan ચલાવો.")
    else:
        sweep_rows = []
        for sym, sym_df in raw_map.items():
            row = analyse_liquidity_sweep(sym, sym_df, lookback_high=lookback_high, near_52w_pct=near_52w_pct)
            if row:
                sweep_rows.append(row)

        if sweep_rows:
            sweep_df = (
                pd.DataFrame(sweep_rows)
                .sort_values(["Sweep Score", "Volume Ratio"], ascending=[False, False])
                .head(10)
                .reset_index(drop=True)
            )
            st.dataframe(sweep_df, use_container_width=True, hide_index=True)
            st.download_button(
                "DOWNLOAD TOP 10 LIQUIDITY SWEEP",
                sweep_df.to_csv(index=False).encode("utf-8-sig"),
                "ANAND_V83_LIQUIDITY_SWEEP_TOP10.csv",
                "text/csv",
                key="dl_sweep_v83"
            )
        else:
            st.warning("હાલના filters મુજબ કોઈ Liquidity Sweep candidate મળ્યો નથી.")

# 6. IPO RADAR (INDIVIDUAL IPO DELETE FIX)
with tab_ipo:
    st.subheader("🚀 IPO RADAR")
    st.info("NEW LISTED IPO | LIVE MOMENTUM | VWAP | VOLUME | BREAKOUT | ENTRY / SL / T1 / T2")

    st.markdown("#### ➕ ADD NEW LISTED IPO")
    with st.form("add_ipo_form_v83"):
        col1, col2, col3 = st.columns(3)
        ipo_symbol = col1.text_input("NSE Symbol", placeholder="Example: ABC")
        ipo_issue_price = col2.number_input("Issue Price", min_value=0.01, value=100.0, step=1.0)
        ipo_listing_date = col3.date_input("Listing Date", value=date.today())
        add_ipo = st.form_submit_button("ADD IPO", use_container_width=True)

        if add_ipo:
            sym_clean = ipo_symbol.strip().upper()
            if not sym_clean:
                st.error("IPO Symbol જરૂરી છે.")
            else:
                watchlist = load_ipo_watchlist()
                new_row = pd.DataFrame([{
                    "Symbol": sym_clean,
                    "Issue Price": float(ipo_issue_price),
                    "Listing Date": str(ipo_listing_date)
                }])
                watchlist = watchlist[watchlist["Symbol"].astype(str).str.upper() != sym_clean]
                watchlist = pd.concat([watchlist, new_row], ignore_index=True)
                save_ipo_watchlist(watchlist)
                st.success(f"{sym_clean} IPO ઉમેરાયો.")
                st.rerun()

    st.divider()
    st.markdown("#### 📋 IPO WATCHLIST")
    ipo_list = load_ipo_watchlist()

    if ipo_list.empty:
        st.warning("હજુ કોઈ IPO ઉમેરાયેલો નથી.")
    else:
        st.dataframe(ipo_list, use_container_width=True, hide_index=True)

        del_options = ipo_list["Symbol"].astype(str).tolist()
        d1, d2, d3 = st.columns([3, 1, 1])
        selected_del = d1.selectbox("Select IPO to Delete", del_options, key="del_ipo_select_v83")
        if d2.button("DELETE SELECTED IPO", key="btn_del_one_ipo_v83"):
            updated = ipo_list[ipo_list["Symbol"].astype(str) != selected_del].reset_index(drop=True)
            save_ipo_watchlist(updated)
            st.success(f"{selected_del} Watchlist માંથી દૂર થયો.")
            st.rerun()
        if d3.button("DELETE ALL IPO", type="secondary", key="btn_del_all_ipo_v83"):
            save_ipo_watchlist(pd.DataFrame(columns=["Symbol", "Issue Price", "Listing Date"]))
            st.rerun()

        st.divider()
        if st.button("🚀 SCAN ALL IPOs", type="primary", use_container_width=True, key="btn_scan_ipos_v83"):
            ipo_results = []
            progress = st.progress(0)
            status = st.empty()
            total_ipo = len(ipo_list)

            for index, row in ipo_list.iterrows():
                status.write(f"Analysing {row['Symbol']}...")
                res = analyse_ipo(str(row["Symbol"]), float(row["Issue Price"]), str(row["Listing Date"]))
                if res:
                    ipo_results.append(res)
                progress.progress((index + 1) / total_ipo)
                time.sleep(0.3)

            progress.empty()
            status.empty()
            st.session_state["ipo_results"] = pd.DataFrame(ipo_results)
            st.success("IPO Scan Completed!")

        result_df = st.session_state.get("ipo_results")
        if result_df is not None and not result_df.empty:
            st.markdown("#### 🏆 IPO MOMENTUM RESULTS")
            if "Score" in result_df.columns:
                valid_results = result_df[result_df["Score"].notna()].sort_values("Score", ascending=False)
                st.dataframe(valid_results, use_container_width=True, hide_index=True)

                candidates = valid_results[valid_results["Signal"].isin(["STRONG BUY WATCH", "BUY WATCH"])]
                st.markdown("#### ⭐ TODAY'S BEST IPO CANDIDATES")
                if not candidates.empty:
                    best = candidates.iloc[0]
                    st.success(f"BEST CANDIDATE: {best['IPO']} | Score: {best['Score']}/100")
                    a, b, c, d = st.columns(4)
                    a.metric("Current Price", best["Current Price"])
                    b.metric("Entry", best["Entry"])
                    c.metric("Stop Loss", best["Stop Loss"])
                    d.metric("Target 1", best["Target 1"])
                else:
                    st.warning("હાલમાં કોઈ મજબૂત BUY WATCH ઉમેદવાર મળ્યો નથી.")
            else:
                st.dataframe(result_df, use_container_width=True, hide_index=True)

            st.download_button(
                "DOWNLOAD IPO RADAR REPORT",
                result_df.to_csv(index=False).encode("utf-8-sig"),
                "ANAND_IPO_RADAR.csv",
                "text/csv",
                key="dl_ipo_v83"
            )

    st.warning(
        "મહત્વપૂર્ણ: yfinanceનું Intraday Data વાસ્તવિક સમયનું હોવાની ખાતરી નથી. "
        "Data Status તપાસ્યા વગર ટ્રેડિંગ નિર્ણય ન લો."
    )

# 7. DAILY SCAN HISTORY
with tab_history:
    st.subheader("📅 DAILY SCAN HISTORY (PERMANENT)")
    if os.path.exists(HISTORY_FILE):
        try:
            history = pd.read_csv(HISTORY_FILE)
            if "Scan ID" in history.columns:
                scan_ids = sorted(history["Scan ID"].dropna().astype(str).unique().tolist(), reverse=True)
                selected_scan = st.selectbox("Filter by Scan ID", ["ALL"] + scan_ids, key="hist_scan_filter")
                view_hist = history if selected_scan == "ALL" else history[history["Scan ID"].astype(str) == selected_scan]
            else:
                view_hist = history

            st.dataframe(view_hist.tail(200), use_container_width=True, hide_index=True)
            st.download_button(
                "DOWNLOAD FULL HISTORY CSV",
                history.to_csv(index=False).encode("utf-8-sig"),
                "ANAND_SCAN_HISTORY.csv",
                "text/csv",
                key="dl_hist_v83"
            )
        except Exception:
            st.warning("History file could not be read.")
    else:
        st.info("Scan history will appear after the first scan.")

# 8. STRATEGY PERFORMANCE
with tab_perf:
    st.subheader("📊 STRATEGY PERFORMANCE & AUTOMATIC TRADE TRACKING")

    if st.button("🔄 UPDATE ACTIVE TRADES NOW", key="btn_update_trades_v83"):
        with st.spinner("Checking historical High/Low against SL, T1, T2..."):
            updated = update_trade_tracker(st.session_state.get("raw_data_map", {}))
        st.success(f"Updated {len(updated)} tracked trades.")

    trades_df = load_trades()
    summary = compute_performance_summary(trades_df)

    st.markdown("#### A. ALL BUY PERFORMANCE")
    c1, c2, c3, c4, c5, c6, c7, c8 = st.columns(8)
    c1.metric("Total BUY", summary["total"])
    c2.metric("Target 1 Hit", summary["t1"])
    c3.metric("Target 2 Hit", summary["t2"])
    c4.metric("SL Hit", summary["sl"])
    c5.metric("Ambiguous", summary["ambiguous"])
    c6.metric("Active", summary["active"])
    c7.metric("Win Rate %", f"{summary['win_rate']}%")
    c8.metric("Avg Return %", f"{summary['avg_return']}%")

    st.markdown("#### B. TOP 10 PERFORMANCE")
    if not trades_df.empty and "Is Top 10" in trades_df.columns:
        top10_trades = trades_df[trades_df["Is Top 10"].astype(str).str.lower() == "true"]
        t10_sum = compute_performance_summary(top10_trades)
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Top 10 Tracked", t10_sum["total"])
        m2.metric("Target 1 Hit", t10_sum["t1"])
        m3.metric("Target 2 Hit", t10_sum["t2"])
        m4.metric("SL Hit", t10_sum["sl"])
        m5.metric("Active", t10_sum["active"])
    else:
        st.info("Top 10 trade records હજુ ઉપલબ્ધ નથી.")

    st.markdown("#### C. FLUOROCHEM BENCHMARK COMPARISON")
    df_curr = st.session_state.get("scanner_data")
    comp_df, benchmark = build_fluorochem_comparison(df_curr, trades_df)
    if benchmark:
        st.success(
            f"FLUOROCHEM Benchmark -> Smart Score: {benchmark.get('Smart Score')} | "
            f"RSI: {benchmark.get('RSI')} | Vol Ratio: {benchmark.get('Volume Ratio')} | "
            f"Signal: {benchmark.get('Signal')}"
        )
    if not comp_df.empty:
        st.dataframe(comp_df, use_container_width=True, hide_index=True)
    else:
        st.info("સરખામણી માટે પહેલા 1. Market Summary માં Scan ચલાવો.")

    st.markdown("#### 📋 ALL TRACKED BUY TRADES")
    if not trades_df.empty:
        st.dataframe(trades_df, use_container_width=True, hide_index=True)
        st.download_button(
            "DOWNLOAD TRADE TRACKER CSV",
            trades_df.to_csv(index=False).encode("utf-8-sig"),
            "ANAND_TRADE_TRACKER.csv",
            "text/csv",
            key="dl_trades_v83"
        )
    else:
        st.info("નવો BUY signal આવશે ત્યારે અહીં ટ્રેકિંગ શરૂ થશે.")

st.caption("ANAND STOCK SCANNER PRO V8.3 | Technical Screening Only | IPO RADAR | Strategy Performance")
