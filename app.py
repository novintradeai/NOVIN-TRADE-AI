# ============================================================
# MUSTAFA AI V40
# PART 1 OF 8
# CORE / CONFIGURATION / SESSION / RTL FOUNDATION
# ============================================================

import streamlit as st
import pandas as pd
import numpy as np
import requests
import time
import math
import json
import logging
import traceback

from datetime import datetime, timezone
from typing import Any, Dict, List


# ------------------------------------------------------------
# PAGE CONFIGURATION
# ------------------------------------------------------------

st.set_page_config(
    page_title="MUSTAFA AI",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="collapsed"
)


# ------------------------------------------------------------
# APPLICATION CONFIGURATION
# ------------------------------------------------------------

APP_NAME = "MUSTAFA AI"
APP_VERSION = "V40"

OKX_BASE_URL = "https://www.okx.com"

REQUEST_TIMEOUT = 15
MAX_RETRIES = 3

DEFAULT_SCAN_LIMIT = 100
MAX_SCAN_LIMIT = 100

DEFAULT_MIN_SCORE = 65
CANDLE_LIMIT = 200

DEFAULT_CAPITAL = 100.0
DEFAULT_RISK_PERCENT = 1.0
DEFAULT_LEVERAGE = 5

SUPPORTED_TIMEFRAMES = [
    "15m",
    "1H",
    "4H",
    "1D"
]

TIMEFRAME_WEIGHTS = {
    "15m": 0.15,
    "1H": 0.25,
    "4H": 0.35,
    "1D": 0.25
}


# ------------------------------------------------------------
# EXCLUDED ASSETS
# ------------------------------------------------------------

EXCLUDED_BASE_ASSETS = {
    "USDT", "USDC", "BUSD", "DAI",
    "TUSD", "FDUSD", "USDP", "USDE",
    "USDD", "UST", "USTC", "EURC",
    "PYUSD", "USDS", "USDG",
    "PAXG", "XAUT"
}

EXCLUDED_SYMBOL_KEYWORDS = {
    "UP", "DOWN", "BULL", "BEAR",
    "3L", "3S", "5L", "5S"
}


# ------------------------------------------------------------
# LOGGING
# ------------------------------------------------------------

logging.basicConfig(
    level=logging.ERROR,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger("MUSTAFA_AI")


# ------------------------------------------------------------
# SAFE DATA HELPERS
# ------------------------------------------------------------

def safe_float(value, default=0.0):

    try:

        if value is None:
            return default

        result = float(value)

        if not math.isfinite(result):
            return default

        return result

    except (ValueError, TypeError, OverflowError):

        return default


def safe_int(value, default=0):

    try:
        return int(float(value))

    except (ValueError, TypeError, OverflowError):
        return default


def safe_dict(value):

    return value if isinstance(value, dict) else {}


def safe_list(value):

    return value if isinstance(value, list) else []


def safe_text(value, default=""):

    if value is None:
        return default

    try:
        return str(value).strip()

    except Exception:
        return default


def clamp(value, minimum, maximum):

    value = safe_float(value, minimum)

    return max(
        minimum,
        min(maximum, value)
    )


# ------------------------------------------------------------
# SYMBOL HELPERS
# ------------------------------------------------------------

def normalize_symbol(symbol):

    symbol = safe_text(
        symbol
    ).upper()

    symbol = symbol.replace(
        "/", "-"
    ).replace(
        "_", "-"
    ).replace(
        " ", ""
    )

    if not symbol:
        return ""

    if "-" not in symbol and symbol.endswith("USDT"):

        symbol = (
            symbol[:-4] + "-USDT"
        )

    return symbol


def is_valid_spot_symbol(symbol):

    symbol = normalize_symbol(
        symbol
    )

    if not symbol:
        return False

    parts = symbol.split("-")

    if len(parts) != 2:
        return False

    base, quote = parts

    if not base or quote != "USDT":
        return False

    if base in EXCLUDED_BASE_ASSETS:
        return False

    if any(
        keyword in base
        for keyword in EXCLUDED_SYMBOL_KEYWORDS
    ):
        return False

    if not base.isalnum():
        return False

    return True


# ------------------------------------------------------------
# DATE AND TIME
# ------------------------------------------------------------

def current_timestamp():

    return int(
        time.time()
    )


def current_datetime():

    return datetime.now(
        timezone.utc
    ).strftime(
        "%Y-%m-%d %H:%M:%S UTC"
    )


# ------------------------------------------------------------
# ERROR MANAGEMENT
# ------------------------------------------------------------

def record_application_error(
    function_name,
    error
):

    try:

        logger.error(
            "%s: %s",
            function_name,
            error
        )

        if "application_errors" not in st.session_state:

            st.session_state[
                "application_errors"
            ] = []

        st.session_state[
            "application_errors"
        ].append({
            "function": safe_text(
                function_name,
                "Unknown"
            ),
            "error": safe_text(
                error,
                "Unknown error"
            ),
            "time": current_datetime()
        })

        st.session_state[
            "application_errors"
        ] = st.session_state[
            "application_errors"
        ][-30:]

    except Exception:

        logger.exception(
            "Could not record application error"
        )


# ------------------------------------------------------------
# VALIDATION
# ------------------------------------------------------------

def validate_positive_number(
    value,
    default=1.0
):

    value = safe_float(
        value,
        default
    )

    if value <= 0:
        return default

    return value


def validate_scan_limit(value):

    return safe_int(
        clamp(
            safe_int(value, DEFAULT_SCAN_LIMIT),
            1,
            MAX_SCAN_LIMIT
        )
    )


def validate_score(value):

    return clamp(
        value,
        0,
        100
    )


def validate_direction(direction):

    direction = safe_text(
        direction
    ).upper()

    if direction in ("LONG", "SHORT"):
        return direction

    return "NEUTRAL"


# ------------------------------------------------------------
# SESSION DEFAULTS
# ------------------------------------------------------------

SESSION_DEFAULTS = {

    "selected_page": "داشبورد",

    "settings_open": False,

    "monitoring_enabled": False,

    "scan_results": [],

    "scan_statistics": {},

    "last_scan_result": None,

    "last_scan_time": None,

    "selected_symbol": "",

    "capital": DEFAULT_CAPITAL,

    "risk_percent": DEFAULT_RISK_PERCENT,

    "leverage": DEFAULT_LEVERAGE,

    "scan_limit": DEFAULT_SCAN_LIMIT,

    "min_score": DEFAULT_MIN_SCORE,

    "scan_mode": "اسکن محدود",

    "manual_analysis_result": None,

    "application_errors": [],

    "scan_running": False,

    "scan_offset": 0,

    "scan_all_symbols": False,

    "connection_status": None,

    "market_cache_status": None
}


# ------------------------------------------------------------
# SESSION INITIALIZATION
# ------------------------------------------------------------

def initialize_session():

    for key, value in SESSION_DEFAULTS.items():

        if key not in st.session_state:

            if isinstance(value, (dict, list)):
                st.session_state[key] = value.copy()

            else:
                st.session_state[key] = value


# ------------------------------------------------------------
# BASIC APPLICATION CHECK
# ------------------------------------------------------------

def application_basic_check():

    required_modules = {
        "streamlit": st,
        "pandas": pd,
        "numpy": np,
        "requests": requests
    }

    return all(
        module is not None
        for module in required_modules.values()
    )


# ------------------------------------------------------------
# INITIALIZE
# ------------------------------------------------------------

initialize_session()


# ============================================================
# END OF PART 1
# ============================================================

# ============================================================
# MUSTAFA AI V40
# PART 2 OF 8
# OKX CONNECTION / SPOT INSTRUMENTS / TICKERS / CANDLES
# ============================================================

OKX_CACHE = {
    "instruments": {"time": 0, "data": []},
    "tickers": {"time": 0, "data": {}},
    "candles": {}
}

CACHE_TTL = 15


def okx_request(endpoint, params=None):
    """ارسال درخواست امن به API صرافی OKX."""
    url = OKX_BASE_URL.rstrip("/") + endpoint

    for attempt in range(MAX_RETRIES):
        try:
            response = requests.get(
                url,
                params=params or {},
                timeout=REQUEST_TIMEOUT,
                headers={"Accept": "application/json"}
            )

            response.raise_for_status()
            payload = response.json()

            if not isinstance(payload, dict):
                return {
                    "success": False,
                    "data": [],
                    "error": "پاسخ نامعتبر از سرور OKX"
                }

            if str(payload.get("code", "")) != "0":
                return {
                    "success": False,
                    "data": [],
                    "error": safe_text(payload.get("msg", "خطای API"))
                }

            return {
                "success": True,
                "data": safe_list(payload.get("data")),
                "error": None
            }

        except requests.exceptions.Timeout:
            error = "مهلت اتصال به OKX به پایان رسید."
        except requests.exceptions.RequestException as exc:
            error = safe_text(exc)
        except (ValueError, TypeError) as exc:
            error = safe_text(exc)

        if attempt < MAX_RETRIES - 1:
            time.sleep(1.0 + attempt)

    return {
        "success": False,
        "data": [],
        "error": error
    }


def get_spot_instruments(force_refresh=False):
    """دریافت نمادهای فعال بازار Spot."""
    now = time.time()
    cached = OKX_CACHE["instruments"]

    if (
        not force_refresh
        and cached["data"]
        and now - cached["time"] < 300
    ):
        return cached["data"]

    result = okx_request(
        "/api/v5/public/instruments",
        {"instType": "SPOT"}
    )

    if not result["success"]:
        record_application_error(
            "دریافت نمادهای OKX",
            result["error"]
        )
        return cached["data"] or []

    instruments = []

    for item in result["data"]:
        if not isinstance(item, dict):
            continue

        inst_id = safe_text(item.get("instId")).upper()
        state = safe_text(item.get("state")).lower()
        quote = safe_text(item.get("quoteCcy")).upper()

        if not inst_id or not inst_id.endswith("-USDT"):
            continue

        if quote != "USDT":
            continue

        if state and state != "live":
            continue

        if not is_valid_spot_symbol(inst_id):
            continue

        instruments.append(item)

    OKX_CACHE["instruments"] = {
        "time": now,
        "data": instruments
    }

    return instruments


def get_market_tickers(force_refresh=False):
    """
    دریافت قیمت و حجم بازار Spot.
    خروجی همیشه دیکشنری با کلید نماد است.
    """
    now = time.time()
    cached = OKX_CACHE["tickers"]

    if (
        not force_refresh
        and cached["data"]
        and now - cached["time"] < CACHE_TTL
    ):
        return cached["data"]

    result = okx_request(
        "/api/v5/market/tickers",
        {"instType": "SPOT"}
    )

    if not result["success"]:
        record_application_error(
            "دریافت قیمت‌های بازار",
            result["error"]
        )
        return cached["data"] or {}

    tickers = {}

    for item in result["data"]:
        if not isinstance(item, dict):
            continue

        symbol = normalize_symbol(item.get("instId"))

        if not symbol or not symbol.endswith("-USDT"):
            continue

        last = safe_float(item.get("last"), 0)
        if last <= 0:
            continue

        volume_base = safe_float(item.get("vol24h"), 0)
        volume_quote = safe_float(item.get("volCcy24h"), 0)

        if volume_quote <= 0 and volume_base > 0:
            volume_quote = volume_base * last

        open_price = safe_float(item.get("open24h"), 0)
        high_price = safe_float(item.get("high24h"), 0)
        low_price = safe_float(item.get("low24h"), 0)

        change_24h = 0.0
        if open_price > 0:
            change_24h = (
                (last - open_price) / open_price
            ) * 100

        tickers[symbol] = {
            "symbol": symbol,
            "last": last,
            "price": last,
            "volume": volume_quote,
            "vol24h": volume_base,
            "volCcy24h": volume_quote,
            "change24h": change_24h,
            "high24h": high_price,
            "low24h": low_price,
            "open24h": open_price
        }

    if tickers:
        OKX_CACHE["tickers"] = {
            "time": now,
            "data": tickers
        }

    return tickers


def filter_market_symbols(
    instruments=None,
    tickers=None,
    min_volume=100000
):
    """
    تطبیق فهرست ابزارها با قیمت‌های بازار.
    این تابع مانع خطای صفر شدن نمادهای واجد شرایط می‌شود.
    """
    instruments = (
        instruments
        if isinstance(instruments, list)
        else get_spot_instruments()
    )

    tickers = (
        tickers
        if isinstance(tickers, dict)
        else get_market_tickers()
    )

    eligible = []
    diagnostics = {
        "received_instruments": len(instruments),
        "ticker_count": len(tickers),
        "valid_instruments": 0,
        "matched": 0,
        "valid_price": 0,
        "valid_volume": 0,
        "eligible": 0
    }

    if not instruments or not tickers:
        return eligible, diagnostics

    for instrument in instruments:
        if not isinstance(instrument, dict):
            continue

        symbol = normalize_symbol(
            instrument.get("instId")
        )

        if not symbol:
            continue

        diagnostics["valid_instruments"] += 1

        if symbol not in tickers:
            continue

        diagnostics["matched"] += 1
        market = tickers[symbol]

        price = safe_float(
            market.get("last", market.get("price")),
            0
        )

        if price <= 0:
            continue

        diagnostics["valid_price"] += 1

        volume = safe_float(
            market.get("volCcy24h", market.get("volume")),
            0
        )

        if volume < min_volume:
            continue

        diagnostics["valid_volume"] += 1

        eligible.append({
            "symbol": symbol,
            "price": price,
            "volume": volume,
            "change24h": safe_float(
                market.get("change24h"), 0
            ),
            "high24h": safe_float(
                market.get("high24h"), 0
            ),
            "low24h": safe_float(
                market.get("low24h"), 0
            )
        })

    eligible.sort(
        key=lambda x: x["volume"],
        reverse=True
    )

    diagnostics["eligible"] = len(eligible)

    return eligible, diagnostics


def get_symbol_market_data(symbol):
    """دریافت اطلاعات لحظه‌ای یک نماد."""
    symbol = normalize_symbol(symbol)

    if not symbol:
        return {
            "success": False,
            "symbol": "",
            "error": "نماد نامعتبر است."
        }

    tickers = get_market_tickers()
    market = tickers.get(symbol)

    if not isinstance(market, dict):
        return {
            "success": False,
            "symbol": symbol,
            "error": "اطلاعات این نماد در بازار OKX پیدا نشد."
        }

    return {
        "success": True,
        **market
    }


def convert_okx_candles(raw_candles):
    """تبدیل داده خام کندل OKX به DataFrame."""
    columns = [
        "timestamp",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "volume_currency",
        "volume_quote",
        "confirm"
    ]

    if not isinstance(raw_candles, list) or not raw_candles:
        return pd.DataFrame(columns=columns)

    rows = []

    for candle in raw_candles:
        if not isinstance(candle, (list, tuple)):
            continue

        if len(candle) < 6:
            continue

        try:
            rows.append({
                "timestamp": safe_int(candle[0]),
                "open": safe_float(candle[1]),
                "high": safe_float(candle[2]),
                "low": safe_float(candle[3]),
                "close": safe_float(candle[4]),
                "volume": safe_float(candle[5]),
                "volume_currency": safe_float(
                    candle[6] if len(candle) > 6 else 0
                ),
                "volume_quote": safe_float(
                    candle[7] if len(candle) > 7 else 0
                ),
                "confirm": safe_text(
                    candle[8] if len(candle) > 8 else ""
                )
            })
        except (ValueError, TypeError, IndexError):
            continue

    if not rows:
        return pd.DataFrame(columns=columns)

    df = pd.DataFrame(rows)

    df = df.drop_duplicates(
        subset=["timestamp"]
    )

    df = df.sort_values("timestamp").reset_index(drop=True)

    for column in [
        "open", "high", "low", "close",
        "volume", "volume_currency", "volume_quote"
    ]:
        df[column] = pd.to_numeric(
            df[column], errors="coerce"
        )

    df = df.dropna(
        subset=["open", "high", "low", "close"]
    )

    df = df[
        (df["open"] > 0)
        & (df["high"] > 0)
        & (df["low"] > 0)
        & (df["close"] > 0)
    ]

    return df.reset_index(drop=True)


def get_candles(
    symbol,
    timeframe="1H",
    limit=CANDLE_LIMIT,
    force_refresh=False
):
    """دریافت کندل‌های یک نماد از OKX."""
    symbol = normalize_symbol(symbol)

    timeframe_map = {
        "15m": "15m",
        "1H": "1H",
        "4H": "4H",
        "1D": "1D"
    }

    bar = timeframe_map.get(timeframe)

    if not symbol or not bar:
        return pd.DataFrame()

    limit = max(20, min(safe_int(limit, CANDLE_LIMIT), 300))

    cache_key = f"{symbol}_{bar}_{limit}"
    now = time.time()

    cached = OKX_CACHE["candles"].get(cache_key)

    if (
        not force_refresh
        and isinstance(cached, dict)
        and now - cached.get("time", 0) < CACHE_TTL
    ):
        return cached.get("data", pd.DataFrame()).copy()

    result = okx_request(
        "/api/v5/market/candles",
        {
            "instId": symbol,
            "bar": bar,
            "limit": str(limit)
        }
    )

    if not result["success"]:
        record_application_error(
            f"دریافت کندل {symbol} {bar}",
            result["error"]
        )

        if isinstance(cached, dict):
            return cached.get("data", pd.DataFrame()).copy()

        return pd.DataFrame()

    df = convert_okx_candles(result["data"])

    # تحلیل فقط روی کندل‌های بسته‌شده
    if not df.empty:
        df = df[df["confirm"] != "0"].reset_index(drop=True)

    if not df.empty:
        OKX_CACHE["candles"][cache_key] = {
            "time": now,
            "data": df.copy()
        }

        if len(OKX_CACHE["candles"]) > 100:
            oldest_key = min(
                OKX_CACHE["candles"],
                key=lambda key: OKX_CACHE["candles"][key]["time"]
            )
            OKX_CACHE["candles"].pop(oldest_key, None)

    return df


def check_okx_connection(force_refresh=True):
    """بررسی وضعیت اتصال به OKX."""
    result = okx_request(
        "/api/v5/public/time"
    )

    if result["success"] and result["data"]:
        st.session_state["connection_status"] = True

        return {
            "connected": True,
            "message": "اتصال به OKX برقرار است."
        }

    st.session_state["connection_status"] = False

    return {
        "connected": False,
        "message": result.get(
            "error",
            "اتصال به OKX برقرار نشد."
        )
    }


def get_market_diagnostics():
    """گزارش تشخیصی دریافت داده بازار."""
    instruments = get_spot_instruments()
    tickers = get_market_tickers()

    eligible, diagnostics = filter_market_symbols(
        instruments,
        tickers
    )

    return {
        "instruments": instruments,
        "tickers": tickers,
        "eligible_symbols": eligible,
        "statistics": diagnostics
    }


# پایان بخش ۲ از ۸

# ============================================================
# MUSTAFA AI V40
# PART 3 OF 8
# TECHNICAL INDICATORS / CANDLE PATTERNS / TREND ANALYSIS
# ============================================================

def calculate_sma(series, period=20):
    series = pd.to_numeric(series, errors="coerce")
    return series.rolling(
        window=period,
        min_periods=period
    ).mean()


def calculate_ema(series, period=20):
    series = pd.to_numeric(series, errors="coerce")
    return series.ewm(
        span=period,
        adjust=False,
        min_periods=period
    ).mean()


def calculate_rsi(series, period=14):
    series = pd.to_numeric(series, errors="coerce")
    delta = series.diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1 / period,
        adjust=False,
        min_periods=period
    ).mean()

    avg_loss = loss.ewm(
        alpha=1 / period,
        adjust=False,
        min_periods=period
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))

    rsi = rsi.where(avg_loss != 0, 100)
    rsi = rsi.where(avg_gain != 0, 0)

    both_zero = (avg_gain == 0) & (avg_loss == 0)
    rsi = rsi.where(~both_zero, 50)

    return rsi.clip(0, 100)


def calculate_macd(
    series,
    fast_period=12,
    slow_period=26,
    signal_period=9
):
    series = pd.to_numeric(series, errors="coerce")

    fast = calculate_ema(series, fast_period)
    slow = calculate_ema(series, slow_period)

    macd_line = fast - slow
    signal_line = calculate_ema(
        macd_line,
        signal_period
    )

    histogram = macd_line - signal_line

    return pd.DataFrame({
        "macd": macd_line,
        "signal": signal_line,
        "histogram": histogram
    })


def calculate_bollinger(series, period=20, deviation=2):
    series = pd.to_numeric(series, errors="coerce")

    middle = calculate_sma(series, period)
    std = series.rolling(
        period,
        min_periods=period
    ).std()

    upper = middle + deviation * std
    lower = middle - deviation * std

    width = (
        (upper - lower)
        / middle.replace(0, np.nan)
    ) * 100

    return pd.DataFrame({
        "bb_middle": middle,
        "bb_upper": upper,
        "bb_lower": lower,
        "bb_width": width
    })


def calculate_atr(df, period=14):
    if df is None or len(df) < period + 1:
        return pd.Series(dtype=float)

    high = pd.to_numeric(df["high"], errors="coerce")
    low = pd.to_numeric(df["low"], errors="coerce")
    close = pd.to_numeric(df["close"], errors="coerce")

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


def calculate_adx(df, period=14):
    if df is None or len(df) < period * 2:
        return pd.DataFrame(
            columns=["plus_di", "minus_di", "adx"]
        )

    high = pd.to_numeric(df["high"], errors="coerce")
    low = pd.to_numeric(df["low"], errors="coerce")
    close = pd.to_numeric(df["close"], errors="coerce")

    up_move = high.diff()
    down_move = -low.diff()

    plus_dm = up_move.where(
        (up_move > down_move) & (up_move > 0),
        0.0
    )

    minus_dm = down_move.where(
        (down_move > up_move) & (down_move > 0),
        0.0
    )

    previous_close = close.shift(1)

    tr = pd.concat(
        [
            high - low,
            (high - previous_close).abs(),
            (low - previous_close).abs()
        ],
        axis=1
    ).max(axis=1)

    atr = tr.ewm(
        alpha=1 / period,
        adjust=False,
        min_periods=period
    ).mean()

    plus_smoothed = plus_dm.ewm(
        alpha=1 / period,
        adjust=False,
        min_periods=period
    ).mean()

    minus_smoothed = minus_dm.ewm(
        alpha=1 / period,
        adjust=False,
        min_periods=period
    ).mean()

    plus_di = (
        100 * plus_smoothed / atr.replace(0, np.nan)
    )

    minus_di = (
        100 * minus_smoothed / atr.replace(0, np.nan)
    )

    denominator = (plus_di + minus_di).replace(0, np.nan)

    dx = (
        (plus_di - minus_di).abs()
        / denominator
    ) * 100

    adx = dx.ewm(
        alpha=1 / period,
        adjust=False,
        min_periods=period
    ).mean()

    return pd.DataFrame({
        "plus_di": plus_di,
        "minus_di": minus_di,
        "adx": adx
    })


def calculate_stochastic(df, period=14, smooth=3):
    if df is None or len(df) < period:
        return pd.DataFrame(
            columns=["stoch_k", "stoch_d"]
        )

    lowest = df["low"].rolling(period).min()
    highest = df["high"].rolling(period).max()

    denominator = (highest - lowest).replace(0, np.nan)

    k = (
        (df["close"] - lowest)
        / denominator
    ) * 100

    d = k.rolling(smooth).mean()

    return pd.DataFrame({
        "stoch_k": k,
        "stoch_d": d
    })


def add_technical_indicators(df):
    """افزودن اندیکاتورها به داده کندل."""
    if df is None or not isinstance(df, pd.DataFrame):
        return pd.DataFrame()

    if df.empty or len(df) < 35:
        return pd.DataFrame()

    data = df.copy()

    required = ["open", "high", "low", "close", "volume"]

    for column in required:
        if column not in data.columns:
            return pd.DataFrame()

        data[column] = pd.to_numeric(
            data[column],
            errors="coerce"
        )

    data = data.dropna(
        subset=["open", "high", "low", "close"]
    ).reset_index(drop=True)

    if len(data) < 35:
        return pd.DataFrame()

    data["sma20"] = calculate_sma(data["close"], 20)
    data["sma50"] = calculate_sma(data["close"], 50)
    data["ema9"] = calculate_ema(data["close"], 9)
    data["ema21"] = calculate_ema(data["close"], 21)
    data["ema50"] = calculate_ema(data["close"], 50)
    data["ema200"] = calculate_ema(data["close"], 200)

    data["rsi"] = calculate_rsi(data["close"], 14)

    macd = calculate_macd(data["close"])
    data["macd"] = macd["macd"]
    data["macd_signal"] = macd["signal"]
    data["macd_histogram"] = macd["histogram"]

    bollinger = calculate_bollinger(data["close"])
    data["bb_middle"] = bollinger["bb_middle"]
    data["bb_upper"] = bollinger["bb_upper"]
    data["bb_lower"] = bollinger["bb_lower"]
    data["bb_width"] = bollinger["bb_width"]

    data["atr"] = calculate_atr(data, 14)

    adx = calculate_adx(data, 14)
    data["plus_di"] = adx["plus_di"]
    data["minus_di"] = adx["minus_di"]
    data["adx"] = adx["adx"]

    stochastic = calculate_stochastic(data)
    data["stoch_k"] = stochastic["stoch_k"]
    data["stoch_d"] = stochastic["stoch_d"]

    data["volume_sma20"] = calculate_sma(
        data["volume"], 20
    )

    data["volume_ratio"] = (
        data["volume"]
        / data["volume_sma20"].replace(0, np.nan)
    )

    return data


def detect_candle_pattern(df):
    """تشخیص الگوهای مهم کندلی."""
    result = {
        "pattern": "نامشخص",
        "direction": "NEUTRAL",
        "strength": 0
    }

    if df is None or len(df) < 3:
        return result

    current = df.iloc[-1]
    previous = df.iloc[-2]

    open_price = safe_float(current.get("open"))
    close_price = safe_float(current.get("close"))
    high = safe_float(current.get("high"))
    low = safe_float(current.get("low"))

    prev_open = safe_float(previous.get("open"))
    prev_close = safe_float(previous.get("close"))

    candle_range = high - low

    if candle_range <= 0 or open_price <= 0:
        return result

    body = abs(close_price - open_price)
    upper_shadow = high - max(open_price, close_price)
    lower_shadow = min(open_price, close_price) - low

    bullish = close_price > open_price
    bearish = close_price < open_price

    previous_bullish = prev_close > prev_open
    previous_bearish = prev_close < prev_open

    if (
        bullish
        and previous_bearish
        and open_price <= prev_close
        and close_price >= prev_open
    ):
        return {
            "pattern": "پوشای صعودی",
            "direction": "LONG",
            "strength": 85
        }

    if (
        bearish
        and previous_bullish
        and open_price >= prev_close
        and close_price <= prev_open
    ):
        return {
            "pattern": "پوشای نزولی",
            "direction": "SHORT",
            "strength": 85
        }

    if (
        body / candle_range < 0.12
    ):
        return {
            "pattern": "دوجی",
            "direction": "NEUTRAL",
            "strength": 55
        }

    if (
        lower_shadow >= body * 2
        and upper_shadow <= body
        and lower_shadow / candle_range > 0.55
    ):
        return {
            "pattern": "چکش",
            "direction": "LONG",
            "strength": 70
        }

    if (
        upper_shadow >= body * 2
        and lower_shadow <= body
        and upper_shadow / candle_range > 0.55
    ):
        return {
            "pattern": "ستاره دنباله‌دار",
            "direction": "SHORT",
            "strength": 70
        }

    if bullish and body / candle_range > 0.75:
        return {
            "pattern": "ماروبوزو صعودی",
            "direction": "LONG",
            "strength": 65
        }

    if bearish and body / candle_range > 0.75:
        return {
            "pattern": "ماروبوزو نزولی",
            "direction": "SHORT",
            "strength": 65
        }

    return result


def detect_support_resistance(df, window=5):
    """شناسایی حمایت و مقاومت بر اساس نقاط چرخش."""
    result = {
        "supports": [],
        "resistances": [],
        "nearest_support": None,
        "nearest_resistance": None
    }

    if df is None or len(df) < window * 2 + 5:
        return result

    data = df.tail(150).reset_index(drop=True)

    highs = data["high"].astype(float).values
    lows = data["low"].astype(float).values
    close = safe_float(data["close"].iloc[-1])

    supports = []
    resistances = []

    for i in range(window, len(data) - window):
        local_highs = highs[i - window:i + window + 1]
        local_lows = lows[i - window:i + window + 1]

        if highs[i] >= np.max(local_highs):
            resistances.append(float(highs[i]))

        if lows[i] <= np.min(local_lows):
            supports.append(float(lows[i]))

    def cluster_levels(levels, tolerance=0.004):
        if not levels:
            return []

        levels = sorted(levels)
        clusters = []

        for level in levels:
            if not clusters:
                clusters.append([level])
                continue

            average = float(np.mean(clusters[-1]))

            if abs(level - average) / max(average, 1e-12) <= tolerance:
                clusters[-1].append(level)
            else:
                clusters.append([level])

        return [
            float(np.mean(cluster))
            for cluster in clusters
        ]

    supports = cluster_levels(supports)
    resistances = cluster_levels(resistances)

    supports = sorted(
        [x for x in supports if x < close],
        reverse=True
    )

    resistances = sorted(
        [x for x in resistances if x > close]
    )

    result["supports"] = supports[-5:]
    result["resistances"] = resistances[:5]

    if supports:
        result["nearest_support"] = supports[0]

    if resistances:
        result["nearest_resistance"] = resistances[0]

    return result


def analyze_trend(df):
    """تحلیل جهت و قدرت روند."""
    result = {
        "direction": "NEUTRAL",
        "strength": 0,
        "description": "روند مشخص نیست",
        "details": {}
    }

    if df is None or len(df) < 35:
        return result

    data = add_technical_indicators(df)

    if data.empty:
        return result

    last = data.iloc[-1]

    close = safe_float(last.get("close"))
    ema9 = safe_float(last.get("ema9"))
    ema21 = safe_float(last.get("ema21"))
    ema50 = safe_float(last.get("ema50"))
    rsi = safe_float(last.get("rsi"), 50)
    adx = safe_float(last.get("adx"))
    plus_di = safe_float(last.get("plus_di"))
    minus_di = safe_float(last.get("minus_di"))

    bullish_score = 0
    bearish_score = 0

    if close > ema21:
        bullish_score += 2
    else:
        bearish_score += 2

    if ema9 > ema21:
        bullish_score += 2
    else:
        bearish_score += 2

    if ema21 > ema50:
        bullish_score += 2
    else:
        bearish_score += 2

    if rsi > 55:
        bullish_score += 1
    elif rsi < 45:
        bearish_score += 1

    if plus_di > minus_di:
        bullish_score += 1
    elif minus_di > plus_di:
        bearish_score += 1

    if bullish_score > bearish_score:
        direction = "LONG"
        strength = bullish_score
        description = "روند صعودی"
    elif bearish_score > bullish_score:
        direction = "SHORT"
        strength = bearish_score
        description = "روند نزولی"
    else:
        direction = "NEUTRAL"
        strength = 0
        description = "روند خنثی"

    trend_power = (
        "قوی" if adx >= 25
        else "متوسط" if adx >= 18
        else "ضعیف"
    )

    result.update({
        "direction": direction,
        "strength": int(strength),
        "description": description,
        "details": {
            "close": close,
            "ema9": ema9,
            "ema21": ema21,
            "ema50": ema50,
            "rsi": rsi,
            "adx": adx,
            "trend_power": trend_power,
            "bullish_score": bullish_score,
            "bearish_score": bearish_score
        }
    })

    return result


def analyze_momentum(df):
    """تحلیل مومنتوم و شتاب قیمت."""
    result = {
        "direction": "NEUTRAL",
        "score": 0,
        "description": "شتاب خنثی",
        "details": {}
    }

    if df is None or len(df) < 35:
        return result

    data = add_technical_indicators(df)

    if data.empty:
        return result

    last = data.iloc[-1]
    previous = data.iloc[-2]

    rsi = safe_float(last.get("rsi"), 50)
    macd = safe_float(last.get("macd"))
    macd_signal = safe_float(last.get("macd_signal"))
    histogram = safe_float(last.get("macd_histogram"))
    previous_histogram = safe_float(
        previous.get("macd_histogram")
    )

    stoch_k = safe_float(last.get("stoch_k"), 50)
    stoch_d = safe_float(last.get("stoch_d"), 50)

    bullish = 0
    bearish = 0

    if rsi > 55:
        bullish += 2
    elif rsi < 45:
        bearish += 2

    if macd > macd_signal:
        bullish += 2
    elif macd < macd_signal:
        bearish += 2

    if histogram > previous_histogram:
        bullish += 1
    elif histogram < previous_histogram:
        bearish += 1

    if stoch_k > stoch_d:
        bullish += 1
    elif stoch_k < stoch_d:
        bearish += 1

    if bullish > bearish:
        direction = "LONG"
        score = bullish
        description = "شتاب صعودی"
    elif bearish > bullish:
        direction = "SHORT"
        score = bearish
        description = "شتاب نزولی"
    else:
        direction = "NEUTRAL"
        score = 0
        description = "شتاب خنثی"

    result.update({
        "direction": direction,
        "score": score,
        "description": description,
        "details": {
            "rsi": rsi,
            "macd": macd,
            "macd_signal": macd_signal,
            "macd_histogram": histogram,
            "stoch_k": stoch_k,
            "stoch_d": stoch_d
        }
    })

    return result


def analyze_volume(df):
    """بررسی حجم معاملات و افزایش غیرعادی حجم."""
    result = {
        "status": "NORMAL",
        "ratio": 1.0,
        "description": "حجم معاملات عادی"
    }

    if df is None or len(df) < 25:
        return result

    data = df.copy()

    current_volume = safe_float(
        data["volume"].iloc[-1]
    )

    average_volume = safe_float(
        data["volume"].tail(21).iloc[:-1].mean()
    )

    if average_volume <= 0:
        return result

    ratio = current_volume / average_volume

    if ratio >= 2.5:
        status = "VERY_HIGH"
        description = "افزایش بسیار زیاد حجم معاملات"
    elif ratio >= 1.5:
        status = "HIGH"
        description = "افزایش حجم معاملات"
    elif ratio <= 0.5:
        status = "LOW"
        description = "کاهش محسوس حجم معاملات"
    else:
        status = "NORMAL"
        description = "حجم معاملات عادی"

    return {
        "status": status,
        "candle_direction": (
            "LONG" if data["close"].iloc[-1] > data["open"].iloc[-1]
            else "SHORT"
        ),
        "ratio": round(ratio, 2),
        "description": description
    }


def calculate_volatility(df):
    """محاسبه نوسان بازار با استفاده از ATR."""
    result = {
        "atr": 0.0,
        "atr_percent": 0.0,
        "level": "نامشخص"
    }

    if df is None or len(df) < 20:
        return result

    atr_series = calculate_atr(df, 14)

    if atr_series.empty or pd.isna(atr_series.iloc[-1]):
        return result

    atr = safe_float(atr_series.iloc[-1])
    close = safe_float(df["close"].iloc[-1])

    if close <= 0:
        return result

    percent = (atr / close) * 100

    if percent >= 5:
        level = "بسیار زیاد"
    elif percent >= 2.5:
        level = "زیاد"
    elif percent >= 1:
        level = "متوسط"
    else:
        level = "کم"

    return {
        "atr": atr,
        "atr_percent": percent,
        "level": level
    }


# پایان بخش ۳ از ۸

# ============================================================
# MUSTAFA AI V40
# PART 4 OF 8
# MULTI-TIMEFRAME / SWING POINTS / TRENDLINES / BREAKOUTS
# ============================================================

def detect_swing_points(df, left=3, right=3):
    """تشخیص سقف‌ها و کف‌های محلی معتبر."""
    result = {
        "highs": [],
        "lows": []
    }

    if df is None or len(df) < left + right + 5:
        return result

    data = df.reset_index(drop=True)

    for i in range(left, len(data) - right):
        high = safe_float(data["high"].iloc[i])
        low = safe_float(data["low"].iloc[i])

        nearby_highs = data["high"].iloc[
            i - left:i + right + 1
        ].astype(float).values

        nearby_lows = data["low"].iloc[
            i - left:i + right + 1
        ].astype(float).values

        if high >= np.max(nearby_highs):
            result["highs"].append({
                "index": i,
                "price": high
            })

        if low <= np.min(nearby_lows):
            result["lows"].append({
                "index": i,
                "price": low
            })

    return result


def build_trendline(points, direction="support"):
    """ساخت خط روند با استفاده از دو نقطه چرخش."""
    if not isinstance(points, list) or len(points) < 2:
        return None

    selected = points[-8:]

    first = selected[-2]
    second = selected[-1]

    x1 = safe_float(first.get("index"))
    y1 = safe_float(first.get("price"))
    x2 = safe_float(second.get("index"))
    y2 = safe_float(second.get("price"))

    if x2 == x1:
        return None

    slope = (y2 - y1) / (x2 - x1)

    if direction == "support" and slope <= 0:
        return None

    if direction == "resistance" and slope >= 0:
        return None

    return {
        "x1": x1,
        "y1": y1,
        "x2": x2,
        "y2": y2,
        "slope": slope,
        "direction": direction
    }


def get_trendline_value(line, index):
    """محاسبه قیمت خط روند در یک نقطه."""
    if not isinstance(line, dict):
        return None

    x1 = safe_float(line.get("x1"))
    y1 = safe_float(line.get("y1"))
    slope = safe_float(line.get("slope"))

    return y1 + slope * (index - x1)


def is_valid_breakout(data, level, direction):
    """فیلتر شکست جعلی: فاصله از سطح، بدنه کندل و حجم."""
    last = data.iloc[-1]
    high, low = safe_float(last["high"]), safe_float(last["low"])
    body = safe_float(last["close"]) - safe_float(last["open"])
    if direction == "SHORT":
        body = -body

    previous = data.iloc[-21:-1]
    avg_range = safe_float((previous["high"] - previous["low"]).mean())
    avg_volume = safe_float(previous["volume"].mean())
    distance = abs(safe_float(last["close"]) - level)

    return (
        high > low
        and distance >= avg_range * 0.2
        and body / (high - low) >= 0.5
        and (avg_volume <= 0
             or safe_float(last["volume"]) >= avg_volume * 1.2)
    )


def analyze_trendlines(df):
    """تحلیل خطوط حمایت و مقاومت مورب."""
    result = {
        "support_line": None,
        "resistance_line": None,
        "support_value": None,
        "resistance_value": None,
        "breakout": "NONE",
        "description": "خط روند معتبر شناسایی نشد."
    }

    if df is None or len(df) < 25:
        return result

    data = df.reset_index(drop=True)
    swings = detect_swing_points(data)

    support_line = build_trendline(
        swings["lows"],
        "support"
    )

    resistance_line = build_trendline(
        swings["highs"],
        "resistance"
    )

    last_index = len(data) - 1
    previous_index = last_index - 1

    last_close = safe_float(data["close"].iloc[-1])
    previous_close = safe_float(data["close"].iloc[-2])

    support_value = get_trendline_value(
        support_line,
        last_index
    )

    resistance_value = get_trendline_value(
        resistance_line,
        last_index
    )

    previous_support = get_trendline_value(
        support_line,
        previous_index
    )

    previous_resistance = get_trendline_value(
        resistance_line,
        previous_index
    )

    breakout = "NONE"
    description = "شکست معتبری مشاهده نشد."

    if (
        resistance_value is not None
        and previous_resistance is not None
        and previous_close <= previous_resistance
        and last_close > resistance_value
        and is_valid_breakout(data, resistance_value, "LONG")
    ):
        breakout = "BULLISH"
        description = "شکست صعودی خط مقاومت مورب"

    elif (
        support_value is not None
        and previous_support is not None
        and previous_close >= previous_support
        and last_close < support_value
        and is_valid_breakout(data, support_value, "SHORT")
    ):
        breakout = "BEARISH"
        description = "شکست نزولی خط حمایت مورب"

    return {
        "support_line": support_line,
        "resistance_line": resistance_line,
        "support_value": support_value,
        "resistance_value": resistance_value,
        "breakout": breakout,
        "description": description,
        "swing_highs": swings["highs"][-8:],
        "swing_lows": swings["lows"][-8:]
    }


def detect_horizontal_breakout(df, lookback=20):
    """شناسایی شکست سقف یا کف محدوده اخیر."""
    result = {
        "direction": "NEUTRAL",
        "level": None,
        "description": "شکست محدوده‌ای شناسایی نشد."
    }

    if df is None or len(df) < lookback + 3:
        return result

    data = df.reset_index(drop=True)

    previous = data.iloc[-lookback - 1:-1]

    resistance = safe_float(previous["high"].max())
    support = safe_float(previous["low"].min())

    previous_close = safe_float(data["close"].iloc[-2])
    current_close = safe_float(data["close"].iloc[-1])

    if resistance <= 0 or support <= 0:
        return result

    if (
        previous_close <= resistance
        and current_close > resistance
        and is_valid_breakout(data, resistance, "LONG")
    ):
        return {
            "direction": "LONG",
            "level": resistance,
            "description": "شکست صعودی سقف محدوده اخیر"
        }

    if (
        previous_close >= support
        and current_close < support
        and is_valid_breakout(data, support, "SHORT")
    ):
        return {
            "direction": "SHORT",
            "level": support,
            "description": "شکست نزولی کف محدوده اخیر"
        }

    return result


def analyze_price_action(df):
    """تحلیل رفتار قیمت، شکست‌ها و ساختار بازار."""
    result = {
        "structure": "RANGE",
        "direction": "NEUTRAL",
        "breakout": "NONE",
        "support_resistance": {},
        "trendlines": {},
        "description": "بازار در حالت نوسانی یا نامشخص است."
    }

    if df is None or len(df) < 35:
        return result

    swings = detect_swing_points(df)

    highs = swings["highs"]
    lows = swings["lows"]

    structure = "RANGE"
    direction = "NEUTRAL"

    if len(highs) >= 2 and len(lows) >= 2:
        higher_high = (
            highs[-1]["price"] > highs[-2]["price"]
        )

        higher_low = (
            lows[-1]["price"] > lows[-2]["price"]
        )

        lower_high = (
            highs[-1]["price"] < highs[-2]["price"]
        )

        lower_low = (
            lows[-1]["price"] < lows[-2]["price"]
        )

        if higher_high and higher_low:
            structure = "BULLISH"
            direction = "LONG"

        elif lower_high and lower_low:
            structure = "BEARISH"
            direction = "SHORT"

    trendlines = analyze_trendlines(df)
    horizontal = detect_horizontal_breakout(df)
    levels = detect_support_resistance(df)

    breakout = "NONE"

    if trendlines["breakout"] == "BULLISH":
        breakout = "BULLISH"
    elif trendlines["breakout"] == "BEARISH":
        breakout = "BEARISH"
    elif horizontal["direction"] == "LONG":
        breakout = "BULLISH"
    elif horizontal["direction"] == "SHORT":
        breakout = "BEARISH"

    if breakout == "BULLISH":
        description = "نشانه شکست صعودی در ساختار قیمت"
    elif breakout == "BEARISH":
        description = "نشانه شکست نزولی در ساختار قیمت"
    elif structure == "BULLISH":
        description = "ساختار بازار صعودی است"
    elif structure == "BEARISH":
        description = "ساختار بازار نزولی است"
    else:
        description = "ساختار بازار خنثی یا نوسانی است"

    return {
        "structure": structure,
        "direction": direction,
        "breakout": breakout,
        "support_resistance": levels,
        "trendlines": trendlines,
        "horizontal_breakout": horizontal,
        "swing_points": swings,
        "description": description
    }


def analyze_multiple_timeframes(symbol):
    """
    تحلیل هم‌زمان تایم‌فریم‌های مختلف.
    وزن تایم‌فریم‌ها از تنظیمات بخش اول گرفته می‌شود.
    """
    result = {
        "symbol": normalize_symbol(symbol),
        "timeframes": {},
        "direction": "NEUTRAL",
        "score": 0.0,
        "confidence": "LOW",
        "agreement": 0.0,
        "successful_timeframes": 0,
        "description": "اطلاعات کافی برای تحلیل وجود ندارد."
    }

    symbol = normalize_symbol(symbol)

    if not symbol:
        return result

    weighted_score = 0.0
    total_weight = 0.0
    successful = 0

    long_weight = 0.0
    short_weight = 0.0

    for timeframe in SUPPORTED_TIMEFRAMES:
        try:
            candles = get_candles(
                symbol,
                timeframe,
                CANDLE_LIMIT
            )

            if candles.empty or len(candles) < 35:
                result["timeframes"][timeframe] = {
                    "success": False,
                    "direction": "NEUTRAL",
                    "score": 0,
                    "error": "داده کافی دریافت نشد."
                }
                continue

            indicators = add_technical_indicators(candles)

            if indicators.empty:
                continue

            trend = analyze_trend(candles)
            momentum = analyze_momentum(candles)
            price_action = analyze_price_action(candles)
            pattern = detect_candle_pattern(candles)
            volume = analyze_volume(candles)

            direction_score = 0

            if trend["direction"] == "LONG":
                direction_score += 2
            elif trend["direction"] == "SHORT":
                direction_score -= 2

            if momentum["direction"] == "LONG":
                direction_score += 2
            elif momentum["direction"] == "SHORT":
                direction_score -= 2

            if price_action["direction"] == "LONG":
                direction_score += 1
            elif price_action["direction"] == "SHORT":
                direction_score -= 1

            if pattern["direction"] == "LONG":
                direction_score += 1
            elif pattern["direction"] == "SHORT":
                direction_score -= 1

            if price_action["breakout"] == "BULLISH":
                direction_score += 2
            elif price_action["breakout"] == "BEARISH":
                direction_score -= 2

            max_score = 8
            normalized_score = (
                direction_score / max_score
            ) * 100

            direction = "NEUTRAL"

            if normalized_score >= 20:
                direction = "LONG"
            elif normalized_score <= -20:
                direction = "SHORT"

            weight = safe_float(
                TIMEFRAME_WEIGHTS.get(timeframe),
                0
            )

            weighted_score += normalized_score * weight
            total_weight += weight
            successful += 1

            if direction == "LONG":
                long_weight += weight
            elif direction == "SHORT":
                short_weight += weight

            result["timeframes"][timeframe] = {
                "success": True,
                "direction": direction,
                "score": round(normalized_score, 2),
                "weight": weight,
                "trend": trend,
                "momentum": momentum,
                "price_action": price_action,
                "pattern": pattern,
                "volume": volume,
                "last_price": safe_float(
                    candles["close"].iloc[-1]
                ),
                "rsi": safe_float(
                    indicators["rsi"].iloc[-1],
                    50
                )
            }

        except Exception as exc:
            record_application_error(
                f"تحلیل تایم‌فریم {timeframe} - {symbol}",
                exc
            )

            result["timeframes"][timeframe] = {
                "success": False,
                "direction": "NEUTRAL",
                "score": 0,
                "error": safe_text(exc)
            }

    if total_weight <= 0:
        return result

    final_score = weighted_score / total_weight

    if final_score >= 20:
        final_direction = "LONG"
    elif final_score <= -20:
        final_direction = "SHORT"
    else:
        final_direction = "NEUTRAL"

    agreement = 0.0

    if final_direction == "LONG":
        agreement = (
            long_weight / total_weight
        ) * 100
    elif final_direction == "SHORT":
        agreement = (
            short_weight / total_weight
        ) * 100

    absolute_score = abs(final_score)

    if absolute_score >= 65 and agreement >= 75:
        confidence = "HIGH"
    elif absolute_score >= 40 and agreement >= 50:
        confidence = "MEDIUM"
    else:
        confidence = "LOW"

    if final_direction == "LONG":
        description = "غلبه روند صعودی در تایم‌فریم‌های بررسی‌شده"
    elif final_direction == "SHORT":
        description = "غلبه روند نزولی در تایم‌فریم‌های بررسی‌شده"
    else:
        description = "تضاد یا نبود جهت مشخص بین تایم‌فریم‌ها"

    result.update({
        "direction": final_direction,
        "score": round(final_score, 2),
        "confidence": confidence,
        "agreement": round(agreement, 2),
        "successful_timeframes": successful,
        "description": description
    })

    return result


def get_market_structure_summary(symbol, timeframe="4H"):
    """خلاصه ساختار بازار برای استفاده در تحلیل اختصاصی."""
    symbol = normalize_symbol(symbol)

    candles = get_candles(
        symbol,
        timeframe,
        CANDLE_LIMIT
    )

    if candles.empty:
        return {
            "success": False,
            "error": "داده کندل در دسترس نیست."
        }

    trend = analyze_trend(candles)
    action = analyze_price_action(candles)
    levels = detect_support_resistance(candles)
    trendlines = analyze_trendlines(candles)

    return {
        "success": True,
        "symbol": symbol,
        "timeframe": timeframe,
        "trend": trend,
        "price_action": action,
        "levels": levels,
        "trendlines": trendlines,
        "last_price": safe_float(
            candles["close"].iloc[-1]
        )
    }


# پایان بخش ۴ از ۸

# ============================================================
# MUSTAFA AI V40
# PART 5 OF 8
# SIGNAL ENGINE / ENTRY / STOP LOSS / TAKE PROFITS / RISK
# ============================================================

def calculate_signal_score(mtf_analysis, market_analysis):
    """محاسبه امتیاز نهایی سیگنال از چند منبع تحلیلی."""

    result = {
        "direction": "NEUTRAL",
        "score": 0.0,
        "components": {},
        "reasons": [],
        "warnings": []
    }

    if not isinstance(mtf_analysis, dict):
        return result

    if not isinstance(market_analysis, dict):
        return result

    direction = mtf_analysis.get("direction", "NEUTRAL")

    if direction not in ("LONG", "SHORT"):
        result["warnings"].append(
            "جهت مشخصی در تایم‌فریم‌های مختلف وجود ندارد."
        )
        return result

    score = 0.0
    components = {}

    mtf_score = abs(
        safe_float(mtf_analysis.get("score"))
    )

    agreement = safe_float(
        mtf_analysis.get("agreement")
    )

    mtf_component = min(
        35,
        mtf_score * 0.35
    )

    agreement_component = min(
        15,
        agreement * 0.15
    )

    components["multi_timeframe"] = round(
        mtf_component, 2
    )

    components["timeframe_agreement"] = round(
        agreement_component, 2
    )

    score += mtf_component + agreement_component

    trend = market_analysis.get("trend", {})
    momentum = market_analysis.get("momentum", {})
    price_action = market_analysis.get("price_action", {})
    pattern = market_analysis.get("pattern", {})
    volume = market_analysis.get("volume", {})

    trend_direction = trend.get("direction", "NEUTRAL")
    momentum_direction = momentum.get("direction", "NEUTRAL")
    action_direction = price_action.get("direction", "NEUTRAL")
    breakout = price_action.get("breakout", "NONE")
    pattern_direction = pattern.get("direction", "NEUTRAL")

    if trend_direction == direction:
        components["trend"] = 12
        score += 12
        result["reasons"].append("روند تکنیکال هم‌جهت است.")
    else:
        components["trend"] = 0

    if momentum_direction == direction:
        components["momentum"] = 10
        score += 10
        result["reasons"].append("شتاب قیمت با جهت سیگنال هماهنگ است.")
    else:
        components["momentum"] = 0

    if action_direction == direction:
        components["market_structure"] = 8
        score += 8
        result["reasons"].append("ساختار بازار تأییدکننده است.")
    else:
        components["market_structure"] = 0

    expected_breakout = (
        "BULLISH" if direction == "LONG" else "BEARISH"
    )

    if breakout == expected_breakout:
        components["breakout"] = 8
        score += 8
        result["reasons"].append("شکست قیمت در جهت سیگنال مشاهده شده است.")
    else:
        components["breakout"] = 0

    if pattern_direction == direction:
        components["candle_pattern"] = 5
        score += 5
        result["reasons"].append("الگوی کندلی هم‌جهت شناسایی شد.")
    else:
        components["candle_pattern"] = 0

    volume_status = volume.get("status", "NORMAL")

    if (
        volume_status in ("HIGH", "VERY_HIGH")
        and volume.get("candle_direction") == direction
    ):
        components["volume_confirmation"] = 5
        score += 5
        result["reasons"].append("حجم معاملات افزایش یافته است.")
    else:
        components["volume_confirmation"] = 0

    score = min(100, max(0, score))

    if score < 55:
        result["warnings"].append(
            "قدرت سیگنال برای ورود کافی نیست."
        )

    if agreement < 50:
        result["warnings"].append(
            "توافق تایم‌فریم‌ها پایین است."
        )

    result.update({
        "direction": direction,
        "score": round(score, 2),
        "components": components
    })

    return result


def calculate_trade_levels(
    direction,
    entry,
    atr,
    support=None,
    resistance=None
):
    """محاسبه حد ضرر و سه حد سود با استفاده از ATR و سطوح قیمت."""

    result = {
        "success": False,
        "entry": entry,
        "stop_loss": None,
        "take_profit_1": None,
        "take_profit_2": None,
        "take_profit_3": None,
        "risk_distance": None,
        "risk_percent": None
    }

    entry = safe_float(entry)
    atr = safe_float(atr)

    if entry <= 0 or atr <= 0:
        return result

    direction = safe_text(direction).upper()

    if direction not in ("LONG", "SHORT"):
        return result

    risk_distance = max(
        atr * 1.5,
        entry * 0.005
    )

    support = safe_float(support, 0)
    resistance = safe_float(resistance, 0)

    if direction == "LONG":
        stop_loss = entry - risk_distance

        if support > 0 and support < entry:
            candidate_stop = support - atr * 0.15

            if candidate_stop < entry:
                stop_loss = min(
                    stop_loss,
                    candidate_stop
                )

        risk_distance = entry - stop_loss

        tp1 = entry + risk_distance * 1.5
        tp2 = entry + risk_distance * 2.5
        tp3 = entry + risk_distance * 3.5

        # مقاومت نزدیک، هدف اول را محدود می‌کند
        if resistance > entry:
            tp1 = max(entry, min(tp1, resistance - atr * 0.1))

    else:
        stop_loss = entry + risk_distance

        if resistance > entry:
            candidate_stop = resistance + atr * 0.15

            if candidate_stop > entry:
                stop_loss = max(
                    stop_loss,
                    candidate_stop
                )

        risk_distance = stop_loss - entry

        tp1 = entry - risk_distance * 1.5
        tp2 = entry - risk_distance * 2.5
        tp3 = entry - risk_distance * 3.5

        # حمایت نزدیک، هدف اول را محدود می‌کند
        if support > 0 and support < entry:
            tp1 = min(entry, max(tp1, support + atr * 0.1))

    if (
        risk_distance <= 0
        or stop_loss <= 0
        or tp1 <= 0
        or tp2 <= 0
        or tp3 <= 0
    ):
        return result

    result.update({
        "success": True,
        "entry": entry,
        "stop_loss": stop_loss,
        "take_profit_1": tp1,
        "take_profit_2": tp2,
        "take_profit_3": tp3,
        "risk_distance": risk_distance,
        "risk_percent": (
            risk_distance / entry
        ) * 100
    })

    return result


def calculate_position_size(
    capital,
    risk_percent,
    entry,
    stop_loss,
    leverage=1
):
    """
    محاسبه اندازه موقعیت با محدودیت سرمایه.
    مقدار ریسک بر اساس فاصله ورود تا حد ضرر محاسبه می‌شود.
    """

    result = {
        "success": False,
        "capital": 0,
        "risk_amount": 0,
        "quantity": 0,
        "position_value": 0,
        "margin_required": 0,
        "leverage": 1,
        "max_loss": 0
    }

    capital = safe_float(capital)
    risk_percent = safe_float(risk_percent)
    entry = safe_float(entry)
    stop_loss = safe_float(stop_loss)
    leverage = safe_float(leverage, 1)

    if (
        capital <= 0
        or risk_percent <= 0
        or entry <= 0
        or stop_loss <= 0
        or leverage <= 0
    ):
        return result

    distance = abs(entry - stop_loss)

    if distance <= 0:
        return result

    risk_amount = capital * (
        risk_percent / 100
    )

    quantity_by_risk = risk_amount / distance

    max_position_value = capital * leverage

    quantity_by_capital = (
        max_position_value / entry
    )

    quantity = min(
        quantity_by_risk,
        quantity_by_capital
    )

    if quantity <= 0:
        return result

    position_value = quantity * entry
    margin_required = position_value / leverage

    estimated_loss = quantity * distance

    return {
        "success": True,
        "capital": capital,
        "risk_amount": risk_amount,
        "quantity": quantity,
        "position_value": position_value,
        "margin_required": margin_required,
        "leverage": leverage,
        "max_loss": estimated_loss,
        "risk_percent_actual": (
            estimated_loss / capital
        ) * 100
    }


def calculate_reward_risk(entry, stop_loss, target, direction):
    """محاسبه نسبت سود به زیان."""
    entry = safe_float(entry)
    stop_loss = safe_float(stop_loss)
    target = safe_float(target)

    risk = abs(entry - stop_loss)

    if risk <= 0:
        return 0.0

    if direction == "LONG":
        reward = target - entry
    elif direction == "SHORT":
        reward = entry - target
    else:
        return 0.0

    if reward <= 0:
        return 0.0

    return round(reward / risk, 2)


def evaluate_trade_quality(
    signal_score,
    trade_levels,
    direction
):
    """بررسی کیفیت نهایی موقعیت پیشنهادی."""

    result = {
        "approved": False,
        "quality": "ضعیف",
        "reasons": []
    }

    score = safe_float(signal_score)

    if not isinstance(trade_levels, dict):
        result["reasons"].append("سطوح معاملاتی معتبر نیستند.")
        return result

    if not trade_levels.get("success"):
        result["reasons"].append("محاسبه حد ضرر و حد سود ناموفق بود.")
        return result

    entry = safe_float(trade_levels.get("entry"))
    stop = safe_float(trade_levels.get("stop_loss"))
    tp1 = safe_float(trade_levels.get("take_profit_1"))

    if direction == "LONG":
        valid_levels = stop < entry < tp1
    elif direction == "SHORT":
        valid_levels = tp1 < entry < stop
    else:
        valid_levels = False

    if not valid_levels:
        result["reasons"].append("ترتیب قیمت ورود، حد ضرر و حد سود نامعتبر است.")
        return result

    rr = calculate_reward_risk(
        entry,
        stop,
        tp1,
        direction
    )

    if rr < 1.0:
        result["reasons"].append(
            "سطح مخالف خیلی نزدیک است؛ سود هدف اول کمتر از ریسک است."
        )
        return result

    if score < 55:
        result["reasons"].append(
            "امتیاز سیگنال کمتر از حداقل مجاز است."
        )
        return result

    if score >= 80 and rr >= 1.5:
        quality = "بسیار خوب"
    elif score >= 65:
        quality = "خوب"
    else:
        quality = "متوسط"

    result.update({
        "approved": True,
        "quality": quality,
        "reward_risk": rr,
        "reasons": [
            "ساختار قیمت و سطوح معاملاتی معتبر هستند.",
            "نسبت سود به زیان قابل قبول است."
        ]
    })

    return result


def generate_trade_plan(
    symbol,
    direction,
    score,
    market_analysis,
    capital=None,
    risk_percent=None,
    leverage=None
):
    """ساخت برنامه معاملاتی کامل برای یک نماد."""

    capital = safe_float(
        capital,
        safe_float(
            st.session_state.get("capital"),
            DEFAULT_CAPITAL
        )
    )

    risk_percent = safe_float(
        risk_percent,
        safe_float(
            st.session_state.get("risk_percent"),
            DEFAULT_RISK_PERCENT
        )
    )

    leverage = safe_float(
        leverage,
        safe_float(
            st.session_state.get("leverage"),
            DEFAULT_LEVERAGE
        )
    )

    result = {
        "success": False,
        "symbol": normalize_symbol(symbol),
        "direction": direction,
        "score": score,
        "message": "برنامه معاملاتی قابل تولید نیست."
    }

    if direction not in ("LONG", "SHORT"):
        result["message"] = "جهت معاملاتی مشخص نیست."
        return result

    if not isinstance(market_analysis, dict):
        return result

    entry = safe_float(
        market_analysis.get("last_price")
    )

    atr = safe_float(
        market_analysis.get("atr")
    )

    levels_data = market_analysis.get(
        "support_resistance",
        {}
    )

    if not isinstance(levels_data, dict):
        levels_data = {}

    support = levels_data.get("nearest_support")
    resistance = levels_data.get("nearest_resistance")

    levels = calculate_trade_levels(
        direction,
        entry,
        atr,
        support,
        resistance
    )

    if not levels["success"]:
        result["message"] = "محاسبه سطوح ورود و خروج ناموفق بود."
        return result

    quality = evaluate_trade_quality(
        score,
        levels,
        direction
    )

    position = calculate_position_size(
        capital,
        risk_percent,
        entry,
        levels["stop_loss"],
        leverage
    )

    if not position["success"]:
        result["message"] = "محاسبه حجم موقعیت ناموفق بود."
        return result

    reward_risks = {
        "tp1": calculate_reward_risk(
            entry,
            levels["stop_loss"],
            levels["take_profit_1"],
            direction
        ),
        "tp2": calculate_reward_risk(
            entry,
            levels["stop_loss"],
            levels["take_profit_2"],
            direction
        ),
        "tp3": calculate_reward_risk(
            entry,
            levels["stop_loss"],
            levels["take_profit_3"],
            direction
        )
    }

    result.update({
        "success": True,
        "symbol": normalize_symbol(symbol),
        "direction": direction,
        "score": score,
        "entry": entry,
        "stop_loss": levels["stop_loss"],
        "take_profit_1": levels["take_profit_1"],
        "take_profit_2": levels["take_profit_2"],
        "take_profit_3": levels["take_profit_3"],
        "risk_percent": levels["risk_percent"],
        "reward_risk": reward_risks,
        "position": position,
        "quality": quality,
        "message": (
            "برنامه تحلیلی آماده است؛ "
            "پیش از ورود، شرایط بازار را دوباره بررسی کنید."
        )
    })

    return result


def format_price(value):
    """نمایش خوانای قیمت."""
    value = safe_float(value)

    if value <= 0:
        return "—"

    if value >= 1000:
        return f"{value:,.2f}"

    if value >= 1:
        return f"{value:.5f}".rstrip("0").rstrip(".")

    return f"{value:.8f}".rstrip("0").rstrip(".")


def format_percent(value):
    value = safe_float(value)
    return f"{value:.2f}%"


def format_usdt(value):
    value = safe_float(value)
    return f"{value:,.2f} USDT"


# پایان بخش ۵ از ۸

# ============================================================
# MUSTAFA AI V40
# PART 6 OF 8
# SMART MARKET SCANNER / SIGNALS / WAITING OPPORTUNITIES
# ============================================================

def prepare_market_analysis(symbol, candles=None):
    """آماده‌سازی داده‌های تحلیلی یک نماد."""

    symbol = normalize_symbol(symbol)

    if not symbol:
        return {
            "success": False,
            "error": "نماد نامعتبر است."
        }

    if candles is None:
        candles = get_candles(
            symbol,
            "4H",
            CANDLE_LIMIT
        )

    if candles is None or candles.empty:
        return {
            "success": False,
            "error": "داده کندل دریافت نشد."
        }

    if len(candles) < 35:
        return {
            "success": False,
            "error": "تعداد کندل‌ها کافی نیست."
        }

    indicators = add_technical_indicators(candles)

    if indicators.empty:
        return {
            "success": False,
            "error": "محاسبه اندیکاتورها ناموفق بود."
        }

    trend = analyze_trend(candles)
    momentum = analyze_momentum(candles)
    price_action = analyze_price_action(candles)
    pattern = detect_candle_pattern(candles)
    volume = analyze_volume(candles)
    volatility = calculate_volatility(candles)
    levels = detect_support_resistance(candles)

    last = indicators.iloc[-1]

    return {
        "success": True,
        "symbol": symbol,
        "last_price": safe_float(last.get("close")),
        "atr": safe_float(last.get("atr")),
        "rsi": safe_float(last.get("rsi"), 50),
        "trend": trend,
        "momentum": momentum,
        "price_action": price_action,
        "pattern": pattern,
        "volume": volume,
        "volatility": volatility,
        "support_resistance": levels,
        "indicators": {
            "ema9": safe_float(last.get("ema9")),
            "ema21": safe_float(last.get("ema21")),
            "ema50": safe_float(last.get("ema50")),
            "sma20": safe_float(last.get("sma20")),
            "macd": safe_float(last.get("macd")),
            "macd_signal": safe_float(last.get("macd_signal")),
            "adx": safe_float(last.get("adx")),
            "stoch_k": safe_float(last.get("stoch_k")),
            "volume_ratio": safe_float(last.get("volume_ratio"), 1)
        }
    }


def analyze_single_symbol(symbol):
    """تحلیل کامل یک نماد با ترکیب چند تایم‌فریم."""

    symbol = normalize_symbol(symbol)

    result = {
        "symbol": symbol,
        "success": False,
        "direction": "NEUTRAL",
        "score": 0,
        "status": "ERROR",
        "message": "تحلیل انجام نشد."
    }

    if not symbol or not is_valid_spot_symbol(symbol):
        result["message"] = "نماد معتبر بازار Spot نیست."
        return result

    try:
        market_data = get_symbol_market_data(symbol)

        if not market_data.get("success"):
            result["message"] = market_data.get(
                "error",
                "اطلاعات بازار در دسترس نیست."
            )
            return result

        mtf = analyze_multiple_timeframes(symbol)

        if mtf.get("successful_timeframes", 0) < 2:
            result["message"] = (
                "برای تحلیل چندتایم‌فریمی داده کافی دریافت نشد."
            )
            return result

        market_analysis = prepare_market_analysis(symbol)

        if not market_analysis.get("success"):
            result["message"] = market_analysis.get("error")
            return result

        # ورود بر اساس قیمت لحظه‌ای، نه بسته‌شدن کندل قبلی
        live_price = safe_float(market_data.get("last"))
        if live_price > 0:
            market_analysis["last_price"] = live_price

        signal = calculate_signal_score(
            mtf,
            market_analysis
        )

        direction = signal.get("direction", "NEUTRAL")
        score = safe_float(signal.get("score"))

        trade_plan = None

        if direction in ("LONG", "SHORT"):
            trade_plan = generate_trade_plan(
                symbol,
                direction,
                score,
                market_analysis
            )

        minimum_score = safe_float(
            st.session_state.get(
                "min_score",
                DEFAULT_MIN_SCORE
            ),
            DEFAULT_MIN_SCORE
        )

        if direction == "NEUTRAL":
            status = "WAITING"
            message = "جهت بازار هنوز مشخص نیست."

        elif score < minimum_score:
            status = "WAITING"
            message = "امتیاز سیگنال پایین‌تر از حداقل تعیین‌شده است."

        elif not trade_plan or not trade_plan.get("success"):
            status = "WAITING"
            message = "شرایط ورود و مدیریت ریسک کامل نیست."

        elif not trade_plan.get("quality", {}).get("approved"):
            status = "WAITING"
            message = "کیفیت موقعیت معاملاتی تأیید نشد."

        else:
            status = "SIGNAL"
            message = "فرصت تحلیلی مطابق معیارهای برنامه شناسایی شد."

        result.update({
            "success": True,
            "status": status,
            "symbol": symbol,
            "direction": direction,
            "score": round(score, 2),
            "message": message,
            "market_data": market_data,
            "market_analysis": market_analysis,
            "mtf_analysis": mtf,
            "signal": signal,
            "trade_plan": trade_plan,
            "analysis_time": current_datetime()
        })

        return result

    except Exception as exc:
        record_application_error(
            f"تحلیل نماد {symbol}",
            traceback.format_exc()
        )

        result["message"] = safe_text(exc)
        return result


def get_scan_symbols(scan_mode="limited", scan_limit=None):
    """ساخت فهرست نمادهای قابل اسکن."""

    instruments = get_spot_instruments()
    tickers = get_market_tickers()

    if not instruments or not tickers:
        return [], {
            "received_instruments": len(instruments),
            "ticker_count": len(tickers),
            "eligible": 0
        }

    eligible, diagnostics = filter_market_symbols(
        instruments,
        tickers
    )

    scan_mode = safe_text(scan_mode).lower()

    if scan_mode in ("limited", "محدود"):
        limit = safe_int(
            scan_limit,
            DEFAULT_SCAN_LIMIT
        )
        limit = max(1, min(limit, MAX_SCAN_LIMIT))
        eligible = eligible[:limit]

    return eligible, diagnostics


def calculate_scan_statistics(results, diagnostics=None):
    """آمار نهایی اسکن بازار."""

    results = safe_list(results)
    diagnostics = (
        diagnostics
        if isinstance(diagnostics, dict)
        else {}
    )

    successful = [
        item for item in results
        if isinstance(item, dict) and item.get("success")
    ]

    long_signals = [
        item for item in successful
        if item.get("status") == "SIGNAL"
        and item.get("direction") == "LONG"
    ]

    short_signals = [
        item for item in successful
        if item.get("status") == "SIGNAL"
        and item.get("direction") == "SHORT"
    ]

    waiting = [
        item for item in successful
        if item.get("status") == "WAITING"
    ]

    errors = [
        item for item in results
        if isinstance(item, dict) and not item.get("success")
    ]

    return {
        "received_instruments": diagnostics.get(
            "received_instruments", 0
        ),
        "ticker_count": diagnostics.get(
            "ticker_count", 0
        ),
        "eligible_symbols": diagnostics.get(
            "eligible", 0
        ),
        "analyzed": len(results),
        "successful": len(successful),
        "errors": len(errors),
        "long_signals": len(long_signals),
        "short_signals": len(short_signals),
        "waiting": len(waiting),
        "completed_at": current_datetime()
    }


def run_market_scan(
    scan_mode="limited",
    scan_limit=None,
    progress_callback=None,
    stop_check=None
):
    """اجرای اسکن بازار Spot با گزارش پیشرفت."""

    scan_mode = safe_text(scan_mode).lower()

    if scan_mode not in ("limited", "full", "محدود", "کامل"):
        scan_mode = "limited"

    symbols, diagnostics = get_scan_symbols(
        scan_mode,
        scan_limit
    )

    results = []

    if not symbols:
        statistics = calculate_scan_statistics(
            results,
            diagnostics
        )

        statistics["message"] = (
            "نماد واجد شرایطی پیدا نشد. "
            "اتصال، قیمت‌ها و تطبیق نمادها را بررسی کنید."
        )

        return {
            "success": False,
            "results": results,
            "statistics": statistics,
            "diagnostics": diagnostics
        }

    total = len(symbols)

    for index, market_item in enumerate(symbols):
        if callable(stop_check):
            try:
                if stop_check():
                    break
            except Exception:
                pass

        symbol = market_item.get("symbol")

        try:
            analysis = analyze_single_symbol(symbol)
            results.append(analysis)

        except Exception as exc:
            record_application_error(
                f"اسکن {symbol}",
                traceback.format_exc()
            )

            results.append({
                "symbol": symbol,
                "success": False,
                "status": "ERROR",
                "direction": "NEUTRAL",
                "score": 0,
                "message": safe_text(exc)
            })

        if callable(progress_callback):
            try:
                progress_callback(
                    index + 1,
                    total,
                    symbol
                )
            except Exception:
                pass

        # جلوگیری از ارسال درخواست‌های بیش از حد به OKX
        time.sleep(0.08)

    statistics = calculate_scan_statistics(
        results,
        diagnostics
    )

    statistics["message"] = (
        "اسکن با موفقیت به پایان رسید."
        if statistics["successful"] > 0
        else "اسکن پایان یافت اما تحلیل موفقی ثبت نشد."
    )

    return {
        "success": True,
        "results": results,
        "statistics": statistics,
        "diagnostics": diagnostics
    }


def separate_scan_results(results):
    """تفکیک سیگنال‌ها و فرصت‌های انتظار."""

    results = safe_list(results)

    long_signals = []
    short_signals = []
    waiting = []
    errors = []

    for item in results:
        if not isinstance(item, dict):
            continue

        if not item.get("success"):
            errors.append(item)
            continue

        if item.get("status") == "WAITING":
            waiting.append(item)

        elif (
            item.get("status") == "SIGNAL"
            and item.get("direction") == "LONG"
        ):
            long_signals.append(item)

        elif (
            item.get("status") == "SIGNAL"
            and item.get("direction") == "SHORT"
        ):
            short_signals.append(item)

    long_signals.sort(
        key=lambda x: safe_float(x.get("score")),
        reverse=True
    )

    short_signals.sort(
        key=lambda x: safe_float(x.get("score")),
        reverse=True
    )

    waiting.sort(
        key=lambda x: safe_float(x.get("score")),
        reverse=True
    )

    return {
        "long": long_signals,
        "short": short_signals,
        "waiting": waiting,
        "errors": errors
    }


def get_top_market_opportunities(results, limit=10):
    """انتخاب بهترین فرصت‌های بازار."""

    separated = separate_scan_results(results)

    opportunities = (
        separated["long"]
        + separated["short"]
    )

    opportunities.sort(
        key=lambda x: safe_float(x.get("score")),
        reverse=True
    )

    return opportunities[:max(1, safe_int(limit, 10))]


def get_waiting_opportunities(results, limit=30):
    """استخراج فرصت‌های در انتظار."""

    separated = separate_scan_results(results)

    return separated["waiting"][
        :max(1, safe_int(limit, 30))
    ]


def refresh_scan_session(scan_result):
    """ذخیره نتیجه اسکن در نشست برنامه."""

    if not isinstance(scan_result, dict):
        return False

    results = safe_list(scan_result.get("results"))

    st.session_state["scan_results"] = results

    st.session_state["scan_statistics"] = safe_dict(
        scan_result.get("statistics")
    )

    st.session_state["last_scan_result"] = scan_result
    st.session_state["last_scan_time"] = current_datetime()
    st.session_state["scan_running"] = False

    return True


def run_and_save_market_scan(
    scan_mode=None,
    scan_limit=None,
    progress_callback=None
):
    """اجرای اسکن و ذخیره مستقیم نتایج."""

    if scan_mode is None:
        scan_mode = st.session_state.get(
            "scan_mode",
            "limited"
        )

    if scan_limit is None:
        scan_limit = st.session_state.get(
            "scan_limit",
            DEFAULT_SCAN_LIMIT
        )

    st.session_state["scan_running"] = True

    try:
        result = run_market_scan(
            scan_mode=scan_mode,
            scan_limit=scan_limit,
            progress_callback=progress_callback
        )

        refresh_scan_session(result)

        return result

    except Exception as exc:
        record_application_error(
            "اجرای اسکن بازار",
            traceback.format_exc()
        )

        st.session_state["scan_running"] = False

        return {
            "success": False,
            "results": [],
            "statistics": {},
            "error": safe_text(exc)
        }


def analyze_selected_symbol(symbol):
    """تحلیل دستی نماد انتخاب‌شده."""

    symbol = normalize_symbol(symbol)

    if not symbol:
        return {
            "success": False,
            "message": "لطفاً نماد معتبر وارد کنید."
        }

    result = analyze_single_symbol(symbol)

    st.session_state["selected_symbol"] = symbol
    st.session_state["manual_analysis_result"] = result

    return result


def get_signal_summary(result):
    """ساخت خلاصه قابل نمایش برای هر سیگنال."""

    if not isinstance(result, dict):
        return {}

    plan = result.get("trade_plan") or {}

    if not isinstance(plan, dict):
        plan = {}

    return {
        "symbol": result.get("symbol", "—"),
        "direction": result.get("direction", "NEUTRAL"),
        "score": safe_float(result.get("score")),
        "status": result.get("status", "UNKNOWN"),
        "entry": plan.get("entry"),
        "stop_loss": plan.get("stop_loss"),
        "tp1": plan.get("take_profit_1"),
        "tp2": plan.get("take_profit_2"),
        "tp3": plan.get("take_profit_3"),
        "message": result.get("message", "")
    }


# پایان بخش ۶ از ۸

# ============================================================
# MUSTAFA AI V40
# PART 7 OF 8
# RTL UI / DASHBOARD / NAVIGATION / SETTINGS / MOBILE DESIGN
# ============================================================

def inject_application_css():
    """طراحی واکنش‌گرا و راست‌چین برنامه."""

    st.markdown("""
    <style>
    /* ---------- GLOBAL RTL ---------- */

    html, body, [data-testid="stAppViewContainer"],
    [data-testid="stMain"], .main,
    .block-container {
        direction: rtl !important;
        text-align: right !important;
    }

    [data-testid="stSidebar"] {
        display: none !important;
    }

    [data-testid="stHeader"] {
        background: transparent !important;
    }

    .block-container {
        max-width: 1500px !important;
        padding-top: 1.2rem !important;
        padding-bottom: 3rem !important;
        padding-left: 1.2rem !important;
        padding-right: 1.2rem !important;
    }

    [data-testid="stVerticalBlock"],
    [data-testid="stHorizontalBlock"] {
        direction: rtl !important;
    }

    p, label, h1, h2, h3, h4, h5,
    li, span, div {
        text-align: right;
    }

    input, textarea, select {
        direction: rtl !important;
        text-align: right !important;
    }

    button {
        direction: rtl !important;
    }

    /* ---------- BRAND ---------- */

    .brand-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 12px;
        padding: 18px 20px;
        margin-bottom: 15px;
        border: 1px solid rgba(120,130,150,.25);
        border-radius: 18px;
        background: linear-gradient(
            120deg,
            rgba(30,90,120,.18),
            rgba(80,60,130,.12)
        );
    }

    .brand-title {
        font-size: 25px;
        font-weight: 900;
        letter-spacing: .5px;
        margin: 0;
    }

    .brand-subtitle {
        font-size: 12px;
        opacity: .7;
        margin-top: 5px;
    }

    .brand-version {
        font-size: 12px;
        padding: 7px 12px;
        border-radius: 30px;
        background: rgba(100,130,180,.15);
        border: 1px solid rgba(120,140,180,.3);
    }

    /* ---------- NAVIGATION ---------- */

    .section-heading {
        font-size: 19px;
        font-weight: 800;
        margin: 18px 0 12px 0;
    }

    .nav-caption {
        font-size: 12px;
        opacity: .65;
        margin-bottom: 8px;
    }

    div.stButton > button {
        border-radius: 12px !important;
        min-height: 42px;
        font-weight: 650;
        transition: .2s ease;
    }

    div.stButton > button:hover {
        border-color: #3996d2 !important;
        transform: translateY(-1px);
    }

    /* ---------- CARDS ---------- */

    .metric-card {
        border: 1px solid rgba(120,130,150,.25);
        border-radius: 14px;
        padding: 15px;
        min-height: 90px;
        background: rgba(120,130,150,.06);
        margin-bottom: 8px;
    }

    .metric-label {
        font-size: 12px;
        opacity: .7;
        margin-bottom: 8px;
    }

    .metric-value {
        font-size: 23px;
        font-weight: 850;
        direction: ltr;
        text-align: right;
    }

    .signal-card {
        border: 1px solid rgba(120,130,150,.25);
        border-radius: 15px;
        padding: 15px;
        margin-bottom: 12px;
        background: rgba(120,130,150,.05);
    }

    .signal-symbol {
        font-size: 18px;
        font-weight: 850;
        direction: ltr;
        text-align: right;
    }

    .signal-score {
        font-size: 24px;
        font-weight: 900;
        direction: ltr;
    }

    .positive-text {
        color: #16a36a;
        font-weight: 800;
    }

    .negative-text {
        color: #dc5555;
        font-weight: 800;
    }

    .neutral-text {
        color: #d29b36;
        font-weight: 800;
    }

    .status-line {
        padding: 12px;
        border-radius: 12px;
        background: rgba(120,130,150,.08);
        border: 1px solid rgba(120,130,150,.2);
        margin: 8px 0;
        font-size: 13px;
    }

    .small-muted {
        font-size: 11px;
        opacity: .65;
    }

    /* ---------- TABLE ---------- */

    [data-testid="stDataFrame"] {
        direction: rtl !important;
    }

    /* ---------- MOBILE ---------- */

    @media (max-width: 700px) {
        .block-container {
            padding: .6rem !important;
        }

        .brand-header {
            padding: 13px;
        }

        .brand-title {
            font-size: 20px;
        }

        .metric-card {
            padding: 11px;
            min-height: 75px;
        }

        .metric-value {
            font-size: 18px;
        }

        div.stButton > button {
            min-height: 46px;
            font-size: 12px;
        }
    }
    </style>
    """, unsafe_allow_html=True)


def render_brand_header():
    """نمایش نام و نسخه برنامه."""

    st.markdown(f"""
    <div class="brand-header">
        <div>
            <div class="brand-title">🤖 MUSTAFA AI</div>
            <div class="brand-subtitle">
                سیستم هوشمند تحلیل و پایش بازار رمزارز
            </div>
        </div>
        <div class="brand-version">
            Market Intelligence System | {APP_VERSION}
        </div>
    </div>
    """, unsafe_allow_html=True)


def navigate_to(page):
    """تغییر صفحه انتخاب‌شده."""

    valid_pages = [
        "dashboard",
        "scanner",
        "long",
        "short",
        "waiting",
        "manual"
    ]

    if page in valid_pages:
        st.session_state["selected_page"] = page
        st.session_state["settings_open"] = False


def render_navigation():
    """منوی اصلی آیکونی برنامه."""

    st.markdown(
        '<div class="nav-caption">منوی اصلی برنامه</div>',
        unsafe_allow_html=True
    )

    pages = [
        ("dashboard", "🏠 داشبورد"),
        ("scanner", "🔎 اسکن بازار"),
        ("long", "🟢 سیگنال LONG"),
        ("short", "🔴 سیگنال SHORT"),
        ("waiting", "⏳ فرصت‌های انتظار"),
        ("manual", "📊 تحلیل اختصاصی")
    ]

    columns = st.columns(6)

    current_page = st.session_state.get(
        "selected_page",
        "dashboard"
    )

    for index, (page, label) in enumerate(pages):
        with columns[index]:
            button_type = (
                "primary" if current_page == page else "secondary"
            )

            if st.button(
                label,
                key=f"nav_{page}",
                use_container_width=True,
                type=button_type
            ):
                navigate_to(page)
                st.rerun()

    st.markdown("---")


def render_settings():
    """تنظیمات بازشونده با دکمه چرخ‌دنده."""

    col1, col2 = st.columns([5, 1])

    with col1:
        st.markdown(
            '<div class="section-heading">⚙️ تنظیمات برنامه</div>',
            unsafe_allow_html=True
        )

    with col2:
        if st.button(
            "⚙️",
            key="settings_toggle",
            use_container_width=True
        ):
            st.session_state["settings_open"] = (
                not st.session_state.get("settings_open", False)
            )
            st.rerun()

    if not st.session_state.get("settings_open", False):
        return

    with st.container(border=True):
        st.markdown("#### تنظیمات اسکن")

        scan_mode = st.radio(
            "محدوده اسکن",
            options=["limited", "full"],
            format_func=lambda x: (
                "اسکن محدود" if x == "limited" else "اسکن کامل"
            ),
            horizontal=True,
            index=(
                0 if st.session_state.get("scan_mode") == "limited"
                else 1
            )
        )

        st.session_state["scan_mode"] = scan_mode

        scan_limit = st.number_input(
            "تعداد نماد در اسکن محدود",
            min_value=10,
            max_value=MAX_SCAN_LIMIT,
            value=int(
                st.session_state.get(
                    "scan_limit",
                    DEFAULT_SCAN_LIMIT
                )
            ),
            step=10
        )

        st.session_state["scan_limit"] = int(scan_limit)

        minimum_score = st.slider(
            "حداقل امتیاز سیگنال",
            min_value=40,
            max_value=95,
            value=int(
                st.session_state.get(
                    "min_score",
                    DEFAULT_MIN_SCORE
                )
            ),
            step=5
        )

        st.session_state["min_score"] = minimum_score

        st.markdown("---")
        st.markdown("#### مدیریت سرمایه")

        capital = st.number_input(
            "سرمایه معاملاتی (USDT)",
            min_value=1.0,
            max_value=1000000.0,
            value=float(
                st.session_state.get(
                    "capital",
                    DEFAULT_CAPITAL
                )
            ),
            step=10.0
        )

        risk = st.slider(
            "ریسک هر معامله (%)",
            min_value=0.25,
            max_value=5.0,
            value=float(
                st.session_state.get(
                    "risk_percent",
                    DEFAULT_RISK_PERCENT
                )
            ),
            step=0.25
        )

        leverage = st.selectbox(
            "اهرم تحلیلی",
            options=[1, 2, 3, 5, 10, 15, 20],
            index=(
                [1, 2, 3, 5, 10, 15, 20].index(
                    safe_int(
                        st.session_state.get(
                            "leverage",
                            DEFAULT_LEVERAGE
                        ),
                        DEFAULT_LEVERAGE
                    )
                )
                if safe_int(
                    st.session_state.get(
                        "leverage",
                        DEFAULT_LEVERAGE
                    ),
                    DEFAULT_LEVERAGE
                ) in [1, 2, 3, 5, 10, 15, 20]
                else 3
            )
        )

        st.session_state["capital"] = capital
        st.session_state["risk_percent"] = risk
        st.session_state["leverage"] = leverage

        st.caption(
            "تغییر اهرم فقط در محاسبات تحلیلی اثر دارد؛ "
            "برنامه سفارش واقعی ثبت نمی‌کند."
        )

        if st.button(
            "💾 ذخیره تنظیمات",
            use_container_width=True
        ):
            st.success("تنظیمات در نشست فعلی ذخیره شد.")


def render_metric_card(label, value, icon="📊"):
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">{icon} {label}</div>
        <div class="metric-value">{value}</div>
    </div>
    """, unsafe_allow_html=True)


def render_connection_status():
    """نمایش وضعیت اتصال به OKX."""

    connected = st.session_state.get(
        "connection_status",
        False
    )

    if connected:
        st.markdown(
            '<div class="status-line positive-text">'
            '🟢 اتصال به بازار OKX برقرار است'
            '</div>',
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            '<div class="status-line negative-text">'
            '🔴 وضعیت اتصال هنوز بررسی نشده است'
            '</div>',
            unsafe_allow_html=True
        )


def render_monitoring_control():
    """کلید روشن و خاموش پایش بازار."""

    col1, col2 = st.columns([3, 2])

    with col1:
        monitoring = st.toggle(
            "روشن / خاموش کردن پایش بازار",
            value=bool(
                st.session_state.get(
                    "monitoring_enabled",
                    False
                )
            ),
            key="monitoring_toggle"
        )

        st.session_state["monitoring_enabled"] = monitoring

    with col2:
        if monitoring:
            st.success("پایش فعال است")
        else:
            st.info("پایش غیرفعال است")


def render_scan_statistics():
    """نمایش آمار آخرین اسکن."""

    stats = safe_dict(
        st.session_state.get("scan_statistics")
    )

    if not stats:
        st.info("هنوز اسکن موفقی ثبت نشده است.")
        return

    columns = st.columns(4)

    values = [
        ("نماد واجد شرایط", stats.get("eligible_symbols", 0), "🪙"),
        ("تحلیل‌شده", stats.get("analyzed", 0), "🔎"),
        ("سیگنال LONG", stats.get("long_signals", 0), "🟢"),
        ("سیگنال SHORT", stats.get("short_signals", 0), "🔴")
    ]

    for column, item in zip(columns, values):
        with column:
            render_metric_card(
                item[0],
                item[1],
                item[2]
            )

    columns2 = st.columns(3)

    extra = [
        ("فرصت انتظار", stats.get("waiting", 0), "⏳"),
        ("خطاها", stats.get("errors", 0), "⚠️"),
        ("موفق", stats.get("successful", 0), "✅")
    ]

    for column, item in zip(columns2, extra):
        with column:
            render_metric_card(
                item[0],
                item[1],
                item[2]
            )


def render_trade_plan(plan):
    """نمایش ورود و خروج پیشنهادی."""

    if not isinstance(plan, dict) or not plan.get("success"):
        st.warning("برنامه معاملاتی معتبر در دسترس نیست.")
        return

    st.markdown("#### 🎯 برنامه معاملاتی")

    check = plan.get("quality", {})
    if not check.get("approved"):
        st.warning(
            "این موقعیت تأیید نشده است؛ وارد نشوید. "
            + " ".join(check.get("reasons", []))
        )

    direction = plan.get("direction")

    if direction == "LONG":
        st.success("جهت پیشنهادی: LONG")
    else:
        st.error("جهت پیشنهادی: SHORT")

    columns = st.columns(2)

    with columns[0]:
        render_metric_card(
            "نقطه ورود",
            format_price(plan.get("entry")),
            "🎯"
        )

        render_metric_card(
            "حد ضرر",
            format_price(plan.get("stop_loss")),
            "🛑"
        )

    with columns[1]:
        render_metric_card(
            "حد سود اول",
            format_price(plan.get("take_profit_1")),
            "🥇"
        )

        render_metric_card(
            "حد سود دوم",
            format_price(plan.get("take_profit_2")),
            "🥈"
        )

    render_metric_card(
        "حد سود سوم",
        format_price(plan.get("take_profit_3")),
        "🥉"
    )

    position = plan.get("position", {})

    if isinstance(position, dict) and position.get("success"):
        st.markdown("#### 💰 مدیریت سرمایه")

        columns = st.columns(3)

        with columns[0]:
            render_metric_card(
                "حجم موقعیت",
                f"{position['position_value']:.2f} USDT",
                "📦"
            )

        with columns[1]:
            render_metric_card(
                "مارجین موردنیاز",
                f"{position['margin_required']:.2f} USDT",
                "💵"
            )

        with columns[2]:
            render_metric_card(
                "زیان احتمالی",
                f"{position['max_loss']:.2f} USDT",
                "⚠️"
            )

    quality = plan.get("quality", {})

    if isinstance(quality, dict):
        st.caption(
            f"کیفیت موقعیت: {quality.get('quality', 'نامشخص')}"
        )


def render_signal_item(item):
    """نمایش کارت سیگنال."""

    if not isinstance(item, dict):
        return

    symbol = safe_text(item.get("symbol", "—"))
    direction = safe_text(item.get("direction", "NEUTRAL"))
    score = safe_float(item.get("score"))

    with st.container(border=True):
        col1, col2 = st.columns([3, 1])

        with col1:
            st.markdown(
                f"**{symbol}**",
                unsafe_allow_html=False
            )

            if direction == "LONG":
                st.success("🟢 سیگنال LONG")
            elif direction == "SHORT":
                st.error("🔴 سیگنال SHORT")
            else:
                st.warning("⏳ در انتظار")

        with col2:
            st.metric("امتیاز", f"{score:.1f}")

        st.caption(
            safe_text(item.get("message", ""))
        )

        plan = item.get("trade_plan")

        if isinstance(plan, dict) and plan.get("success"):
            with st.expander("مشاهده جزئیات معامله"):
                render_trade_plan(plan)


def render_signal_list(items, empty_message):
    if not items:
        st.info(empty_message)
        return

    for item in items:
        render_signal_item(item)


def render_dashboard():
    """صفحه اصلی داشبورد."""

    st.markdown(
        '<div class="section-heading">🏠 داشبورد مدیریتی</div>',
        unsafe_allow_html=True
    )

    render_connection_status()
    render_monitoring_control()

    st.markdown("### 📈 وضعیت آخرین اسکن")
    render_scan_statistics()

    stats = safe_dict(
        st.session_state.get("scan_statistics")
    )

    st.caption(
        f"آخرین زمان اسکن: "
        f"{st.session_state.get('last_scan_time', 'ثبت نشده')}"
    )

    if not stats:
        st.info(
            "برای شروع تحلیل بازار، وارد بخش اسکن هوشمند بازار شوید."
        )

    st.markdown("### ⭐ بهترین فرصت‌های شناسایی‌شده")

    results = safe_list(
        st.session_state.get("scan_results")
    )

    top = get_top_market_opportunities(results, 5)

    render_signal_list(
        top,
        "در حال حاضر سیگنال تأییدشده‌ای وجود ندارد."
    )

    st.markdown("### ⚠️ خطاهای برنامه")
    render_error_panel()


def render_scanner_page():
    """صفحه اسکن هوشمند."""

    st.markdown(
        '<div class="section-heading">🔎 اسکن هوشمند بازار</div>',
        unsafe_allow_html=True
    )

    st.caption(
        "بررسی نمادهای USDT بازار Spot صرافی OKX؛ "
        "این برنامه سفارش واقعی ثبت نمی‌کند."
    )

    col1, col2 = st.columns(2)

    with col1:
        mode = st.selectbox(
            "محدوده اسکن",
            ["limited", "full"],
            format_func=lambda x: (
                "اسکن محدود" if x == "limited" else "اسکن کامل"
            ),
            index=(
                0 if st.session_state.get("scan_mode") == "limited"
                else 1
            )
        )

    with col2:
        limit = st.number_input(
            "تعداد نماد",
            min_value=10,
            max_value=MAX_SCAN_LIMIT,
            value=int(
                st.session_state.get(
                    "scan_limit",
                    DEFAULT_SCAN_LIMIT
                )
            ),
            step=10
        )

    st.session_state["scan_mode"] = mode
    st.session_state["scan_limit"] = int(limit)

    if st.button(
        "🚀 شروع اسکن بازار",
        type="primary",
        use_container_width=True
    ):
        progress = st.progress(0)
        status = st.empty()

        def update_progress(current, total, symbol):
            ratio = current / max(total, 1)
            progress.progress(min(ratio, 1.0))
            status.info(
                f"در حال تحلیل {symbol} | "
                f"{current} از {total}"
            )

        with st.spinner("در حال دریافت و تحلیل اطلاعات بازار..."):
            result = run_and_save_market_scan(
                mode,
                int(limit),
                update_progress
            )

        if result.get("success"):
            st.success("اسکن بازار پایان یافت.")
        else:
            st.warning(
                result.get(
                    "statistics", {}
                ).get(
                    "message",
                    result.get("error", "اسکن انجام نشد.")
                )
            )

        st.rerun()

    st.markdown("---")
    render_scan_statistics()

    diagnostics = safe_dict(
        safe_dict(
            st.session_state.get("last_scan_result")
        ).get("diagnostics")
    )

    if diagnostics:
        with st.expander("گزارش فنی تطبیق نمادها"):
            st.json(diagnostics)


def render_direction_page(direction):
    """صفحه سیگنال‌های LONG یا SHORT."""

    if direction == "LONG":
        title = "🟢 سیگنال‌های LONG"
        key = "long"
    else:
        title = "🔴 سیگنال‌های SHORT"
        key = "short"

    st.markdown(
        f'<div class="section-heading">{title}</div>',
        unsafe_allow_html=True
    )

    separated = separate_scan_results(
        st.session_state.get("scan_results", [])
    )

    render_signal_list(
        separated[key],
        "در این اسکن سیگنالی با شرایط موردنظر پیدا نشد."
    )


def render_waiting_page():
    """صفحه فرصت‌های در انتظار."""

    st.markdown(
        '<div class="section-heading">⏳ فرصت‌های در انتظار</div>',
        unsafe_allow_html=True
    )

    results = safe_list(
        st.session_state.get("scan_results")
    )

    waiting = get_waiting_opportunities(
        results,
        50
    )

    render_signal_list(
        waiting,
        "فرصت در انتظاری وجود ندارد."
    )


def render_manual_analysis_page():
    """صفحه تحلیل اختصاصی نماد."""

    st.markdown(
        '<div class="section-heading">📊 تحلیل اختصاصی</div>',
        unsafe_allow_html=True
    )

    symbol = st.text_input(
        "نام نماد موردنظر",
        value=st.session_state.get(
            "selected_symbol",
            "BTC-USDT"
        ),
        placeholder="مثال: BTC-USDT"
    )

    if st.button(
        "🔍 تحلیل اختصاصی نماد",
        type="primary",
        use_container_width=True
    ):
        normalized = normalize_symbol(symbol)

        if not normalized:
            st.error("نام نماد معتبر نیست.")
        else:
            with st.spinner(
                f"در حال تحلیل {normalized} ..."
            ):
                result = analyze_selected_symbol(normalized)

            if result.get("success"):
                st.success("تحلیل انجام شد.")
            else:
                st.error(
                    result.get("message", "تحلیل ناموفق بود.")
                )

            st.rerun()

    result = st.session_state.get(
        "manual_analysis_result"
    )

    if not isinstance(result, dict):
        st.info("برای مشاهده تحلیل، یک نماد وارد کنید.")
        return

    if not result.get("success"):
        st.error(result.get("message", "خطا در تحلیل"))
        return

    st.markdown("---")

    st.subheader(
        f"نتیجه تحلیل {result.get('symbol')}"
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        render_metric_card(
            "جهت",
            result.get("direction"),
            "🧭"
        )

    with col2:
        render_metric_card(
            "امتیاز",
            f"{safe_float(result.get('score')):.1f}",
            "⭐"
        )

    with col3:
        render_metric_card(
            "وضعیت",
            result.get("status"),
            "📌"
        )

    mtf = result.get("mtf_analysis", {})

    if isinstance(mtf, dict):
        st.markdown("#### تحلیل تایم‌فریم‌ها")

        rows = []

        for timeframe, data in mtf.get(
            "timeframes", {}
        ).items():
            if not isinstance(data, dict):
                continue

            rows.append({
                "تایم‌فریم": timeframe,
                "جهت": data.get("direction", "—"),
                "امتیاز": data.get("score", 0),
                "وضعیت": (
                    "موفق" if data.get("success") else "ناموفق"
                )
            })

        if rows:
            st.dataframe(
                pd.DataFrame(rows),
                use_container_width=True,
                hide_index=True
            )

    plan = result.get("trade_plan")

    if isinstance(plan, dict) and plan.get("success"):
        render_trade_plan(plan)
    else:
        st.warning(
            "هنوز شرایط لازم برای تولید برنامه معاملاتی کامل فراهم نیست."
        )


def render_error_panel():
    """نمایش خطاهای اخیر برنامه."""

    errors = safe_list(
        st.session_state.get("application_errors")
    )

    if not errors:
        st.success("خطای ثبت‌شده‌ای وجود ندارد.")
        return

    st.warning(
        f"{len(errors)} خطا در نشست فعلی ثبت شده است."
    )

    with st.expander("مشاهده جزئیات خطاها"):
        for index, error in enumerate(
            reversed(errors),
            start=1
        ):
            if isinstance(error, dict):
                st.markdown(
                    f"**خطای {index}:** "
                    f"{error.get('title', 'خطای نامشخص')}"
                )
                st.code(
                    safe_text(error.get("message", "")),
                    language="text"
                )
            else:
                st.write(error)

        if st.button(
            "🧹 پاک کردن فهرست خطاها",
            key="clear_errors"
        ):
            st.session_state["application_errors"] = []
            st.rerun()


def render_application_page():
    """نمایش صفحه انتخاب‌شده."""

    page = st.session_state.get(
        "selected_page",
        "dashboard"
    )

    if page == "dashboard":
        render_dashboard()

    elif page == "scanner":
        render_scanner_page()

    elif page == "long":
        render_direction_page("LONG")

    elif page == "short":
        render_direction_page("SHORT")

    elif page == "waiting":
        render_waiting_page()

    elif page == "manual":
        render_manual_analysis_page()

    else:
        st.session_state["selected_page"] = "dashboard"
        render_dashboard()


# پایان بخش ۷ از ۸

# ============================================================
# MUSTAFA AI V40
# PART 8 OF 8
# APPLICATION STARTUP / MAIN
# ============================================================

def render_footer():
    st.markdown(
        """
        <div style="
            text-align:center;
            direction:rtl;
            padding:18px 5px;
            margin-top:25px;
            border-top:1px solid rgba(128,128,128,0.2);
            color:#888;
            font-size:12px;
        ">
            🤖 MUSTAFA AI V40
            <br>
            سامانه هوشمند تحلیل بازار رمزارز
            <br>
            داده‌ها از بازار Spot صرافی OKX
            <br>
            این برنامه صرفاً ابزار تحلیل است و سفارش واقعی ثبت نمی‌کند.
        </div>
        """,
        unsafe_allow_html=True
    )


def run_application():
    initialize_session()

    try:
        # بررسی اولیه برنامه
        application_basic_check()

        # تنظیمات ظاهری
        inject_application_css()

        # سربرگ اصلی
        render_brand_header()

        # منوی اصلی
        render_navigation()

        # وضعیت اتصال
        st.markdown("---")
        connection_col1, connection_col2 = st.columns([2, 1])

        with connection_col1:
            render_connection_status()

        with connection_col2:
            if st.button(
                "🔌 بررسی اتصال به OKX",
                key="check_okx_connection_button",
                use_container_width=True
            ):
                with st.spinner("در حال بررسی اتصال به OKX..."):
                    connection_result = check_okx_connection(
                        force_refresh=True
                    )

                if connection_result.get("success"):
                    st.success("اتصال به صرافی OKX برقرار است.")
                else:
                    error_message = connection_result.get(
                        "error",
                        "اتصال برقرار نشد."
                    )
                    st.error(f"خطا در اتصال: {error_message}")

        # تنظیمات برنامه
        render_settings()

        # نمایش صفحه انتخاب‌شده
        render_application_page()

        # پاورقی
        render_footer()

    except Exception as error:
        error_details = traceback.format_exc()

        record_application_error(
            "خطای اصلی برنامه",
            error_details
        )

        st.error(
            f"خطای غیرمنتظره در اجرای برنامه: {error}"
        )

        with st.expander("مشاهده جزئیات فنی خطا"):
            st.code(
                error_details,
                language="python"
            )

        st.info(
            "لطفاً تصویر خطا یا متن جزئیات فنی را ارسال کنید "
            "تا مشکل بررسی و اصلاح شود."
        )


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

if __name__ == "__main__":
    run_application()

# ============================================================
# END OF MUSTAFA AI V40
# ============================================================
