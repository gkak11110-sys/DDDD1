"""
Semi & AI Trader — 매일 국장·미장 장 마감 후 자동 데이터 갱신 스크립트
GitHub Actions에서 평일 국장 마감(15:50 KST) 및 미장 마감(06:40 KST) 후 자동 실행됩니다.
"""
import json
import os
from datetime import datetime, timezone, timedelta
import yfinance as yf

KST = timezone(timedelta(hours=9))
DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")


def to_yf_ticker(stock: dict) -> str:
    sym = stock["symbol"]
    if stock["market"] == "KR":
        suffix = ".KQ" if stock.get("exchange") == "KOSDAQ" else ".KS"
        return f"{sym}{suffix}"
    return sym


def fetch_usd_krw(fallback: float) -> float:
    try:
        df = yf.download("KRW=X", period="5d", progress=False, auto_adjust=False)
        if not df.empty:
            val = float(df["Close"].dropna().iloc[-1].item() if hasattr(df["Close"].dropna().iloc[-1], "item") else df["Close"].dropna().iloc[-1])
            if 800 < val < 2500:
                return round(val, 2)
    except Exception as e:
        print(f"[WARN] USD/KRW fetch failed: {e}")
    return fallback


def update_single_stock(stock: dict) -> dict:
    ticker_str = to_yf_ticker(stock)
    try:
        tk = yf.Ticker(ticker_str)
        hist = tk.history(period="4mo", interval="1d", auto_adjust=False)
        if hist is None or hist.empty or len(hist) < 15:
            print(f"[SKIP] {ticker_str}: insufficient history")
            return stock

        hist = hist.dropna(subset=["Close"]).tail(65)
        dates = [idx.strftime("%Y-%m-%d") for idx in hist.index]
        closes = [round(float(v), 2) for v in hist["Close"].tolist()]

        last_row = hist.iloc[-1]
        last_ohlc = {
            "o": round(float(last_row["Open"]), 2),
            "h": round(float(last_row["High"]), 2),
            "l": round(float(last_row["Low"]), 2),
            "c": round(float(last_row["Close"]), 2),
        }

        updated = dict(stock)
        updated["dates"] = dates
        updated["closes"] = closes
        updated["lastOhlc"] = last_ohlc

        try:
            info = tk.fast_info
            if info:
                h52 = getattr(info, "year_high", None)
                l52 = getattr(info, "year_low", None)
                if h52 and h52 > 0:
                    updated["high52"] = round(float(h52), 2)
                if l52 and l52 > 0:
                    updated["low52"] = round(float(l52), 2)
        except Exception:
            pass

        print(f"[OK] {ticker_str} ({stock['name']}): {len(closes)} days, last={closes[-1]} ({dates[-1]})")
        return updated
    except Exception as e:
        print(f"[WARN] {ticker_str} update failed: {e}")
        return stock


def main():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    data["usdKrw"] = fetch_usd_krw(data.get("usdKrw", 1343.48))
    updated_stocks = [update_single_stock(s) for s in data["stocks"]]
    data["stocks"] = updated_stocks

    kr_sample = next((s for s in updated_stocks if s["market"] == "KR"), None)
    us_sample = next((s for s in updated_stocks if s["market"] == "US"), None)
    if kr_sample:
        data["krDates"] = kr_sample["dates"]
    if us_sample:
        data["usDates"] = us_sample["dates"]

    now_kst = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    data["updatedAt"] = now_kst

    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))

    print(f"Done! Updated {len(updated_stocks)} stocks at {now_kst} (USD/KRW={data['usdKrw']})")


if __name__ == "__main__":
    main()
