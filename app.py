import concurrent.futures
import json
import math
import os
import sqlite3
import time
from datetime import datetime, timezone, timedelta

import requests
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_DIR = os.environ.get("DATA_DIR", "/tmp")
DB_PATH = os.path.join(DATA_DIR, "market_cache.sqlite")
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}
KST = timezone(timedelta(hours=9))

DEFAULT_WATCHLIST = [
    {"symbol": "005930.KS", "name": "삼성전자", "short": "삼성전자", "market": "KR"},
    {"symbol": "000660.KS", "name": "SK하이닉스", "short": "SK하이닉스", "market": "KR"},
    {"symbol": "229200.KS", "name": "KODEX 코스닥150", "short": "코스닥150", "market": "KR"},
    {"symbol": "GOOGL", "name": "알파벳 Class A", "short": "GOOGL", "market": "US"},
    {"symbol": "NVDA", "name": "엔비디아", "short": "NVDA", "market": "US"},
    {"symbol": "QQQ", "name": "나스닥100(QQQ)", "short": "QQQ", "market": "US"},
    {"symbol": "BTC-USD", "name": "비트코인", "short": "BTC", "market": "CRYPTO"},
    {"symbol": "ETH-USD", "name": "이더리움", "short": "ETH", "market": "CRYPTO"},
]

SYMBOL_META = {
    "005930.KS": ("삼성전자", "KRX 유가증권", "KR", "₩"),
    "000660.KS": ("SK하이닉스", "KRX 유가증권", "KR", "₩"),
    "229200.KS": ("KODEX 코스닥150", "KRX ETF", "KR", "₩"),
    "GOOGL": ("알파벳 Class A", "나스닥", "US", "$"),
    "NVDA": ("엔비디아", "나스닥", "US", "$"),
    "QQQ": ("나스닥100(QQQ)", "나스닥 ETF", "US", "$"),
    "AAPL": ("애플", "나스닥", "US", "$"),
    "TSLA": ("테슬라", "나스닥", "US", "$"),
    "MSFT": ("마이크로소프트", "나스닥", "US", "$"),
    "BTC-USD": ("비트코인", "암호화폐", "CRYPTO", "$"),
    "ETH-USD": ("이더리움", "암호화폐", "CRYPTO", "$"),
    "SOL-USD": ("솔라나", "암호화폐", "CRYPTO", "$"),
    "XRP-USD": ("리플", "암호화폐", "CRYPTO", "$"),
    "TRX-USD": ("트론", "암호화폐", "CRYPTO", "$"),
    "KCS-USD": ("쿠코인토큰", "암호화폐", "CRYPTO", "$"),
}

# 한글 별명/초성·자주 찾는 종목·코인 매핑
ALIAS_DB = [
    {"symbol": "005930.KS", "name": "삼성전자", "short": "삼성전자", "market": "KR", "kw": ["삼성", "삼전", "005930", "samsung"]},
    {"symbol": "000660.KS", "name": "SK하이닉스", "short": "SK하이닉스", "market": "KR", "kw": ["하이닉스", "하닉", "닉스", "sk", "000660"]},
    {"symbol": "005380.KS", "name": "현대차", "short": "현대차", "market": "KR", "kw": ["현대", "현차", "현대자동차", "005380"]},
    {"symbol": "000270.KS", "name": "기아", "short": "기아", "market": "KR", "kw": ["기아", "기아차", "000270"]},
    {"symbol": "035420.KS", "name": "NAVER", "short": "네이버", "market": "KR", "kw": ["네이버", "naver", "035420"]},
    {"symbol": "035720.KS", "name": "카카오", "short": "카카오", "market": "KR", "kw": ["카카오", "kakao", "035720"]},
    {"symbol": "069500.KS", "name": "KODEX 200", "short": "KODEX200", "market": "KR", "kw": ["코덱스", "kodex", "코스피", "200", "069500"]},
    {"symbol": "229200.KS", "name": "KODEX 코스닥150", "short": "코스닥150", "market": "KR", "kw": ["코스닥", "코스닥150", "kodex", "229200"]},
    {"symbol": "373220.KS", "name": "LG에너지솔루션", "short": "LG엔솔", "market": "KR", "kw": ["엘지", "엔솔", "lg에너지", "373220"]},
    {"symbol": "068270.KS", "name": "셀트리온", "short": "셀트리온", "market": "KR", "kw": ["셀트", "셀트리온", "068270"]},
    {"symbol": "196170.KQ", "name": "알테오젠", "short": "알테오젠", "market": "KR", "kw": ["알테", "알테오젠", "196170"]},
    {"symbol": "042700.KS", "name": "한미반도체", "short": "한미반도체", "market": "KR", "kw": ["한미", "한미반도체", "042700"]},
    {"symbol": "TSLA", "name": "테슬라", "short": "테슬라", "market": "US", "kw": ["테슬라", "tsla", "tesla", "테슬"]},
    {"symbol": "NVDA", "name": "엔비디아", "short": "NVDA", "market": "US", "kw": ["엔비", "엔비디아", "nvda", "nvidia"]},
    {"symbol": "AAPL", "name": "애플", "short": "AAPL", "market": "US", "kw": ["애플", "aapl", "apple"]},
    {"symbol": "GOOGL", "name": "알파벳 Class A", "short": "GOOGL", "market": "US", "kw": ["구글", "알파벳", "googl", "google"]},
    {"symbol": "MSFT", "name": "마이크로소프트", "short": "MSFT", "market": "US", "kw": ["마소", "마이크로소프트", "msft", "microsoft"]},
    {"symbol": "AMZN", "name": "아마존", "short": "AMZN", "market": "US", "kw": ["아마존", "amzn", "amazon"]},
    {"symbol": "META", "name": "메타", "short": "META", "market": "US", "kw": ["메타", "페북", "meta", "facebook"]},
    {"symbol": "PLTR", "name": "팔란티어", "short": "PLTR", "market": "US", "kw": ["팔란", "팔란티어", "pltr", "palantir"]},
    {"symbol": "QQQ", "name": "나스닥100(QQQ)", "short": "QQQ", "market": "US", "kw": ["나스닥", "qqq", "큐큐큐"]},
    {"symbol": "SPY", "name": "S&P500(SPY)", "short": "SPY", "market": "US", "kw": ["에스앤피", "s&p", "spy", "스파이"]},
    {"symbol": "SOXL", "name": "SOXL(반도체3배)", "short": "SOXL", "market": "US", "kw": ["속슬", "soxl", "반도체"]},
    {"symbol": "MSTR", "name": "스트래티지(MSTR)", "short": "MSTR", "market": "US", "kw": ["마스트", "mstr", "스트래티지", "마이크로스트래티지"]},
    {"symbol": "BTC-USD", "name": "비트코인", "short": "BTC", "market": "CRYPTO", "kw": ["비트", "비코", "비트코인", "btc", "bitcoin"]},
    {"symbol": "ETH-USD", "name": "이더리움", "short": "ETH", "market": "CRYPTO", "kw": ["이더", "이더리움", "eth", "ethereum"]},
    {"symbol": "SOL-USD", "name": "솔라나", "short": "SOL", "market": "CRYPTO", "kw": ["솔라나", "솔", "sol", "solana"]},
    {"symbol": "XRP-USD", "name": "리플", "short": "XRP", "market": "CRYPTO", "kw": ["리플", "xrp", "ripple"]},
    {"symbol": "DOGE-USD", "name": "도지코인", "short": "DOGE", "market": "CRYPTO", "kw": ["도지", "도지코인", "doge"]},
    {"symbol": "TRX-USD", "name": "트론", "short": "TRX", "market": "CRYPTO", "kw": ["트론", "trx", "tron"]},
    {"symbol": "KCS-USD", "name": "쿠코인토큰", "short": "KCS", "market": "CRYPTO", "kw": ["쿠코인", "kcs", "kucoin"]},
    {"symbol": "SUI-USD", "name": "수이", "short": "SUI", "market": "CRYPTO", "kw": ["수이", "sui"]},
]

POPULAR_PICKS = [
    {"symbol": "TSLA", "name": "테슬라", "short": "테슬라", "market": "US"},
    {"symbol": "005380.KS", "name": "현대차", "short": "현대차", "market": "KR"},
    {"symbol": "035420.KS", "name": "NAVER", "short": "네이버", "market": "KR"},
    {"symbol": "035720.KS", "name": "카카오", "short": "카카오", "market": "KR"},
    {"symbol": "069500.KS", "name": "KODEX 200", "short": "KODEX200", "market": "KR"},
    {"symbol": "PLTR", "name": "팔란티어", "short": "PLTR", "market": "US"},
    {"symbol": "SOL-USD", "name": "솔라나", "short": "SOL", "market": "CRYPTO"},
    {"symbol": "XRP-USD", "name": "리플", "short": "XRP", "market": "CRYPTO"},
]

MACRO_MAP = {
    "kospi": ("^KS11", "코스피", "KR"),
    "kosdaq": ("^KQ11", "코스닥", "KR"),
    "nasdaq": ("^IXIC", "나스닥 종합", "US"),
    "sp500": ("^GSPC", "S&P 500", "US"),
    "dow": ("^DJI", "다우존스", "US"),
    "vix": ("^VIX", "VIX", "MACRO"),
    "dxy": ("DX-Y.NYB", "달러인덱스", "MACRO"),
    "us10y": ("^TNX", "미 10년물", "MACRO"),
    "btc": ("BTC-USD", "비트코인", "CRYPTO"),
    "usdkrw": ("KRW=X", "원/달러", "FX"),
}

FNG_MARKETS = {
    "KOSPI": ("^KS11", "코스피"),
    "KOSDAQ": ("^KQ11", "코스닥"),
    "CRYPTO": ("BTC-USD", "암호화폐"),
    "NASDAQ": ("^IXIC", "나스닥"),
    "DOW": ("^DJI", "다우존스"),
}


def init_db():
    os.makedirs(DATA_DIR, exist_ok=True)
    with sqlite3.connect(DB_PATH, timeout=5) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS cache (k TEXT PRIMARY KEY, v TEXT NOT NULL, ts REAL NOT NULL)"
        )
        conn.commit()


def cache_get(key, max_age):
    try:
        with sqlite3.connect(DB_PATH, timeout=5) as conn:
            row = conn.execute("SELECT v, ts FROM cache WHERE k = ?", (key,)).fetchone()
            if not row:
                return None, False
            val = json.loads(row[0])
            fresh = (time.time() - row[1]) <= max_age
            return val, fresh
    except Exception:
        return None, False


def cache_set(key, val):
    try:
        with sqlite3.connect(DB_PATH, timeout=5) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO cache (k, v, ts) VALUES (?, ?, ?)",
                (key, json.dumps(val, ensure_ascii=False), time.time()),
            )
            conn.commit()
    except Exception:
        pass


def fetch_yahoo_chart(symbol, rng="1y", interval="1d", max_age=180):
    ck = f"yh:{symbol}:{rng}:{interval}"
    cached, fresh = cache_get(ck, max_age)
    if fresh and cached:
        return cached
    try:
        url = (
            f"https://query1.finance.yahoo.com/v8/finance/chart/{requests.utils.quote(symbol, safe='')}"
            f"?range={rng}&interval={interval}&includePrePost=false"
        )
        r = requests.get(url, headers=HEADERS, timeout=4.2)
        if r.status_code != 200:
            return cached
        data = r.json()
        res = (data.get("chart") or {}).get("result") or []
        if not res:
            return cached
        node = res[0]
        meta = node.get("meta") or {}
        ts_list = node.get("timestamp") or []
        quote = ((node.get("indicators") or {}).get("quote") or [{}])[0]
        opens = quote.get("open") or []
        highs = quote.get("high") or []
        lows = quote.get("low") or []
        closes = quote.get("close") or []
        vols = quote.get("volume") or []
        bars = []
        for i, t in enumerate(ts_list):
            c = closes[i] if i < len(closes) else None
            o = opens[i] if i < len(opens) else None
            h = highs[i] if i < len(highs) else None
            l = lows[i] if i < len(lows) else None
            v = vols[i] if i < len(vols) else 0
            if c is None or o is None or h is None or l is None:
                continue
            dt = datetime.fromtimestamp(t, tz=KST)
            date_str = dt.strftime("%Y-%m-%d")
            bars.append(
                {
                    "t": int(t),
                    "d": date_str,
                    "o": round(float(o), 4),
                    "h": round(float(h), 4),
                    "l": round(float(l), 4),
                    "c": round(float(c), 4),
                    "v": int(v or 0),
                }
            )
        out = {
            "symbol": meta.get("symbol") or symbol,
            "currency": meta.get("currency") or "USD",
            "exchange": meta.get("fullExchangeName") or meta.get("exchangeName") or "",
            "shortName": meta.get("shortName") or meta.get("longName") or symbol,
            "price": meta.get("regularMarketPrice"),
            "prevClose": meta.get("chartPreviousClose") or meta.get("previousClose"),
            "dayHigh": meta.get("regularMarketDayHigh"),
            "dayLow": meta.get("regularMarketDayLow"),
            "volume": meta.get("regularMarketVolume"),
            "bars": bars,
        }
        if bars:
            cache_set(ck, out)
        return out
    except Exception:
        return cached


def fetch_alt_fng():
    ck = "alt:fng"
    cached, fresh = cache_get(ck, 600)
    if fresh and cached:
        return cached
    try:
        r = requests.get("https://api.alternative.me/fng/?limit=366", headers=HEADERS, timeout=4.0)
        if r.status_code != 200:
            return cached
        raw = r.json().get("data") or []
        parsed = []
        for item in raw:
            parsed.append(
                {
                    "v": int(item["value"]),
                    "cls": item.get("value_classification", ""),
                    "t": int(item["timestamp"]),
                }
            )
        if parsed:
            cache_set(ck, parsed)
        return parsed
    except Exception:
        return cached


def fetch_cnn_fng():
    ck = "cnn:fng"
    cached, fresh = cache_get(ck, 600)
    if fresh and cached:
        return cached
    try:
        r = requests.get(
            "https://production.dataviz.cnn.io/index/fearandgreed/graphdata",
            headers=HEADERS,
            timeout=4.0,
        )
        if r.status_code != 200:
            return cached
        j = r.json()
        fg = j.get("fear_and_greed") or {}
        out = {
            "score": round(float(fg.get("score", 50))),
            "rating": fg.get("rating", "neutral"),
            "prev": round(float(fg.get("previous_close", 50))),
            "week": round(float(fg.get("previous_1_week", 50))),
            "month": round(float(fg.get("previous_1_month", 50))),
            "year": round(float(fg.get("previous_1_year", 50))),
            "ts": (fg.get("timestamp") or "")[:10],
        }
        cache_set(ck, out)
        return out
    except Exception:
        return cached


def clamp(x, lo=0.0, hi=100.0):
    return max(lo, min(hi, float(x)))


def sma_series(vals, n):
    out = [None] * len(vals)
    s = 0.0
    for i, v in enumerate(vals):
        s += v
        if i >= n:
            s -= vals[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def rsi_series(vals, n=14):
    out = [None] * len(vals)
    if len(vals) <= n:
        return out
    gains = 0.0
    losses = 0.0
    for i in range(1, n + 1):
        diff = vals[i] - vals[i - 1]
        if diff >= 0:
            gains += diff
        else:
            losses -= diff
    avg_g = gains / n
    avg_l = losses / n
    out[n] = 100.0 if avg_l == 0 else 100.0 - (100.0 / (1.0 + avg_g / avg_l))
    for i in range(n + 1, len(vals)):
        diff = vals[i] - vals[i - 1]
        g = max(diff, 0.0)
        l = max(-diff, 0.0)
        avg_g = (avg_g * (n - 1) + g) / n
        avg_l = (avg_l * (n - 1) + l) / n
        out[i] = 100.0 if avg_l == 0 else 100.0 - (100.0 / (1.0 + avg_g / avg_l))
    return out


def bb_series(vals, n=20, k=2.0):
    upper = [None] * len(vals)
    mid = [None] * len(vals)
    lower = [None] * len(vals)
    pct_b = [None] * len(vals)
    for i in range(n - 1, len(vals)):
        window = vals[i - n + 1 : i + 1]
        m = sum(window) / n
        var = sum((x - m) ** 2 for x in window) / n
        sd = math.sqrt(var)
        u = m + k * sd
        l = m - k * sd
        mid[i] = m
        upper[i] = u
        lower[i] = l
        pct_b[i] = ((vals[i] - l) / (u - l) * 100.0) if (u - l) > 1e-9 else 50.0
    return upper, mid, lower, pct_b


def stoch_k_series(highs, lows, closes, n=14, smooth=3):
    raw = [None] * len(closes)
    for i in range(n - 1, len(closes)):
        hh = max(highs[i - n + 1 : i + 1])
        ll = min(lows[i - n + 1 : i + 1])
        raw[i] = ((closes[i] - ll) / (hh - ll) * 100.0) if (hh - ll) > 1e-9 else 50.0
    out = [None] * len(closes)
    for i in range(len(closes)):
        if i >= n - 1 + smooth - 1:
            ws = [raw[j] for j in range(i - smooth + 1, i + 1) if raw[j] is not None]
            if len(ws) == smooth:
                out[i] = sum(ws) / smooth
    return out


def cci_series(highs, lows, closes, n=20):
    tp = [(highs[i] + lows[i] + closes[i]) / 3.0 for i in range(len(closes))]
    out = [None] * len(closes)
    for i in range(n - 1, len(closes)):
        w = tp[i - n + 1 : i + 1]
        m = sum(w) / n
        md = sum(abs(x - m) for x in w) / n
        out[i] = ((tp[i] - m) / (0.015 * md)) if md > 1e-9 else 0.0
    return out


def atr_series(highs, lows, closes, n=14):
    tr = [highs[0] - lows[0]]
    for i in range(1, len(closes)):
        tr.append(
            max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i - 1]),
                abs(lows[i] - closes[i - 1]),
            )
        )
    out = [None] * len(closes)
    if len(tr) >= n:
        avg = sum(tr[:n]) / n
        out[n - 1] = avg
        for i in range(n, len(tr)):
            avg = (avg * (n - 1) + tr[i]) / n
            out[i] = avg
    return out


def fng_label(score):
    if score <= 25:
        return "극단공포"
    if score <= 44:
        return "공포"
    if score <= 55:
        return "중립"
    if score <= 75:
        return "탐욕"
    return "극단탐욕"


def compute_equity_fng(chart_data, label):
    bars = (chart_data or {}).get("bars") or []
    if len(bars) < 40:
        return None
    closes = [b["c"] for b in bars]
    rsi = rsi_series(closes, 14)

    def score_at(idx):
        sub = closes[: idx + 1]
        n = len(sub)
        cur = sub[-1]
        # 1. Index Momentum (20d ROC mapped -8%..+8% -> 0..100)
        roc20 = (cur / sub[-21] - 1.0) * 100.0 if n > 21 else 0.0
        s_mom = clamp(50.0 + roc20 * 5.2)
        # 2. Downside Volatility (20d std annualized, inverted)
        rets = [(sub[j] / sub[j - 1] - 1.0) for j in range(max(1, n - 20), n)]
        if rets:
            m = sum(rets) / len(rets)
            vol = math.sqrt(sum((r - m) ** 2 for r in rets) / len(rets)) * math.sqrt(252) * 100.0
        else:
            vol = 18.0
        s_vol = clamp(115.0 - vol * 2.2)
        # 3. RSI 14
        s_rsi = clamp(rsi[idx] if rsi[idx] is not None else 50.0)
        # 4. 52w High proximity
        look = sub[max(0, n - 252) :]
        hi52 = max(look)
        lo52 = min(look)
        s_52 = clamp(((cur - lo52) / (hi52 - lo52) * 100.0) if (hi52 - lo52) > 1e-9 else 50.0)
        # 5. Short trend (vs MA20)
        ma20 = sum(sub[max(0, n - 20) :]) / min(20, n)
        dev20 = (cur / ma20 - 1.0) * 100.0
        s_short = clamp(50.0 + dev20 * 8.0)
        # 6. Long trend (vs MA100)
        ma100 = sum(sub[max(0, n - 100) :]) / min(100, n)
        dev100 = (cur / ma100 - 1.0) * 100.0
        s_long = clamp(50.0 + dev100 * 3.8)
        total = round(
            s_mom * 0.16 + s_vol * 0.14 + s_rsi * 0.18 + s_52 * 0.18 + s_short * 0.17 + s_long * 0.17
        )
        return total, {
            "지수 모멘텀": round(s_mom),
            "하락 변동성": round(s_vol),
            "RSI": round(s_rsi),
            "52주 고점": round(s_52),
            "단기 추세": round(s_short),
            "장기 추세": round(s_long),
        }

    idx_now = len(closes) - 1
    now_score, axes = score_at(idx_now)
    prev_score = score_at(max(0, idx_now - 1))[0]
    week_score = score_at(max(0, idx_now - 5))[0]
    month_score = score_at(max(0, idx_now - 21))[0]
    year_score = score_at(max(0, idx_now - min(240, idx_now)))[0]

    hist = []
    start_h = max(20, idx_now - 29)
    for j in range(start_h, idx_now + 1):
        sc = score_at(j)[0]
        hist.append({"d": bars[j]["d"][5:], "v": sc})

    return {
        "market": label,
        "score": now_score,
        "label": fng_label(now_score),
        "asOf": bars[-1]["d"],
        "source": "6축 지표 산출(모멘텀·변동성·RSI·52주·단기·장기)",
        "history": hist,
        "compare": {
            "prev": {"v": prev_score, "label": fng_label(prev_score)},
            "week": {"v": week_score, "label": fng_label(week_score)},
            "month": {"v": month_score, "label": fng_label(month_score)},
            "year": {"v": year_score, "label": fng_label(year_score)},
        },
        "axes": [{"name": k, "v": v} for k, v in axes.items()],
    }


def build_crypto_fng(alt_data, btc_chart):
    if not alt_data:
        return compute_equity_fng(btc_chart, "암호화폐")
    now = alt_data[0]["v"]
    prev = alt_data[1]["v"] if len(alt_data) > 1 else now
    week = alt_data[7]["v"] if len(alt_data) > 7 else prev
    month = alt_data[30]["v"] if len(alt_data) > 30 else week
    year = alt_data[-1]["v"] if len(alt_data) > 180 else month
    hist = []
    for item in reversed(alt_data[:30]):
        dt = datetime.fromtimestamp(item["t"], tz=KST).strftime("%m-%d")
        hist.append({"d": dt, "v": item["v"]})
    # Also compute BTC technical axes for breakdown visual
    eq = compute_equity_fng(btc_chart, "암호화폐")
    axes = eq["axes"] if eq else []
    as_of = datetime.fromtimestamp(alt_data[0]["t"], tz=KST).strftime("%Y-%m-%d")
    return {
        "market": "암호화폐",
        "score": now,
        "label": fng_label(now),
        "asOf": as_of,
        "source": "Alternative.me 공포탐욕 API + BTC 6축",
        "history": hist,
        "compare": {
            "prev": {"v": prev, "label": fng_label(prev)},
            "week": {"v": week, "label": fng_label(week)},
            "month": {"v": month, "label": fng_label(month)},
            "year": {"v": year, "label": fng_label(year)},
        },
        "axes": axes,
    }


def summarize_macro(key, chart_data):
    sym, name, market = MACRO_MAP[key]
    if not chart_data or not chart_data.get("bars"):
        return None
    bars = chart_data["bars"]
    last = bars[-1]
    prev = bars[-2]["c"] if len(bars) > 1 else (chart_data.get("prevClose") or last["c"])
    price = last["c"]
    chg = price - prev
    pct = (chg / prev * 100.0) if prev else 0.0
    return {
        "key": key,
        "symbol": sym,
        "name": name,
        "market": market,
        "price": round(price, 3 if key == "us10y" else 2),
        "chg": round(chg, 3 if key == "us10y" else 2),
        "pct": round(pct, 2),
        "date": last["d"],
    }


def analyze_symbol(chart_data, interval, macro_info, symbol_req):
    bars = chart_data["bars"]
    n = len(bars)
    if n < 25:
        return None
    closes = [b["c"] for b in bars]
    highs = [b["h"] for b in bars]
    lows = [b["l"] for b in bars]
    vols = [b["v"] for b in bars]

    ma5 = sma_series(closes, 5)
    ma20 = sma_series(closes, 20)
    ma60 = sma_series(closes, 60)
    ma100 = sma_series(closes, 100)
    bb_u, bb_m, bb_l, bb_pb = bb_series(closes, 20, 2.0)
    rsi = rsi_series(closes, 14)
    stoch_k = stoch_k_series(highs, lows, closes, 14, 3)
    cci = cci_series(highs, lows, closes, 20)
    atr = atr_series(highs, lows, closes, 14)

    last_idx = n - 1
    cur = closes[last_idx]
    prev = closes[last_idx - 1] if n > 1 else cur
    chg = cur - prev
    chg_pct = (chg / prev * 100.0) if prev else 0.0

    # Key current indicators
    cur_ma20 = ma20[last_idx] or cur
    cur_ma60 = ma60[last_idx] or cur
    cur_ma100 = ma100[last_idx] or cur_ma60
    cur_bb_u = bb_u[last_idx] or cur * 1.05
    cur_bb_l = bb_l[last_idx] or cur * 0.95
    cur_pb = bb_pb[last_idx] if bb_pb[last_idx] is not None else 50.0
    cur_rsi = rsi[last_idx] if rsi[last_idx] is not None else 50.0
    cur_sk = stoch_k[last_idx] if stoch_k[last_idx] is not None else 50.0
    cur_cci = cci[last_idx] if cci[last_idx] is not None else 0.0
    cur_atr = atr[last_idx] if atr[last_idx] is not None else cur * 0.025
    atr_pct = (cur_atr / cur * 100.0) if cur else 0.0

    # Determine market meta
    if symbol_req in SYMBOL_META:
        display_name, exchange_ko, market_code, curr_sym = SYMBOL_META[symbol_req]
    else:
        curr = chart_data.get("currency") or "USD"
        curr_sym = "₩" if curr == "KRW" else "$"
        if symbol_req.endswith(".KS") or symbol_req.endswith(".KQ"):
            market_code = "KR"
            exchange_ko = "KRX"
        elif symbol_req.endswith("-USD"):
            market_code = "CRYPTO"
            exchange_ko = "암호화폐"
        else:
            market_code = "US"
            exchange_ko = chart_data.get("exchange") or "US"
        display_name = chart_data.get("shortName") or symbol_req

    # Trend regime vs 100-bar MA (or 20-week equivalent)
    above_ma100 = cur >= cur_ma100
    above_ma20 = cur >= cur_ma20
    ma100_diff_pct = (cur / cur_ma100 - 1.0) * 100.0 if cur_ma100 else 0.0
    ma20_slope_pct = (
        ((ma20[last_idx] / ma20[max(0, last_idx - 5)] - 1.0) * 100.0)
        if (last_idx >= 5 and ma20[last_idx] and ma20[max(0, last_idx - 5)])
        else 0.0
    )

    # Buy / Sell thresholds (different slightly for pullback vs panic regime)
    if above_ma100:
        buy_mode = "눌림 매수(정배열)"
        b_th = {"pb": 12.0, "sk": 22.0, "cci": -100.0, "rsi": 36.0}
    else:
        buy_mode = "패닉 매수(역추세)"
        b_th = {"pb": 2.0, "sk": 15.0, "cci": -130.0, "rsi": 28.0}
    s_th = {"pb": 96.0, "sk": 88.0, "cci": 140.0, "rsi": 75.0}

    buy_checks = [
        {"name": "볼린저 %B", "rule": f"≤ {b_th['pb']:.0f}", "val": round(cur_pb, 1), "hit": cur_pb <= b_th["pb"]},
        {"name": "스토캐스틱 %K", "rule": f"≤ {b_th['sk']:.0f}", "val": round(cur_sk, 1), "hit": cur_sk <= b_th["sk"]},
        {"name": "CCI", "rule": f"≤ {b_th['cci']:.0f}", "val": round(cur_cci, 0), "hit": cur_cci <= b_th["cci"]},
        {"name": "RSI", "rule": f"≤ {b_th['rsi']:.0f}", "val": round(cur_rsi, 1), "hit": cur_rsi <= b_th["rsi"]},
    ]
    sell_checks = [
        {"name": "볼린저 %B", "rule": f"≥ {s_th['pb']:.0f}", "val": round(cur_pb, 1), "hit": cur_pb >= s_th["pb"]},
        {"name": "스토캐스틱 %K", "rule": f"≥ {s_th['sk']:.0f}", "val": round(cur_sk, 1), "hit": cur_sk >= s_th["sk"]},
        {"name": "CCI", "rule": f"≥ +{s_th['cci']:.0f}", "val": round(cur_cci, 0), "hit": cur_cci >= s_th["cci"]},
        {"name": "RSI", "rule": f"≥ {s_th['rsi']:.0f}", "val": round(cur_rsi, 1), "hit": cur_rsi >= s_th["rsi"]},
    ]
    buy_hits = sum(1 for x in buy_checks if x["hit"])
    sell_hits = sum(1 for x in sell_checks if x["hit"])

    # Scan historical buy/sell signals with cooldown
    signals = []
    last_buy_i = -999
    last_sell_i = -999
    for i in range(25, n):
        if None in (bb_pb[i], stoch_k[i], cci[i], rsi[i]):
            continue
        ref_ma = ma100[i] or ma60[i] or closes[i]
        loc_above = closes[i] >= ref_ma
        pb_t = 12.0 if loc_above else 5.0
        sk_t = 22.0 if loc_above else 18.0
        cc_t = -100.0 if loc_above else -120.0
        rs_t = 36.0 if loc_above else 30.0
        b_cnt = (
            (bb_pb[i] <= pb_t)
            + (stoch_k[i] <= sk_t)
            + (cci[i] <= cc_t)
            + (rsi[i] <= rs_t)
        )
        s_cnt = (
            (bb_pb[i] >= 94.0)
            + (stoch_k[i] >= 86.0)
            + (cci[i] >= 130.0)
            + (rsi[i] >= 72.0)
        )
        if b_cnt >= 3 and (i - last_buy_i) >= 15:
            signals.append({"i": i, "d": bars[i]["d"], "t": "BUY", "p": closes[i], "lbl": "매수(눌림)" if loc_above else "매수(패닉)"})
            last_buy_i = i
        elif s_cnt >= 3 and (i - last_sell_i) >= 12:
            signals.append({"i": i, "d": bars[i]["d"], "t": "SELL", "p": closes[i], "lbl": "매도(과열)"})
            last_sell_i = i

    # Price levels (support / entry / target / stop)
    look20_h = max(highs[max(0, n - 20) :])
    look20_l = min(lows[max(0, n - 20) :])
    entry1 = min(cur_bb_l, cur * 0.96) if not above_ma100 else max(cur_bb_l, cur_ma20 * 0.97)
    if entry1 >= cur:
        entry1 = cur * 0.95
    entry2 = entry1 * 0.90
    stop = max(0.01, entry2 - 0.5 * cur_atr)
    target1 = max(cur * 1.03, look20_h * 0.98)
    target2 = max(target1 * 1.025, cur_bb_u)
    if target1 <= entry1:
        target1 = entry1 * 1.12
    if target2 <= target1:
        target2 = target1 * 1.05
    rr = ((target1 - entry1) / max(entry1 - stop, 1e-6)) if entry1 > stop else 1.0
    rr_now = ((target1 - cur) / max(cur - stop, 1e-6)) if cur > stop else 0.0

    # Escape stage (0..4) & Recovery stage (0..3)
    vix_v = (macro_info.get("vix") or {}).get("price") or 18.0
    dxy_v = (macro_info.get("dxy") or {}).get("price") or 103.0
    tnx_v = (macro_info.get("us10y") or {}).get("price") or 4.2
    escape = 0
    if not above_ma100:
        escape += 1
    if not above_ma20:
        escape += 1
    if vix_v >= 22 or dxy_v >= 106 or tnx_v >= 4.8:
        escape += 1
    if cur_rsi < 40 and ma20_slope_pct < -1.0:
        escape += 1
    escape = min(4, escape)

    recovery = 0
    if above_ma20:
        recovery += 1
    if cur_rsi >= 50:
        recovery += 1
    if above_ma100 and ma20_slope_pct > 0:
        recovery += 1

    # 4-perspective scores
    s_trend = clamp(50 + (15 if above_ma100 else -12) + (12 if above_ma20 else -10) + ma20_slope_pct * 3.5)
    s_reversion = clamp(50 + (50 - cur_rsi) * 1.0 + (50 - cur_pb) * 0.35)
    avg_vol20 = sum(vols[max(0, n - 20) :]) / max(1, min(20, n))
    vol_ratio = (vols[last_idx] / avg_vol20) if avg_vol20 > 0 else 1.0
    s_flow = clamp(50 + (chg_pct * 3.0) + (10 if vol_ratio >= 1.2 and chg >= 0 else -5 if vol_ratio >= 1.2 else 0))
    macro_pen = (15 if vix_v >= 22 else 0) + (12 if dxy_v >= 106 else 0) + (12 if tnx_v >= 4.8 else 0)
    s_macro = clamp(72 - macro_pen - (vix_v - 14) * 1.2)

    perspectives = [
        {"name": "추세 추종", "v": round(s_trend), "st": "진입" if s_trend >= 65 else "대기" if s_trend >= 45 else "회피"},
        {"name": "평균 회귀·역발상", "v": round(s_reversion), "st": "진입" if s_reversion >= 68 else "대기" if s_reversion >= 42 else "과열"},
        {"name": "수급·가격행동", "v": round(s_flow), "st": "강세" if s_flow >= 62 else "대기" if s_flow >= 42 else "약세"},
        {"name": "매크로·리스크", "v": round(s_macro), "st": "안정" if s_macro >= 62 else "중립" if s_macro >= 42 else "회피"},
    ]

    overall = round(s_trend * 0.30 + s_reversion * 0.25 + s_flow * 0.20 + s_macro * 0.25)
    if sell_hits >= 3:
        verdict = "과열 · 분할 매도"
        verdict_sub = f"매도 조건 {sell_hits}/4 충족 — 이익 실현 구간"
        verdict_tone = "sell"
        alloc = "≤10%"
    elif buy_hits >= 4:
        verdict = "찐공포 · 분할 매수"
        verdict_sub = f"매수 조건 4/4 충족 — 1차 진입 검토"
        verdict_tone = "buy"
        alloc = "≤30%"
    elif escape >= 3:
        verdict = "방어 · 현금 사수"
        verdict_sub = f"탈출 {escape}단계 — 물타기·추격 금지"
        verdict_tone = "danger"
        alloc = "≤10%"
    elif overall >= 63:
        verdict = "우호적 · 눌림 분할"
        verdict_sub = "추세·거시 우호적 — 20일선 부근 분할"
        verdict_tone = "buy"
        alloc = "≤25%"
    elif overall <= 42:
        verdict = "관망 · 현금 사수"
        verdict_sub = f"탈출 {escape}단계 — 반등 확인 전 대기"
        verdict_tone = "warn"
        alloc = "≤15%"
    else:
        verdict = "관망 · 대기"
        verdict_sub = f"탈출 {escape}단계 · 회복 {recovery}/3"
        verdict_tone = "neutral"
        alloc = "≤15%"

    # Agreement ratio for donut
    wait_cnt = sum(1 for p in perspectives if p["st"] in ("대기", "중립"))
    buy_cnt = sum(1 for p in perspectives if p["st"] in ("진입", "강세", "안정"))
    avoid_cnt = 4 - wait_cnt - buy_cnt
    if wait_cnt >= max(buy_cnt, avoid_cnt):
        agree_label = "대기 (관망)"
        agree_pct = round(max(wait_cnt / 4 * 100, 58))
        agree_desc = f"4개 관점 중 대기 {wait_cnt}개 · 성급한 추격 금지"
    elif buy_cnt > avoid_cnt:
        agree_label = "매수 우위"
        agree_pct = round(buy_cnt / 4 * 100)
        agree_desc = f"4개 관점 중 긍정 {buy_cnt}개 · 분할 접근 유리"
    else:
        agree_label = "방어 (회피)"
        agree_pct = round(avoid_cnt / 4 * 100)
        agree_desc = f"4개 관점 중 경고 {avoid_cnt}개 · 현금 비중 유지"

    # Quick sanity checks
    recent_hi = max(highs[max(0, n - 5) :])
    upper_wick = (bars[last_idx]["h"] - max(bars[last_idx]["o"], bars[last_idx]["c"])) / max(bars[last_idx]["h"] - bars[last_idx]["l"], 1e-6)
    fake_brk = upper_wick > 0.55 and bars[last_idx]["h"] >= look20_h * 0.99
    rebound_pct = (cur / max(look20_l, 1e-6) - 1.0) * 100.0
    avg60 = sum(closes[max(0, n - 60) :]) / max(1, min(60, n))

    def rprice(val):
        if curr_sym == "₩":
            return int(round(val))
        return round(val, 2 if val >= 1 else 4)

    # Compact bars payload (max 250 bars to keep JSON well under 192KB)
    keep = min(n, 250)
    offset = n - keep
    compact_bars = []
    for i in range(offset, n):
        b = bars[i]
        compact_bars.append(
            [
                b["d"],
                rprice(b["o"]),
                rprice(b["h"]),
                rprice(b["l"]),
                rprice(b["c"]),
                b["v"],
                rprice(ma5[i]) if ma5[i] is not None else None,
                rprice(ma20[i]) if ma20[i] is not None else None,
                rprice(ma60[i]) if ma60[i] is not None else None,
                rprice(ma100[i]) if ma100[i] is not None else None,
                rprice(bb_u[i]) if bb_u[i] is not None else None,
                rprice(bb_l[i]) if bb_l[i] is not None else None,
                round(rsi[i], 1) if rsi[i] is not None else None,
            ]
        )

    rel_signals = []
    for s in signals:
        if s["i"] >= offset:
            rel_signals.append({"i": s["i"] - offset, "d": s["d"], "t": s["t"], "p": rprice(s["p"]), "lbl": s["lbl"]})

    # Recent history signals (last 5)
    recent_sigs = list(reversed(signals[-5:]))
    for s in recent_sigs:
        s["p"] = rprice(s["p"])

    return {
        "symbol": symbol_req,
        "name": display_name,
        "exchange": exchange_ko,
        "market": market_code,
        "currency": curr_sym,
        "interval": interval,
        "asOf": bars[last_idx]["d"],
        "price": rprice(cur),
        "prevClose": rprice(prev),
        "chg": rprice(chg),
        "chgPct": round(chg_pct, 2),
        "open": rprice(bars[last_idx]["o"]),
        "high": rprice(bars[last_idx]["h"]),
        "low": rprice(bars[last_idx]["l"]),
        "volume": vols[last_idx],
        "score": overall,
        "verdict": verdict,
        "verdictSub": verdict_sub,
        "verdictTone": verdict_tone,
        "escapeStage": escape,
        "recoveryStage": recovery,
        "alloc": alloc,
        "atrPct": round(atr_pct, 1),
        "buyMode": buy_mode,
        "aboveMa100": above_ma100,
        "ma100": rprice(cur_ma100),
        "ma100DiffPct": round(ma100_diff_pct, 1),
        "buyChecks": buy_checks,
        "sellChecks": sell_checks,
        "buyHits": buy_hits,
        "sellHits": sell_hits,
        "levels": {
            "entry1": rprice(entry1),
            "entry1Pct": round((entry1 / cur - 1.0) * 100.0, 1),
            "entry2": rprice(entry2),
            "entry2Pct": round((entry2 / cur - 1.0) * 100.0, 1),
            "target1": rprice(target1),
            "target1Pct": round((target1 / cur - 1.0) * 100.0, 1),
            "target1FromEntry": round((target1 / entry1 - 1.0) * 100.0, 1),
            "target2": rprice(target2),
            "target2Pct": round((target2 / cur - 1.0) * 100.0, 1),
            "target2FromEntry": round((target2 / entry1 - 1.0) * 100.0, 1),
            "stop": rprice(stop),
            "stopPct": round((stop / cur - 1.0) * 100.0, 1),
            "breakout": rprice(look20_h),
            "breakoutPct": round((look20_h / cur - 1.0) * 100.0, 1),
            "rr": round(rr, 1),
            "rrNow": round(rr_now, 1),
        },
        "perspectives": perspectives,
        "agree": {"label": agree_label, "pct": agree_pct, "desc": agree_desc},
        "checks": [
            {"ok": not fake_brk, "title": "Fake 돌파 주의" if fake_brk else "Fake 돌파 없음", "desc": "긴 윗꼬리 저항 확인 필요" if fake_brk else "최근 윗꼬리로 저항 찍고 밀린 자리가 없습니다"},
            {"ok": rebound_pct >= 3.0, "title": "2차 하락 신호 없음" if rebound_pct >= 3.0 else "하단 지지 테스트 중", "desc": f"최근 저점 대비 {rebound_pct:+.1f}% 위치"},
            {"ok": cur >= avg60, "title": "평균 단가 위" if cur >= avg60 else "평균 단가 아래", "desc": f"60봉 평균 단가 {curr_sym}{rprice(avg60):,} 대비 {(cur/avg60-1)*100:+.1f}%"},
        ],
        "personas": {
            "trend": {
                "title": "추세추종형",
                "fit": round(clamp(s_trend + 10)),
                "when": "이평선 정배열·20일선 상단 돌파 후 거래량 동반 시",
                "entry": f"{curr_sym}{rprice(look20_h):,} 돌파 종가 안착 시 30% 이내",
                "stop": f"{curr_sym}{rprice(cur_ma20):,} 이탈 시 정리",
                "target": f"{curr_sym}{rprice(target2):,} 이상 추세 홀딩",
            },
            "contrarian": {
                "title": "역발상 분할형",
                "fit": round(clamp(s_reversion + 8)),
                "when": "공포·과매도 4개 지표 동시 충족 시",
                "entry": f"1차 {curr_sym}{rprice(entry1):,} · 2차 {curr_sym}{rprice(entry2):,} 분할",
                "stop": f"종가 기준 {curr_sym}{rprice(stop):,} 이탈 시 손절",
                "target": f"{curr_sym}{rprice(target1):,} 1차 분할 익절",
            },
            "defensive": {
                "title": "보수적 방어형",
                "fit": round(clamp(88 if escape >= 2 else 62)),
                "when": "VIX 22↑ · DXY 106↑ · 100일선 이탈 중 하나라도 해당",
                "entry": f"현금 50~60% 유지, {curr_sym}{rprice(entry1):,} 이하에서만 30% 이하 소액",
                "stop": f"진입 시 {curr_sym}{rprice(stop):,}",
                "target": f"{curr_sym}{rprice(target1):,} 부근 분할 청산",
            },
        },
        "warningText": (
            f"100일선({curr_sym}{rprice(cur_ma100):,}) 아래 하락 추세 구간이야. "
            f"눌림 매수 대신 극단 4/4(패닉)만 보는 게 안전해 — 현재 {buy_hits}/4"
            if not above_ma100
            else f"100일선({curr_sym}{rprice(cur_ma100):,}) 위 추세 구간이야. "
            f"눌림 조건 4/4({buy_hits}/4) 또는 지지선 부근 분할만 체크해."
        ),
        "bars": compact_bars,
        "signals": rel_signals,
        "recentSignals": recent_sigs,
    }


def build_bundle(symbol="GOOGL", interval="1d", fng_market="NASDAQ"):
    init_db()
    valid_intervals = {"1d": "2y", "1wk": "5y", "1mo": "10y"}
    if interval not in valid_intervals:
        interval = "1d"
    rng = valid_intervals[interval]
    if fng_market not in FNG_MARKETS:
        fng_market = "NASDAQ"

    fng_sym, fng_lbl = FNG_MARKETS[fng_market]

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        fut_main = ex.submit(fetch_yahoo_chart, symbol, rng, interval, 120)
        fut_macro = {
            k: ex.submit(fetch_yahoo_chart, v[0], "1y" if k in ("kospi", "kosdaq", "nasdaq", "dow", "btc") or v[0] == fng_sym else "1mo", "1d", 180)
            for k, v in MACRO_MAP.items()
        }
        fut_alt = ex.submit(fetch_alt_fng)
        fut_cnn = ex.submit(fetch_cnn_fng)

        main_data = fut_main.result()
        macro_raw = {k: f.result() for k, f in fut_macro.items()}
        alt_data = fut_alt.result()
        cnn_data = fut_cnn.result()

    if not main_data or not main_data.get("bars"):
        return {"ok": False, "error": f"{symbol} 데이터를 불러오지 못했어요."}

    macro_summary = {}
    for k, cd in macro_raw.items():
        s = summarize_macro(k, cd)
        if s:
            macro_summary[k] = s

    stock = analyze_symbol(main_data, interval, macro_summary, symbol)
    if not stock:
        return {"ok": False, "error": "지표 계산에 필요한 봉 데이터가 부족해요."}

    # F&G for requested market
    if fng_market == "CRYPTO":
        fng = build_crypto_fng(alt_data, macro_raw.get("btc"))
    else:
        key_map = {"KOSPI": "kospi", "KOSDAQ": "kosdaq", "NASDAQ": "nasdaq", "DOW": "dow"}
        fng = compute_equity_fng(macro_raw.get(key_map[fng_market]), fng_lbl)

    return {
        "ok": True,
        "watchlist": DEFAULT_WATCHLIST,
        "stock": stock,
        "macro": macro_summary,
        "fng": fng,
        "cnnFng": cnn_data,
        "fngMarket": fng_market,
        "updatedAt": datetime.now(tz=KST).strftime("%H:%M:%S"),
    }


@app.get("/api/load")
def api_load():
    # Keep deterministic cache behavior for initialData
    data = build_bundle("GOOGL", "1d", "NASDAQ")
    if data.get("ok"):
        data.pop("updatedAt", None)
    return jsonify(data)


@app.get("/api/dashboard")
def api_dashboard():
    symbol = (request.args.get("symbol") or "GOOGL").strip().upper()
    interval = (request.args.get("interval") or "1d").strip()
    fng_market = (request.args.get("fng") or "NASDAQ").strip().upper()
    return jsonify(build_bundle(symbol, interval, fng_market))


@app.get("/api/fng")
def api_fng():
    init_db()
    m = (request.args.get("market") or "NASDAQ").strip().upper()
    if m not in FNG_MARKETS:
        m = "NASDAQ"
    sym, lbl = FNG_MARKETS[m]
    if m == "CRYPTO":
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            fa = ex.submit(fetch_alt_fng)
            fb = ex.submit(fetch_yahoo_chart, "BTC-USD", "1y", "1d", 300)
            fng = build_crypto_fng(fa.result(), fb.result())
    else:
        cd = fetch_yahoo_chart(sym, "1y", "1d", 300)
        fng = compute_equity_fng(cd, lbl)
    return jsonify({"ok": True, "market": m, "fng": fng, "cnnFng": fetch_cnn_fng()})


def _search_naver(q):
    items = []
    try:
        r = requests.get(
            f"https://ac.stock.naver.com/ac?q={requests.utils.quote(q)}&target=stock",
            headers=HEADERS,
            timeout=3.2,
        )
        if r.status_code != 200:
            return items
        for it in (r.json().get("items") or [])[:8]:
            code = it.get("code") or ""
            nation = it.get("nationCode") or ""
            tcode = it.get("typeCode") or ""
            name = it.get("name") or code
            if not code:
                continue
            if nation == "KOR":
                suffix = ".KQ" if "KOSDAQ" in tcode.upper() else ".KS"
                sym = f"{code}{suffix}"
                market = "KR"
                short = name if len(name) <= 6 else name[:6]
            elif nation == "USA":
                sym = code.split(".")[0].upper()
                market = "US"
                short = sym
            else:
                continue
            items.append({"symbol": sym, "name": name, "short": short, "market": market, "src": "naver"})
    except Exception:
        pass
    return items


def _search_yahoo(q):
    items = []
    try:
        r = requests.get(
            f"https://query1.finance.yahoo.com/v1/finance/search?q={requests.utils.quote(q)}&quotesCount=6&newsCount=0",
            headers=HEADERS,
            timeout=3.2,
        )
        if r.status_code != 200:
            return items
        for it in (r.json().get("quotes") or [])[:6]:
            sym = it.get("symbol")
            if not sym:
                continue
            market = "KR" if (sym.endswith(".KS") or sym.endswith(".KQ")) else ("CRYPTO" if sym.endswith("-USD") else "US")
            short = sym.replace(".KS", "").replace(".KQ", "").replace("-USD", "")
            items.append({"symbol": sym, "name": it.get("shortname") or it.get("longname") or sym, "short": short, "market": market, "src": "yahoo"})
    except Exception:
        pass
    return items


@app.get("/api/search")
def api_search():
    q = (request.args.get("q") or "").strip()
    cat = (request.args.get("market") or "ALL").strip().upper()
    if not q:
        picks = POPULAR_PICKS if cat == "ALL" else [p for p in POPULAR_PICKS if p["market"] == cat]
        return jsonify({"ok": True, "items": picks, "popular": True})

    ql = q.lower()
    seen = set()
    out = []

    def push(item):
        sym = item["symbol"].upper()
        if sym in seen:
            return
        if cat != "ALL" and item.get("market") != cat:
            return
        seen.add(sym)
        out.append({"symbol": sym, "name": item["name"], "short": item["short"], "market": item["market"]})

    # 1. Local Korean nickname/alias instant match
    for a in ALIAS_DB:
        if (
            ql in a["name"].lower()
            or ql in a["short"].lower()
            or ql in a["symbol"].lower()
            or any(ql in kw or kw in ql for kw in a["kw"])
        ):
            push(a)

    # 2. Parallel Naver (Korean & US in Korean) + Yahoo (global tickers/crypto)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        fn = ex.submit(_search_naver, q)
        fy = ex.submit(_search_yahoo, q)
        for it in fn.result():
            push(it)
        for it in fy.result():
            push(it)

    return jsonify({"ok": True, "items": out[:12], "popular": False})


STATIC_ALLOWED = {"index.html", "manifest.json", "sw.js", "icon-192.png", "icon-512.png"}


@app.get("/")
def serve_root():
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/<path:filename>")
def serve_static(filename):
    if filename in STATIC_ALLOWED:
        return send_from_directory(BASE_DIR, filename)
    return jsonify({"ok": False, "error": "Not found"}), 404
