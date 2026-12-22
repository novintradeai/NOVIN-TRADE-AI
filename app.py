
import streamlit as st
import pandas as pd
import numpy as np
import ccxt
import plotly.graph_objects as go
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

st.set_page_config(
    page_title="NOVIN TRADE AI",
    page_icon="📈",
    layout="wide"
)

st.title("🚀 NOVIN TRADE AI")
st.caption("AI Crypto Analysis | Signals | Market News | Trader Tracking")

@st.cache_resource
def get_exchange():
    return ccxt.binance({
        "enableRateLimit": True,
        "timeout": 15000
    })

@st.cache_data(ttl=60)
def get_markets():
    return get_exchange().load_markets()

@st.cache_data(ttl=60)
def get_ohlcv(symbol, timeframe, limit=250):
    data = get_exchange().fetch_ohlcv(
        symbol, timeframe=timeframe, limit=limit
    )
    df = pd.DataFrame(
        data,
        columns=["time", "open", "high", "low", "close", "volume"]
    )
    df["time"] = pd.to_datetime(df["time"], unit="ms")
    return df

def indicators(df):
    df = df.copy()
    close = df["close"]

    df["EMA20"] = close.ewm(span=20).mean()
    df["EMA50"] = close.ewm(span=50).mean()
    df["EMA200"] = close.ewm(span=200).mean()

    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1/14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["RSI"] = 100 - (100 / (1 + rs))

    ema12 = close.ewm(span=12).mean()
    ema26 = close.ewm(span=26).mean()
    df["MACD"] = ema12 - ema26
    df["MACD_SIGNAL"] = df["MACD"].ewm(span=9).mean()

    df["ATR"] = pd.concat([
        df["high"] - df["low"],
        (df["high"] - df["close"].shift()).abs(),
        (df["low"] - df["close"].shift()).abs()
    ], axis=1).max(axis=1).rolling(14).mean()

    return df

def analyze(df):
    last = df.iloc[-1]
    score = 0

    if last["close"] > last["EMA20"]:
        score += 1
    if last["EMA20"] > last["EMA50"]:
        score += 1
    if last["EMA50"] > last["EMA200"]:
        score += 1
    if last["MACD"] > last["MACD_SIGNAL"]:
        score += 1
    if 50 < last["RSI"] < 70:
        score += 1

    if last["close"] < last["EMA20"]:
        score -= 1
    if last["EMA20"] < last["EMA50"]:
        score -= 1
    if last["EMA50"] < last["EMA200"]:
        score -= 1
    if last["MACD"] < last["MACD_SIGNAL"]:
        score -= 1
    if 30 < last["RSI"] < 50:
        score -= 1

    if score >= 3:
        direction = "LONG"
    elif score <= -3:
        direction = "SHORT"
    else:
        direction = "WAIT"

    return direction, score

def make_levels(df, direction):
    last = df.iloc[-1]
    entry = float(last["close"])
    atr = float(last["ATR"])

    if not np.isfinite(atr) or atr <= 0:
        return entry, None, None, None, None

    if direction == "LONG":
        sl = entry - 1.5 * atr
        tp1 = entry + atr
        tp2 = entry + 2 * atr
        tp3 = entry + 3 * atr
    elif direction == "SHORT":
        sl = entry + 1.5 * atr
        tp1 = entry - atr
        tp2 = entry - 2 * atr
        tp3 = entry - 3 * atr
    else:
        return entry, None, None, None, None

    return entry, tp1, tp2, tp3, sl

def news_feed():
    url = "https://www.coindesk.com/arc/outboundfeeds/rss/"
    try:
        response = requests.get(
            url, timeout=12,
            headers={"User-Agent": "Mozilla/5.0"}
        )
        root = ET.fromstring(response.content)
        items = root.findall(".//item")
        results = []
        for item in items[:10]:
            title = item.findtext("title", default="خبر بدون عنوان")
            link = item.findtext("link", default="")
            date = item.findtext("pubDate", default="")
            results.append((title, link, date))
        return results
    except Exception:
        return []

def chart(df, symbol):
    fig = go.Figure()
    fig.add_trace(go.Candlestick(
        x=df["time"],
        open=df["open"],
        high=df["high"],
        low=df["low"],
        close=df["close"],
        name="Candles"
    ))
    fig.add_trace(go.Scatter(
        x=df["time"], y=df["EMA20"],
        name="EMA20"
    ))
    fig.add_trace(go.Scatter(
        x=df["time"], y=df["EMA50"],
        name="EMA50"
    ))
    fig.update_layout(
        title=symbol,
        height=550,
        xaxis_rangeslider_visible=False
    )
    return fig

def trend_break(df):
    recent = df.tail(30)
    resistance = recent["high"].iloc[:-1].max()
    support = recent["low"].iloc[:-1].min()
    price = df["close"].iloc[-1]

    if price > resistance:
        return "شکست مقاومت به بالا"
    if price < support:
        return "شکست حمایت به پایین"
    return "شکست تأییدشده‌ای مشاهده نشد"

tabs = st.tabs([
    "تحلیل ارز",
    "اسکن بازار",
    "اخبار",
    "تریدرها",
    "مدیریت ریسک"
])

with tabs[0]:
    st.subheader("تحلیل تخصصی ارز دیجیتال")

    try:
        markets = get_markets()
        symbols = sorted([
            s for s in markets
            if s.endswith("/USDT") and markets[s].get("active")
            and markets[s].get("spot")
        ])

        col1, col2 = st.columns(2)
        with col1:
            symbol = st.selectbox(
                "انتخاب ارز",
                symbols,
                index=symbols.index("BTC/USDT")
                if "BTC/USDT" in symbols else 0
            )
        with col2:
            timeframe = st.selectbox(
                "تایم‌فریم",
                ["15m", "1h", "4h", "1d"]
            )

        df = indicators(get_ohlcv(symbol, timeframe))
        direction, score = analyze(df)
        entry, tp1, tp2, tp3, sl = make_levels(df, direction)

        last = df.iloc[-1]

        a, b, c, d = st.columns(4)
        a.metric("قیمت", f"{entry:.6g}")
        b.metric("RSI", f"{last['RSI']:.2f}")
        c.metric("MACD", f"{last['MACD']:.5g}")
        d.metric("امتیاز تحلیل", f"{score}/5")

        if direction == "LONG":
            st.success("سیگنال تحلیلی: LONG")
        elif direction == "SHORT":
            st.error("سیگنال تحلیلی: SHORT")
        else:
            st.warning("سیگنال تحلیلی: WAIT")

        if direction != "WAIT" and tp1 is not None:
            x1, x2, x3, x4 = st.columns(4)
            x1.metric("ورود", f"{entry:.6g}")
            x2.metric("حد سود ۱", f"{tp1:.6g}")
            x3.metric("حد سود ۲", f"{tp2:.6g}")
            x4.metric("حد سود ۳", f"{tp3:.6g}")
            st.metric("حد ضرر", f"{sl:.6g}")

        st.subheader("نمودار کندل و میانگین‌ها")
        st.plotly_chart(chart(df, symbol), use_container_width=True)

        st.subheader("وضعیت روند")
        st.write(trend_break(df))
        st.write("EMA20:", round(float(last["EMA20"]), 6))
        st.write("EMA50:", round(float(last["EMA50"]), 6))
        st.write("EMA200:", round(float(last["EMA200"]), 6))

        st.caption(
            "این سیگنال بر اساس قواعد تکنیکال ساده است؛ "
            "تضمین سود یا پیش‌بینی قطعی نیست."
        )

    except Exception as e:
        st.error(f"دریافت داده ناموفق بود: {e}")
        st.info("اتصال اینترنت یا دسترسی به API صرافی را بررسی کن.")

with tabs[1]:
    st.subheader("اسکن بازار")
    st.write("نسخه اولیه: بررسی ارزهای منتخب با داده عمومی بازار.")

    if st.button("شروع اسکن"):
        try:
            markets = get_markets()
            candidates = [
                s for s in markets
                if s.endswith("/USDT")
                and markets[s].get("active")
                and markets[s].get("spot")
            ][:30]

            rows = []
            progress = st.progress(0)

            for i, s in enumerate(candidates):
                try:
                    df = indicators(get_ohlcv(s, "1h", 220))
                    direction, score = analyze(df)
                    rows.append({
                        "ارز": s,
                        "قیمت": df["close"].iloc[-1],
                        "RSI": df["RSI"].iloc[-1],
                        "جهت": direction,
                        "امتیاز": score
                    })
                except Exception:
                    pass
                progress.progress((i + 1) / len(candidates))

            if rows:
                result = pd.DataFrame(rows)
                st.dataframe(
                    result.sort_values("امتیاز", ascending=False),
                    use_container_width=True
                )
            else:
                st.warning("داده‌ای دریافت نشد.")
        except Exception as e:
            st.error(str(e))

with tabs[2]:
    st.subheader("اخبار بازار کریپتو")
    if st.button("دریافت اخبار جدید"):
        with st.spinner("در حال دریافت اخبار..."):
            items = news_feed()
            if items:
                for title, link, date in items:
                    st.markdown(f"**{title}**")
                    st.caption(date)
                    if link:
                        st.markdown(f"[مشاهده خبر]({link})")
                    st.divider()
            else:
                st.warning("در حال حاضر خبر دریافت نشد.")

    st.caption(
        "اخبار فعلاً از یک منبع عمومی دریافت می‌شود؛ "
        "تحلیل خودکار اثر خبر هنوز فعال نیست."
    )

with tabs[3]:
    st.subheader("رصد و مقایسه تریدرهای مطرح")
    st.info(
        "برای نمایش معاملات واقعی هر تریدر باید منبع داده معتبر "
        "یا API رسمی آن سرویس متصل شود."
    )

    st.write("در این مرحله می‌توان معاملات اعلام‌شده را دستی ثبت کرد.")

    with st.form("trader_form"):
        trader = st.text_input("نام تریدر")
        coin = st.text_input("ارز، مثال BTC/USDT")
        side = st.selectbox("جهت معامله", ["LONG", "SHORT"])
        price = st.number_input("قیمت ورود", min_value=0.0)
        target = st.number_input("هدف اعلام‌شده", min_value=0.0)
        stop = st.number_input("حد ضرر اعلام‌شده", min_value=0.0)
        submitted = st.form_submit_button("ثبت سیگنال تریدر")

        if submitted:
            if trader and coin and price > 0:
                record = {
                    "تریدر": trader,
                    "ارز": coin,
                    "جهت": side,
                    "ورود": price,
                    "هدف": target,
                    "حد ضرر": stop
                }
                st.session_state.setdefault("traders", []).append(record)
                st.success("سیگنال ثبت شد.")
            else:
                st.warning("نام تریدر، ارز و قیمت ورود الزامی است.")

    if st.session_state.get("traders"):
        st.dataframe(
            pd.DataFrame(st.session_state["traders"]),
            use_container_width=True
        )

with tabs[4]:
    st.subheader("محاسبه مدیریت ریسک")

    capital = st.number_input(
        "سرمایه (USDT)", min_value=1.0, value=100.0
    )
    risk_percent = st.slider(
        "درصد ریسک سرمایه", 0.5, 5.0, 1.0, 0.5
    )
    entry_price = st.number_input(
        "قیمت ورود", min_value=0.0, value=100.0
    )
    stop_price = st.number_input(
        "قیمت حد ضرر", min_value=0.0, value=98.0
    )
    leverage = st.selectbox(
        "اهرم محاسباتی", [1, 3, 5, 10, 15]
    )

    if st.button("محاسبه حجم معامله"):
        if entry_price > 0 and stop_price > 0 and entry_price != stop_price:
            risk_amount = capital * risk_percent / 100
            loss_per_unit = abs(entry_price - stop_price)
            quantity = risk_amount / loss_per_unit
            position_value = quantity * entry_price
            margin = position_value / leverage

            st.metric("حداکثر زیان برنامه‌ریزی‌شده", f"{risk_amount:.2f} USDT")
            st.metric("حجم دارایی", f"{quantity:.6g}")
            st.metric("ارزش معامله", f"{position_value:.2f} USDT")
            st.metric("وجه تضمین تقریبی", f"{margin:.2f} USDT")
        else:
            st.warning("قیمت ورود و حد ضرر باید معتبر و متفاوت باشند.")

st.divider()
st.caption(
    "NOVIN TRADE AI | نسخه آزمایشی | "
    "تحلیل و آموزش، بدون اجرای سفارش واقعی"
)
st.caption("زمان اجرا: " + datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
