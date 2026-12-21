
import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf

st.set_page_config(page_title="NOVIN TRADE AI", page_icon="📈", layout="wide")

st.title("🚀 NOVIN TRADE AI")
st.subheader("دستیار هوشمند تحلیل بازار ارز دیجیتال")

coin = st.selectbox("انتخاب ارز", ["BTC-USD", "ETH-USD", "BNB-USD", "SOL-USD", "XRP-USD", "DOGE-USD"])
period = st.selectbox("بازه تحلیل", ["1d", "5d", "1mo", "3mo"])
interval = st.selectbox("تایم‌فریم", ["15m", "1h", "1d"])

if st.button("🔍 شروع تحلیل"):
    with st.spinner("در حال دریافت اطلاعات بازار..."):
        try:
            data = yf.download(coin, period=period, interval=interval, progress=False)

            if data.empty:
                st.error("اطلاعات بازار دریافت نشد.")
            else:
                close = data["Close"]
                if isinstance(close, pd.DataFrame):
                    close = close.iloc[:, 0]

                price = float(close.iloc[-1])
                ma20 = float(close.rolling(20).mean().iloc[-1])
                ma50 = float(close.rolling(50).mean().iloc[-1])
                delta = close.diff()
                gain = delta.clip(lower=0).rolling(14).mean()
                loss = -delta.clip(upper=0).rolling(14).mean()
                rs = gain / loss.replace(0, np.nan)
                rsi = float((100 - 100 / (1 + rs)).iloc[-1])

                st.metric("قیمت آخرین کندل", f"${price:.4f}")
                st.metric("RSI", f"{rsi:.2f}")

                signal = "خرید" if price > ma20 > ma50 and rsi < 70 else "فروش" if price < ma20 < ma50 and rsi > 30 else "انتظار"

                st.subheader("نتیجه تحلیل")
                st.success(f"سیگنال الگوریتم: {signal}")

                st.write(f"میانگین ۲۰ کندل: {ma20:.4f}")
                st.write(f"میانگین ۵۰ کندل: {ma50:.4f}")

                st.line_chart(close)
                st.caption("این تحلیل آزمایشی است و تضمین سود ندارد.")

        except Exception as e:
            st.error(f"خطا در تحلیل: {e}")
