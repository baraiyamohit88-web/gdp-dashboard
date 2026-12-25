import io
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import requests
import streamlit as st
import yfinance as yf

# ==============================================================================
# CONFIGURATION & CONSTANTS
# ==============================================================================
APP_TITLE = "ANAND STOCK SCANNER PRO V9.0"
HISTORY_FILE = Path("anand_v9_scan_history.json")
MANUAL_IPO_FILE = Path("anand_v9_manual_ipos.json")
DEFAULT_IPO_CSV_FALLBACK = Path("anand_ipo_fallback.csv")

FALLBACK_NIFTY_500_SAMPLE = [
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "ICICIBANK.NS", "INFY.NS",
    "BHARTIARTL.NS", "ITC.NS", "SBIN.NS", "LT.NS", "HCLTECH.NS",
    "AXISBANK.NS", "KOTAKBANK.NS", "MARUTI.NS", "SUNPHARMA.NS", "M&M.NS",
    "TITAN.NS", "BAJFINANCE.NS", "ULTRACEMCO.NS", "ONGC.NS", "NTPC.NS",
    "POWERGRID.NS", "ADANIENT.NS", "ADANIPORTS.NS", "TATAMOTORS.NS", "WIPRO.NS",
    "COALINDIA.NS", "ASIANPAINT.NS", "JSWSTEEL.NS", "TATASTEEL.NS", "TRENT.NS",
]

SECTOR_PROXY_MAP = {
    "NIFTY": "^NSEI",
    "BANK": "^NSEBANK",
    "IT": "^CNXIT",
    "PHARMA": "^CNXPHARMA",
    "AUTO": "^CNXAUTO",
    "METAL": "^CNXMETAL",
    "FMCG": "^CNXFMCG",
}

DEFAULT_IPO_WEIGHTS = {
    "ipo_quality": 15,
    "subscription": 10,
    "listing_behaviour": 15,
    "volume_vwap": 20,
    "accumulation": 15,
    "momentum_rs": 15,
    "breakout_conf": 10,
}

MOBILE_COLS_TAB1 = ["Stock", "Status", "Entry", "Stop Loss", "Score"]
FULL_COLS_TAB1 = ["Stock", "CMP", "Entry", "Stop Loss", "Target 1", "Target 2", "Score", "Setup Reason", "Status"]

MOBILE_COLS_TAB2 = ["Rank", "Stock", "Status", "Entry", "Stop Loss", "Sweep Score"]
FULL_COLS_TAB2 = ["Rank", "Stock", "Setup Type", "CMP", "Entry", "Stop Loss", "Target 1", "Target 2", "R:R", "Sweep Score", "Reason", "Status"]

MOBILE_COLS_TAB3 = ["Rank", "IPO", "Category", "Entry", "Stop Loss", "Score", "Data Status"]
FULL_COLS_TAB3 = ["Rank", "IPO", "CMP", "Entry", "Stop Loss", "Target 1", "Target 2", "Score", "Category", "Reason", "Data Status"]


# ==============================================================================
# PREMIUM BLACK DASHBOARD STYLING
# ==============================================================================
def inject_premium_black_css() -> None:
    st.markdown(
        """
        <style>
            .stApp {
                background-color: #05070c;
                color: #f3f6fc;
            }
            section[data-testid="stSidebar"] {
                background-color: #0b1120;
                border-right: 1px solid #1e293b;
            }
            .anand-header {
                background: linear-gradient(135deg, #0b132b 0%, #111c3a 100%);
                border: 1px solid #1f335c;
                border-radius: 12px;
                padding: 16px 20px;
                margin-bottom: 14px;
            }
            .anand-title {
                font-size: 24px;
                font-weight: 800;
                letter-spacing: 0.5px;
                color: #ffffff;
                margin: 0;
            }
            .anand-sub {
                font-size: 12px;
                color: #9fb3c8;
                margin-top: 4px;
            }
            .badge-buy { color: #22c55e; font-weight: 700; }
            .badge-exit { color: #ef4444; font-weight: 700; }
            .badge-watch { color: #eab308; font-weight: 700; }
            .badge-bo { color: #38bdf8; font-weight: 700; }
            .stButton > button {
                background-color: #132242;
                color: #ffffff;
                border: 1px solid #2b4c8c;
                border-radius: 8px;
                font-weight: 600;
                width: 100%;
            }
            .stButton > button:hover {
                background-color: #1d3566;
                border-color: #60a5fa;
            }
            div[data-testid="stDataFrame"] table {
                font-size: 12px;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ==============================================================================
# DATA DISCOVERY, RETRY & PERSISTENCE LAYER
# ==============================================================================
@st.cache_data(ttl=86400, show_spinner=False)
def discover_nifty_500_symbols() -> Tuple[List[str], str]:
    url = "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv"
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "text/csv,*/*"}
    try:
        resp = requests.get(url, headers=headers, timeout=12)
        if resp.status_code == 200 and "Symbol" in resp.text:
            df = pd.read_csv(io.StringIO(resp.text))
            if "Symbol" in df.columns:
                syms = [
                    f"{str(s).strip().upper()}.NS"
                    for s in df["Symbol"].dropna().unique()
                    if str(s).strip()
                ]
                if len(syms) >= 100:
                    return syms, "NSE Official CSV"
    except Exception:
        pass
    return FALLBACK_NIFTY_500_SAMPLE, "Fallback Curated List"


def fetch_history_with_retry(
    symbol: str,
    period: str = "2y",
    interval: str = "1d",
    retries: int = 3,
    backoff_sec: float = 0.8,
) -> Tuple[Optional[pd.DataFrame], str]:
    """Returns (df, freshness_status) where freshness_status is LIVE/FRESH, DELAYED DATA, or Data Unavailable."""
    for attempt in range(retries):
        try:
            df = yf.download(
                tickers=symbol,
                period=period,
                interval=interval,
                auto_adjust=False,
                progress=False,
                threads=False,
            )
            if df is None or df.empty:
                time.sleep(backoff_sec * (attempt + 1))
                continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = [c[0] for c in df.columns]
            required = {"Open", "High", "Low", "Close", "Volume"}
            if not required.issubset(set(df.columns)):
                return None, "Data Unavailable"
            df = df.dropna(subset=["Open", "High", "Low", "Close"]).copy()
            if len(df) < 30:
                return None, "Data Unavailable"

            last_dt = pd.Timestamp(df.index[-1])
            if last_dt.tzinfo is not None:
                last_dt = last_dt.tz_convert("Asia/Kolkata").tz_localize(None)
            age_days = (datetime.now() - last_dt.to_pydatetime()).total_seconds() / 86400.0
            freshness = "DELAYED DATA" if age_days > 4.5 else "FRESH"
            return df, freshness
        except Exception:
            time.sleep(backoff_sec * (attempt + 1))
    return None, "Data Unavailable"


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_benchmark_series(period: str = "2y") -> Dict[str, pd.Series]:
    benchmarks: Dict[str, pd.Series] = {}
    for name, ticker in SECTOR_PROXY_MAP.items():
        df, _ = fetch_history_with_retry(ticker, period=period, interval="1d", retries=2)
        if df is not None and "Close" in df.columns:
            benchmarks[name] = df["Close"].dropna()
    return benchmarks


def load_json_list(path: Path, default: List[dict]) -> List[dict]:
    if not path.exists():
        return list(default)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else list(default)
    except Exception:
        return list(default)


def save_json_list(path: Path, payload: List[dict]) -> None:
    try:
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def append_scan_history(engine: str, count: int, source_status: str) -> None:
    history = load_json_list(HISTORY_FILE, [])
    history.insert(
        0,
        {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "engine": engine,
            "candidates_returned": count,
            "data_source": source_status,
        },
    )
    save_json_list(HISTORY_FILE, history[:100])


# ==============================================================================
# TECHNICAL INDICATORS
# ==============================================================================
def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return (100.0 - (100.0 / (1.0 + rs))).fillna(50.0)


def compute_ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def compute_sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window=window, min_periods=max(1, window // 2)).mean()


def infer_sector_key(symbol: str) -> str:
    s = symbol.upper()
    if any(k in s for k in ["BANK", "HDFC", "ICICI", "KOTAK", "AXIS", "SBIN"]):
        return "BANK"
    if any(k in s for k in ["TCS", "INFY", "WIPRO", "HCL", "TECH"]):
        return "IT"
    if any(k in s for k in ["PHARMA", "CIPLA", "SUN", "DRREDDY"]):
        return "PHARMA"
    if any(k in s for k in ["MARUTI", "M&M", "TATAMOTORS", "BAJAJ-AUTO", "EICHER"]):
        return "AUTO"
    if any(k in s for k in ["STEEL", "HINDALCO", "JSW", "COAL", "NMDC"]):
        return "METAL"
    if any(k in s for k in ["ITC", "HINDUNILVR", "NESTLE", "BRITANNIA", "DABUR"]):
        return "FMCG"
    return "NIFTY"


# ==============================================================================
# TAB 1A — ORIGINAL MASTER STRATEGY V8.3 (UNTOUCHED FORMULAS)
# ==============================================================================
def run_v8_3_master_strategy(symbol: str, df: pd.DataFrame) -> Optional[dict]:
    close, high, volume = df["Close"], df["High"], df["Volume"]
    if len(df) < 200:
        return None

    rsi_14 = compute_rsi(close, 14)
    ema_21 = compute_ema(close, 21)
    ema_50 = compute_ema(close, 50)
    dma_50 = compute_sma(close, 50)
    dma_200 = compute_sma(close, 200)
    vol_avg_20 = volume.rolling(20).mean()

    cmp_val = float(close.iloc[-1])
    prev_high_20 = float(high.iloc[-21:-1].max())
    high_52w = float(high.iloc[-252:].max()) if len(df) >= 252 else float(high.max())
    vol_ratio = float(volume.iloc[-1] / vol_avg_20.iloc[-1]) if vol_avg_20.iloc[-1] and vol_avg_20.iloc[-1] > 0 else 0.0

    rsi_val = float(rsi_14.iloc[-1])
    ema21_val = float(ema_21.iloc[-1])
    ema50_val = float(ema_50.iloc[-1])
    dma50_val = float(dma_50.iloc[-1])
    dma200_val = float(dma_200.iloc[-1])

    is_breakout = (cmp_val > prev_high_20) and (vol_ratio >= 1.5)
    is_uptrend = (cmp_val > dma200_val) and (ema21_val > ema50_val)

    if cmp_val < dma200_val and rsi_val < 38:
        status = "EXIT"
    elif is_uptrend and is_breakout and rsi_val >= 55:
        status = "BUY + BREAKOUT"
    elif is_breakout:
        status = "BREAKOUT"
    elif is_uptrend and 48 <= rsi_val <= 72 and vol_ratio >= 1.0:
        status = "BUY"
    elif cmp_val >= dma50_val and rsi_val >= 45:
        status = "WATCH"
    else:
        status = "AVOID"

    smart_score = 0.0
    smart_score += 25.0 if cmp_val > dma200_val else 0.0
    smart_score += 20.0 if ema21_val > ema50_val else 0.0
    smart_score += 15.0 if cmp_val > dma50_val else 0.0
    smart_score += min(20.0, max(0.0, (rsi_val - 30.0) * 0.4))
    smart_score += min(20.0, vol_ratio * 8.0)

    entry = round(cmp_val, 2)
    stop_loss = round(min(ema21_val, cmp_val * 0.94), 2)
    risk = max(entry - stop_loss, entry * 0.02)
    target_1 = round(entry + risk * 1.5, 2)
    target_2 = round(entry + risk * 3.0, 2)
    near_52w = (cmp_val / high_52w * 100.0) if high_52w > 0 else 0.0

    return {
        "Stock": symbol.replace(".NS", ""),
        "CMP": round(cmp_val, 2),
        "Entry": entry,
        "Stop Loss": stop_loss,
        "Target 1": target_1,
        "Target 2": target_2,
        "Score": round(smart_score, 1),
        "Setup Reason": f"V8.3 {status} | RSI {rsi_val:.1f}, VolR {vol_ratio:.2f}x, 52W {near_52w:.1f}%",
        "Status": status,
    }


# ==============================================================================
# TAB 1B — INDEPENDENT PRE-BREAKOUT INTELLIGENCE ENGINE (NO DOUBLE COUNTING)
# ==============================================================================
def compute_pre_breakout_intelligence(
    symbol: str,
    df: pd.DataFrame,
    benchmarks: Dict[str, pd.Series],
) -> Optional[dict]:
    close, high, low, volume = df["Close"], df["High"], df["Low"], df["Volume"]
    if len(df) < 120:
        return None

    cmp_val = float(close.iloc[-1])
    vol_avg_20 = volume.rolling(20).mean()
    if not vol_avg_20.iloc[-1] or vol_avg_20.iloc[-1] <= 0:
        return None

    direction = np.sign(close.diff().fillna(0.0))
    obv = (direction * volume).cumsum()
    obv_slope = float((obv.iloc[-1] - obv.iloc[-20]) / (abs(obv.iloc[-20]) + 1.0))
    acc_score = 100.0 if obv_slope > 0.08 else (60.0 if obv_slope > 0 else 20.0)

    vol_5d = float(volume.iloc[-5:].mean())
    vol_20d = float(vol_avg_20.iloc[-1])
    dry_up_ratio = vol_5d / vol_20d
    dry_score = 100.0 if 0.45 <= dry_up_ratio <= 0.85 else (60.0 if dry_up_ratio < 1.0 else 30.0)

    max_spike_15d = float((volume.iloc[-15:] / vol_avg_20.iloc[-15:].replace(0, np.nan)).max() or 0.0)
    abn_score = 100.0 if max_spike_15d >= 2.0 else (65.0 if max_spike_15d >= 1.5 else 30.0)

    range_20 = (high.iloc[-20:].max() - low.iloc[-20:].min()) / max(cmp_val, 1e-6)
    range_60 = (high.iloc[-60:].max() - low.iloc[-60:].min()) / max(cmp_val, 1e-6)
    vcp_ratio = float(range_20 / range_60) if range_60 > 0 else 1.0
    vcp_score = 100.0 if vcp_ratio <= 0.65 else (70.0 if vcp_ratio <= 0.85 else 35.0)

    nifty = benchmarks.get("NIFTY")
    rs_nifty = 0.0
    if nifty is not None and len(nifty) >= 65:
        aligned = pd.concat([close, nifty], axis=1, join="inner").dropna()
        if len(aligned) >= 65:
            rs_nifty = float((aligned.iloc[-1, 0] / aligned.iloc[-61, 0] - 1.0) - (aligned.iloc[-1, 1] / aligned.iloc[-61, 1] - 1.0))
    rs_nifty_score = min(100.0, max(0.0, 50.0 + rs_nifty * 250.0))

    sec_key = infer_sector_key(symbol)
    sec_series = benchmarks.get(sec_key)
    rs_sector = 0.0
    if sec_series is not None and len(sec_series) >= 65:
        aligned_s = pd.concat([close, sec_series], axis=1, join="inner").dropna()
        if len(aligned_s) >= 65:
            rs_sector = float((aligned_s.iloc[-1, 0] / aligned_s.iloc[-61, 0] - 1.0) - (aligned_s.iloc[-1, 1] / aligned_s.iloc[-61, 1] - 1.0))
    rs_sector_score = min(100.0, max(0.0, 50.0 + rs_sector * 250.0))

    hh = high.iloc[-10:].max() >= high.iloc[-30:-10].max() * 0.98
    hl = low.iloc[-10:].min() > low.iloc[-30:-10].min()
    hhhl_score = 100.0 if (hh and hl) else (65.0 if hl else 30.0)

    res_60 = float(high.iloc[-60:].max())
    dist_res_pct = ((res_60 - cmp_val) / res_60 * 100.0) if res_60 > 0 else 100.0
    res_score = 100.0 if 0.5 <= dist_res_pct <= 5.0 else (65.0 if dist_res_pct <= 9.0 else 30.0)

    rng = (high.iloc[-10:] - low.iloc[-10:]).replace(0, np.nan)
    close_pos = ((close.iloc[-10:] - low.iloc[-10:]) / rng).mean()
    abs_score = float(min(100.0, max(0.0, (close_pos if not np.isnan(close_pos) else 0.5) * 120.0)))

    ret_std = float(close.pct_change().iloc[-15:].std() or 0.05)
    cons_score = 100.0 if ret_std < 0.018 else (70.0 if ret_std < 0.03 else 35.0)

    ema20 = float(compute_ema(close, 20).iloc[-1])
    ema50 = float(compute_ema(close, 50).iloc[-1])
    ready_score = 100.0 if (cmp_val >= ema20 >= ema50 and dist_res_pct <= 6.0) else 50.0

    confirmed_breakout = cmp_val > res_60 and float(volume.iloc[-1] / vol_20d) >= 1.8
    if confirmed_breakout:
        return None

    # 11 distinct factors (no duplicate sector RS)
    factors = [
        acc_score, dry_score, abn_score, vcp_score,
        rs_nifty_score, rs_sector_score, hhhl_score, res_score,
        abs_score, cons_score, ready_score,
    ]
    research_score = round(float(np.mean(factors)), 1)
    if research_score < 62.0:
        return None

    entry = round(res_60 * 1.003, 2)
    stop_loss = round(float(low.iloc[-10:].min()) * 0.99, 2)
    if stop_loss >= entry:
        stop_loss = round(entry * 0.95, 2)
    risk = max(entry - stop_loss, entry * 0.02)

    return {
        "Stock": symbol.replace(".NS", ""),
        "CMP": round(cmp_val, 2),
        "Entry": entry,
        "Stop Loss": stop_loss,
        "Target 1": round(entry + risk * 2.0, 2),
        "Target 2": round(entry + risk * 3.5, 2),
        "Score": research_score,
        "Setup Reason": f"Pre-BO | VCP {vcp_ratio:.2f}, DryUp {dry_up_ratio:.2f}x, Gap {dist_res_pct:.1f}%, RS {rs_nifty*100:+.1f}%",
        "Status": "PRE-BREAKOUT",
    }


# ==============================================================================
# TAB 2 — LIQUIDITY SWEEP INTELLIGENCE PRO (R:R >= 1.5 FILTER)
# ==============================================================================
def compute_liquidity_sweep_intelligence(symbol: str, df: pd.DataFrame) -> Optional[dict]:
    if len(df) < 60:
        return None

    o, h, l, c, v = df["Open"], df["High"], df["Low"], df["Close"], df["Volume"]
    cmp_val = float(c.iloc[-1])
    vol_avg = float(v.iloc[-21:-1].mean() or 1.0)
    vol_ratio = float(v.iloc[-1] / vol_avg) if vol_avg > 0 else 0.0

    swing_high_20 = float(h.iloc[-21:-1].max())
    swing_low_20 = float(l.iloc[-21:-1].min())
    high_52w = float(h.iloc[-252:].max()) if len(df) >= 252 else float(h.max())
    low_52w = float(l.iloc[-252:].min()) if len(df) >= 252 else float(l.min())

    last_open, last_high, last_low, last_close = float(o.iloc[-1]), float(h.iloc[-1]), float(l.iloc[-1]), float(c.iloc[-1])
    body = abs(last_close - last_open)
    lower_wick = min(last_open, last_close) - last_low
    upper_wick = last_high - max(last_open, last_close)

    mfm = ((c - l) - (h - c)) / (h - l).replace(0, np.nan)
    ad_ratio = float((mfm.fillna(0.0) * v).iloc[-10:].sum() / (v.iloc[-10:].sum() + 1.0))
    ad_tag = "ACCUMULATION" if ad_ratio > 0.15 else ("DISTRIBUTION" if ad_ratio < -0.15 else "NEUTRAL")

    ema_50 = float(compute_ema(c, 50).iloc[-1])
    trend_ok = cmp_val >= ema_50

    setup_type = None
    status = "PRE-CONFIRMATION"
    score = 0.0
    reason = ""

    if last_low < swing_low_20 and last_close > swing_low_20:
        setup_type = "BEAR TRAP / SELL-SIDE SWEEP"
        wick_ok = lower_wick > body * 1.2
        vol_ok = vol_ratio >= 1.2
        score = 55.0 + (15.0 if wick_ok else 0.0) + (15.0 if vol_ok else 0.0) + (10.0 if trend_ok else 0.0)
        status = "CONFIRMED" if (wick_ok and vol_ok) else "PRE-CONFIRMATION"
        reason = f"Swept {swing_low_20:.2f}, Reclaimed | {ad_tag}, Vol {vol_ratio:.2f}x"
    elif last_high > swing_high_20 and last_close < swing_high_20:
        setup_type = "BULL TRAP / BUY-SIDE SWEEP"
        wick_ok = upper_wick > body * 1.2
        vol_ok = vol_ratio >= 1.2
        score = 55.0 + (15.0 if wick_ok else 0.0) + (15.0 if vol_ok else 0.0) + (10.0 if not trend_ok else 0.0)
        status = "CONFIRMED" if (wick_ok and vol_ok) else "PRE-CONFIRMATION"
        reason = f"Swept {swing_high_20:.2f}, Rejected | {ad_tag}, Vol {vol_ratio:.2f}x"
    elif last_low <= low_52w * 1.005 and last_close > low_52w:
        setup_type = "52W LOW LIQUIDITY SWEEP"
        score = 68.0
        reason = f"52W Low Reclaim ({low_52w:.2f}) | {ad_tag}"
    elif last_high >= high_52w * 0.995 and last_close < high_52w:
        setup_type = "52W HIGH BULL TRAP"
        score = 66.0
        reason = f"52W High Rejection ({high_52w:.2f}) | {ad_tag}"

    if setup_type is None or score < 60.0:
        return None

    is_bullish = "BEAR TRAP" in setup_type or "LOW" in setup_type
    entry = round(cmp_val, 2)
    if is_bullish:
        stop_loss = round(last_low * 0.992, 2)
        risk = max(entry - stop_loss, entry * 0.015)
        target_1 = round(entry + risk * 2.0, 2)
        target_2 = round(entry + risk * 3.5, 2)
    else:
        stop_loss = round(last_high * 1.008, 2)
        risk = max(stop_loss - entry, entry * 0.015)
        target_1 = round(entry - risk * 2.0, 2)
        target_2 = round(entry - risk * 3.5, 2)

    rr = round(abs(target_2 - entry) / max(abs(entry - stop_loss), 1e-4), 2)
    if rr < 1.5:
        return None

    return {
        "Stock": symbol.replace(".NS", ""),
        "Setup Type": setup_type,
        "CMP": round(cmp_val, 2),
        "Entry": entry,
        "Stop Loss": stop_loss,
        "Target 1": target_1,
        "Target 2": target_2,
        "R:R": rr,
        "Sweep Score": round(min(100.0, score), 1),
        "Reason": reason,
        "Status": status,
    }


# ==============================================================================
# TAB 3 — IPO RADAR INTELLIGENCE PRO (CSV FALLBACK + DELAYED DATA GATE)
# ==============================================================================
def load_ipo_csv_fallback(csv_path: Path) -> List[dict]:
    if not csv_path.exists():
        return []
    try:
        df = pd.read_csv(csv_path)
        if df.empty:
            return []
        rows = []
        for _, r in df.iterrows():
            sym = str(r.get("symbol", r.get("Symbol", ""))).strip().upper()
            if not sym:
                continue
            rows.append(
                {
                    "symbol": sym,
                    "issue_price": r.get("issue_price", r.get("Issue Price")),
                    "listing_date": r.get("listing_date", r.get("Listing Date", "CSV")),
                    "total_sub": r.get("total_sub", r.get("Subscription")),
                    "pe_ratio": r.get("pe_ratio"),
                    "roe": r.get("roe"),
                    "debt_to_equity": r.get("debt_to_equity"),
                    "source": f"CSV Fallback ({csv_path.name})",
                }
            )
        return rows
    except Exception:
        return []


@st.cache_data(ttl=3600, show_spinner=False)
def discover_recent_nse_ipos(csv_fallback_path: str) -> Tuple[List[dict], str]:
    url = "https://www.nseindia.com/api/ipo-current-issue"
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    try:
        resp = requests.get(url, headers=headers, timeout=8)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and data:
                rows = []
                for item in data:
                    sym = str(item.get("symbol", "")).strip().upper()
                    if not sym:
                        continue
                    rows.append(
                        {
                            "symbol": sym,
                            "issue_price": item.get("issuePrice"),
                            "listing_date": item.get("listingDate"),
                            "total_sub": item.get("noOfTimeSubscribed"),
                            "source": "NSE API",
                        }
                    )
                if rows:
                    return rows, "NSE API"
    except Exception:
        pass

    csv_rows = load_ipo_csv_fallback(Path(csv_fallback_path))
    if csv_rows:
        return csv_rows, f"CSV Fallback ({Path(csv_fallback_path).name})"
    return [], "NSE IPO Discovery Unavailable"


def compute_ipo_radar_intelligence(
    ipo_record: dict,
    weights: Dict[str, int] = DEFAULT_IPO_WEIGHTS,
) -> dict:
    symbol = str(ipo_record.get("symbol", "")).strip().upper()
    ns_symbol = symbol if symbol.endswith(".NS") else f"{symbol}.NS"
    issue_price = ipo_record.get("issue_price")
    listing_date = ipo_record.get("listing_date") or "Unknown"

    df, freshness = fetch_history_with_retry(ns_symbol, period="6mo", interval="1d", retries=2)
    if df is None or df.empty or freshness in ("DELAYED DATA", "Data Unavailable"):
        status_label = freshness if freshness != "FRESH" else "Data Unavailable"
        return {
            "IPO": symbol,
            "CMP": "NO TRADE",
            "Entry": "BLOCKED",
            "Stop Loss": "BLOCKED",
            "Target 1": "BLOCKED",
            "Target 2": "BLOCKED",
            "Score": 0.0,
            "Category": "WAIT - DELAYED DATA" if status_label == "DELAYED DATA" else "Data Unavailable",
            "Reason": f"Entries blocked due to {status_label}; no synthetic targets generated.",
            "Data Status": status_label,
        }

    cmp_val = float(df["Close"].iloc[-1])
    open_1, high_1, low_1, close_1 = float(df["Open"].iloc[0]), float(df["High"].iloc[0]), float(df["Low"].iloc[0]), float(df["Close"].iloc[0])
    recovery_pct = ((close_1 - open_1) / open_1 * 100.0) if open_1 > 0 else 0.0
    day3_breakout = len(df) >= 3 and float(df["Close"].iloc[2]) > high_1
    ema9 = float(compute_ema(df["Close"], 9).iloc[-1])
    ema21 = float(compute_ema(df["Close"], 21).iloc[-1])
    rsi_val = float(compute_rsi(df["Close"], 14).iloc[-1])

    sub_total = ipo_record.get("total_sub")
    sub_note = f"Sub {sub_total}x" if pd.notna(sub_total) and sub_total != "" else "Sub N/A"
    sub_score = 50.0 if sub_note == "Sub N/A" else (75.0 if float(sub_total) >= 1.0 else 45.0)

    fund_available = all(pd.notna(ipo_record.get(k)) for k in ["pe_ratio", "roe", "debt_to_equity"])
    fund_score = 65.0 if fund_available else 40.0

    listing_score = 85.0 if (recovery_pct > 2.0 and close_1 >= low_1) else 55.0
    vol_score = 75.0 if float(df["Volume"].iloc[-1]) > 0 else 30.0
    acc_score = 75.0 if (len(df) >= 3 and float(df["Low"].iloc[-1]) >= low_1) else 50.0
    mom_score = 80.0 if (cmp_val >= ema9 >= ema21 and 45 <= rsi_val <= 80) else 50.0
    bo_score = 85.0 if day3_breakout else 55.0

    total_w = sum(weights.values()) or 100
    weighted_score = (
        fund_score * weights["ipo_quality"]
        + sub_score * weights["subscription"]
        + listing_score * weights["listing_behaviour"]
        + vol_score * weights["volume_vwap"]
        + acc_score * weights["accumulation"]
        + mom_score * weights["momentum_rs"]
        + bo_score * weights["breakout_conf"]
    ) / total_w

    entry = round(cmp_val, 2)
    stop_loss = round(float(df["Low"].iloc[-5:].min()) * 0.98, 2)
    if stop_loss >= entry:
        stop_loss = round(entry * 0.94, 2)
    risk = max(entry - stop_loss, entry * 0.03)

    gain_txt = (
        f"{((cmp_val - float(issue_price)) / float(issue_price) * 100.0):+.1f}% vs Issue"
        if pd.notna(issue_price) and float(issue_price) > 0
        else "Issue N/A"
    )

    return {
        "IPO": symbol,
        "CMP": round(cmp_val, 2),
        "Entry": entry,
        "Stop Loss": stop_loss,
        "Target 1": round(entry + risk * 1.8, 2),
        "Target 2": round(entry + risk * 3.2, 2),
        "Score": round(weighted_score, 1),
        "Category": "CONFIRMED BREAKOUT" if day3_breakout and cmp_val >= ema21 else "PRE-BREAKOUT / WATCH",
        "Reason": f"List {listing_date} | {gain_txt} | {sub_note} | RSI {rsi_val:.1f}",
        "Data Status": "Partial (Fund N/A)" if not fund_available else "Complete",
    }


# ==============================================================================
# STREAMLIT DASHBOARD UI
# ==============================================================================
def main() -> None:
    st.set_page_config(page_title=APP_TITLE, layout="wide")
    inject_premium_black_css()

    if "manual_ipos" not in st.session_state:
        st.session_state["manual_ipos"] = load_json_list(MANUAL_IPO_FILE, [])

    st.markdown(
        f"""
        <div class="anand-header">
            <div class="anand-title">{APP_TITLE}</div>
            <div class="anand-sub">
                BACKEND = ADVANCED INTELLIGENCE &nbsp;|&nbsp; Freshness: {datetime.now().strftime("%Y-%m-%d %H:%M:%S IST")}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    universe, universe_source = discover_nifty_500_symbols()

    with st.sidebar:
        st.markdown("### Controls")
        scan_limit = st.selectbox("Universe Size", [30, 75, 150, len(universe)], index=0)
        mobile_view = st.toggle("Mobile Compact Tables", value=True)
        ipo_csv_path = st.text_input("IPO CSV Fallback Path", value=str(DEFAULT_IPO_CSV_FALLBACK))
        st.caption(f"Universe: {universe_source}")
        st.markdown("---")
        st.markdown('<span class="badge-buy">GREEN</span> BUY / STRONG', unsafe_allow_html=True)
        st.markdown('<span class="badge-bo">BLUE</span> BREAKOUT', unsafe_allow_html=True)
        st.markdown('<span class="badge-watch">YELLOW</span> WATCH / DELAYED', unsafe_allow_html=True)
        st.markdown('<span class="badge-exit">RED</span> EXIT / BLOCKED', unsafe_allow_html=True)

    tab1, tab2, tab3, tab4 = st.tabs(["MASTER", "SWEEP", "IPO RADAR", "HISTORY"])

    # TAB 1
    with tab1:
        if st.button("Scan Tab 1 (Top 10 Each)", key="btn_tab1"):
            targets = universe[:scan_limit]
            benchmarks = fetch_benchmark_series(period="2y")
            v83_rows, pre_rows, delayed_blocked = [], [], []
            prog = st.progress(0.0)
            for idx, sym in enumerate(targets):
                df, freshness = fetch_history_with_retry(sym, period="2y", interval="1d", retries=2)
                if df is None or freshness == "DELAYED DATA":
                    delayed_blocked.append(f"{sym.replace('.NS', '')} ({freshness})")
                else:
                    r1 = run_v8_3_master_strategy(sym, df)
                    if r1:
                        v83_rows.append(r1)
                    r2 = compute_pre_breakout_intelligence(sym, df, benchmarks)
                    if r2:
                        pre_rows.append(r2)
                prog.progress((idx + 1) / len(targets))

            st.session_state["t1_v83"] = sorted(v83_rows, key=lambda x: x["Score"], reverse=True)[:10]
            st.session_state["t1_pre"] = sorted(pre_rows, key=lambda x: x["Score"], reverse=True)[:10]
            st.session_state["t1_blocked"] = delayed_blocked
            append_scan_history("TAB 1", len(st.session_state["t1_pre"]), universe_source)

        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### Original V8.3 Top 10")
            df_v83 = pd.DataFrame(st.session_state.get("t1_v83", []))
            if not df_v83.empty:
                cols = [c for c in (MOBILE_COLS_TAB1 if mobile_view else FULL_COLS_TAB1) if c in df_v83.columns]
                st.dataframe(df_v83[cols], use_container_width=True, hide_index=True)
                st.download_button("Export V8.3 CSV", df_v83.to_csv(index=False).encode("utf-8"), "v8_3_top10.csv", key="dl_v83")
            else:
                st.info("No V8.3 candidates.")
        with c2:
            st.markdown("#### Pre-Breakout Top 10")
            df_pre = pd.DataFrame(st.session_state.get("t1_pre", []))
            if not df_pre.empty:
                cols = [c for c in (MOBILE_COLS_TAB1 if mobile_view else FULL_COLS_TAB1) if c in df_pre.columns]
                st.dataframe(df_pre[cols], use_container_width=True, hide_index=True)
                st.download_button("Export Pre-BO CSV", df_pre.to_csv(index=False).encode("utf-8"), "pre_bo_top10.csv", key="dl_pre")
            else:
                st.info("No Pre-Breakout candidates.")

        blocked = st.session_state.get("t1_blocked", [])
        if blocked:
            st.caption(f"Blocked/Missing ({len(blocked)}): {', '.join(blocked[:20])}")

    # TAB 2
    with tab2:
        if st.button("Scan Tab 2 (Top 10 Sweeps)", key="btn_tab2"):
            targets = universe[:scan_limit]
            sweep_rows = []
            prog = st.progress(0.0)
            for idx, sym in enumerate(targets):
                df, freshness = fetch_history_with_retry(sym, period="1y", interval="1d", retries=2)
                if df is not None and freshness == "FRESH":
                    res = compute_liquidity_sweep_intelligence(sym, df)
                    if res:
                        sweep_rows.append(res)
                prog.progress((idx + 1) / len(targets))

            top_sweeps = sorted(sweep_rows, key=lambda x: x["Sweep Score"], reverse=True)[:10]
            for i, item in enumerate(top_sweeps, start=1):
                item["Rank"] = i
            st.session_state["t2_sweeps"] = top_sweeps
            append_scan_history("TAB 2", len(top_sweeps), universe_source)

        df_sweep = pd.DataFrame(st.session_state.get("t2_sweeps", []))
        if not df_sweep.empty:
            cols = [c for c in (MOBILE_COLS_TAB2 if mobile_view else FULL_COLS_TAB2) if c in df_sweep.columns]
            st.dataframe(df_sweep[cols], use_container_width=True, hide_index=True)
            st.download_button("Export Sweep CSV", df_sweep.to_csv(index=False).encode("utf-8"), "sweep_top10.csv", key="dl_sweep")
        else:
            st.info("No qualified Liquidity Sweep setups (empty result).")

    # TAB 3
    with tab3:
        with st.expander("Manual IPO Watchlist (Duplicate Safe)", expanded=False):
            m1, m2, m3 = st.columns(3)
            m_sym = m1.text_input("NSE Symbol", key="m_sym").strip().upper()
            m_issue = m2.number_input("Issue Price", min_value=0.0, value=0.0, step=1.0, key="m_issue")
            m_date = m3.text_input("Listing Date", placeholder="YYYY-MM-DD", key="m_date")
            if st.button("Add Manual IPO", key="btn_add_ipo"):
                if m_sym:
                    existing = {str(x.get("symbol", "")).upper() for x in st.session_state["manual_ipos"]}
                    if m_sym not in existing:
                        st.session_state["manual_ipos"].append(
                            {
                                "symbol": m_sym,
                                "issue_price": m_issue if m_issue > 0 else None,
                                "listing_date": m_date or "Manual",
                                "source": "Manual",
                            }
                        )
                        save_json_list(MANUAL_IPO_FILE, st.session_state["manual_ipos"])
                        st.rerun()
                    else:
                        st.warning(f"{m_sym} already in watchlist.")
            st.caption(f"Watchlist ({len(st.session_state['manual_ipos'])}): " + ", ".join(x["symbol"] for x in st.session_state["manual_ipos"]))

        if st.button("Scan Tab 3 (Top 10 IPOs)", key="btn_tab3"):
            auto_ipos, ipo_source = discover_recent_nse_ipos(ipo_csv_path)
            combined: Dict[str, dict] = {}
            for rec in auto_ipos + st.session_state["manual_ipos"]:
                sym = str(rec.get("symbol", "")).strip().upper()
                if sym and sym not in combined:
                    combined[sym] = rec

            ipo_results = [compute_ipo_radar_intelligence(rec) for rec in combined.values()]
            ipo_results = sorted(ipo_results, key=lambda x: x["Score"], reverse=True)[:10]
            for i, item in enumerate(ipo_results, start=1):
                item["Rank"] = i
            st.session_state["t3_ipos"] = ipo_results
            st.session_state["t3_source"] = ipo_source
            append_scan_history("TAB 3", len(ipo_results), ipo_source)

        if st.session_state.get("t3_source"):
            st.caption(f"IPO Discovery Source: {st.session_state['t3_source']}")

        df_ipo = pd.DataFrame(st.session_state.get("t3_ipos", []))
        if not df_ipo.empty:
            cols = [c for c in (MOBILE_COLS_TAB3 if mobile_view else FULL_COLS_TAB3) if c in df_ipo.columns]
            st.dataframe(df_ipo[cols], use_container_width=True, hide_index=True)
            st.download_button("Export IPO CSV", df_ipo.to_csv(index=False).encode("utf-8"), "ipo_top10.csv", key="dl_ipo")
        else:
            st.info("Add IPOs to CSV fallback/watchlist and click Scan.")

    # TAB 4
    with tab4:
        hist = load_json_list(HISTORY_FILE, [])
        if hist:
            st.dataframe(pd.DataFrame(hist), use_container_width=True, hide_index=True)
        else:
            st.info("No scan history recorded yet.")


if __name__ == "__main__":
    main()
