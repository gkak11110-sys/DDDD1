import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import feedparser
import yfinance as yf
from deep_translator import GoogleTranslator

KST = timezone(timedelta(hours=9))
OUTPUT_FILE = "news_risk.json"
MAX_AGE_HOURS = 48

# 1. 수집 소스 설정 (100% 무료, API 키 불필요)
RSS_QUERIES = [
    # 한국어: 국내 거시·반도체 핵심
    {"query": "반도체 관세 OR 수출규제 OR 삼성전자 OR SK하이닉스", "lang": "ko", "gl": "KR", "ceid": "KR:ko"},
    {"query": "연준 금리 OR 미국 증시 OR 나스닥 OR 환율 급등", "lang": "ko", "gl": "KR", "ceid": "KR:ko"},
    # 영어: 미국 반도체 밸류체인·거시 속보
    {"query": "NVIDIA OR TSMC OR ASML OR semiconductor tariff OR export control", "lang": "en", "gl": "US", "ceid": "US:en"},
    {"query": "Federal Reserve rate OR inflation OR recession OR chip ban", "lang": "en", "gl": "US", "ceid": "US:en"},
]

YF_TICKERS = ["NVDA", "TSM", "ASML", "AMD", "MU", "AVGO", "INTC"]

# 2. 카테고리별 리스크 키워드 사전 (가중치: 양수 = 위험, 음수 = 완화/호재)
RISK_DICT = {
    "macro": {
        "name": "거시·금리",
        "ko": {
            "금리 인상": 18, "매파": 14, "스태그플레이션": 22, "경기 침체": 20, "침체 우려": 18,
            "인플레이션 재점화": 18, "물가 쇼크": 18, "국채금리 급등": 15, "환율 급등": 14,
            "유가 급등": 12, "긴축": 12, "금리 동결 우려": 10, "파월 경고": 16,
            "금리 인하": -12, "물가 둔화": -10, "연착륙": -10, "비둘기파": -10,
        },
        "en": {
            "rate hike": 18, "hawkish": 14, "stagflation": 22, "recession": 20,
            "inflation surge": 18, "hotter than expected": 16, "yield spike": 15,
            "higher for longer": 15, "fed warning": 16, "tightening": 12,
            "rate cut": -12, "cooling inflation": -10, "soft landing": -10, "dovish": -10,
        },
    },
    "policy": {
        "name": "관세·규제",
        "ko": {
            "관세 부과": 22, "보복 관세": 22, "관세 폭탄": 22, "관세": 14,
            "수출 규제": 20, "수출 통제": 20, "대중 제재": 18, "반도체 제재": 20,
            "보조금 폐지": 18, "칩스법 폐지": 18, "전쟁": 20, "지정학": 14, "공급망 차질": 18,
            "규제 완화": -14, "관세 유예": -14, "관세 면제": -16, "제재 완화": -14,
        },
        "en": {
            "tariff": 16, "export control": 20, "chip ban": 22, "sanction": 18,
            "trade war": 20, "restriction": 15, "blacklisted": 18, "geopolitical": 14,
            "supply chain disruption": 18, "antitrust": 14, "probe": 12, "investigation": 12,
            "tariff exemption": -16, "tariff pause": -14, "ease restriction": -14,
        },
    },
    "semi": {
        "name": "반도체·실적",
        "ko": {
            "어닝 쇼크": 22, "실적 쇼크": 22, "실적 하회": 18, "가이던스 하향": 20,
            "목표가 하향": 14, "투자의견 하향": 16, "재고 과잉": 16, "감산": 14,
            "수율 저하": 18, "수율 문제": 18, "발주 취소": 20, "납품 지연": 16,
            "AI 거품": 16, "고점 논란": 14, "급락": 15, "폭락": 18, "매도세": 12, "적자": 15,
            "어닝 서프라이즈": -16, "실적 상회": -14, "사상 최대": -12, "대규모 수주": -14,
            "목표가 상향": -12, "급등": -10, "돌파": -8,
        },
        "en": {
            "earnings miss": 22, "guidance cut": 22, "lowered outlook": 20, "downgrade": 16,
            "oversupply": 16, "inventory glut": 16, "yield issue": 18, "delay": 14,
            "order cut": 20, "ai bubble": 16, "sell-off": 15, "selloff": 15,
            "plunge": 18, "slump": 15, "tumble": 15, "crash": 20, "weak demand": 18,
            "earnings beat": -14, "raises guidance": -16, "upgrade": -12, "record revenue": -14,
            "strong demand": -12, "rally": -10, "surge": -10,
        },
    },
}

# 부정 문맥 완화 표현 (예: "관세 우려 해소", "avoid recession")
RELIEF_MODIFIERS = {
    "ko": ["우려 해소", "우려 완화", "피했다", "철회", "면제", "유예", "기각", "축소", "벗어나"],
    "en": ["fears ease", "ease concerns", "avoid", "exempt", "delay tariff", "pause tariff", "dismiss", "rebound"],
}

# 종목 자동 태깅 사전 (DDDD1 핵심 밸류체인 기준)
TICKER_KEYWORDS = {
    "삼성전자": ["삼성전자", "samsung"],
    "SK하이닉스": ["하이닉스", "sk hynix", "hynix"],
    "NVIDIA": ["엔비디아", "nvidia", "nvda"],
    "TSMC": ["tsmc", "대만 반도체"],
    "ASML": ["asml"],
    "AMD": ["amd"],
    "마이크론": ["마이크론", "micron"],
    "브로드컴": ["브로드컴", "broadcom", "avgo"],
    "인텔": ["인텔", "intel"],
    "한미반도체": ["한미반도체"],
}

# 금융 번역 후처리 사전 (직역 교정)
FINANCE_GLOSSARY = {
    "매파적인": "매파적(긴축 선호)",
    "비둘기파적인": "비둘기파적(완화 선호)",
    "지침을 낮추": "가이던스(실적 전망)를 하향",
    "지침 하향": "가이던스 하향",
    "지침을 높": "가이던스를 상향",
    "수익률 곡선": "국채금리 곡선",
    "칩 금지": "반도체 수출 금지",
    "칩 주식": "반도체주",
    "판매 중단": "매도세",
}


def normalize_key(title: str) -> str:
    cleaned = re.sub(r"\s*[-|–]\s*[^-|–]+$", "", title)  # 언론사 접미사 제거
    cleaned = re.sub(r"[^a-zA-Z0-9가-힣]", "", cleaned.lower())
    return cleaned[:45]


def clean_title(title: str) -> str:
    title = re.sub(r"[\r\n\t]+", " ", title or "").strip()
    return re.sub(r"\s+", " ", title)


def fetch_google_rss() -> list[dict]:
    items = []
    cutoff = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)

    for cfg in RSS_QUERIES:
        url = (
            f"https://news.google.com/rss/search?q={quote(cfg['query'])}"
            f"&hl={cfg['lang']}&gl={cfg['gl']}&ceid={cfg['ceid']}"
        )
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:25]:
                pub_dt = datetime.now(timezone.utc)
                if getattr(entry, "published_parsed", None):
                    pub_dt = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                if pub_dt < cutoff:
                    continue

                source = ""
                if hasattr(entry, "source") and hasattr(entry.source, "title"):
                    source = entry.source.title

                items.append({
                    "title": clean_title(entry.get("title", "")),
                    "link": entry.get("link", ""),
                    "source": source or "Google News",
                    "lang": cfg["lang"],
                    "published_utc": pub_dt,
                })
        except Exception as e:
            print(f"[WARN] RSS 수집 실패 ({cfg['query']}): {e}")
    return items


def fetch_yfinance_news() -> list[dict]:
    items = []
    cutoff = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)

    for sym in YF_TICKERS:
        try:
            raw_news = yf.Ticker(sym).news or []
            for entry in raw_news[:8]:
                # yfinance 0.2.50+ 신규 스키마와 구버전 스키마 모두 대응
                content = entry.get("content") if isinstance(entry.get("content"), dict) else entry
                title = clean_title(content.get("title", ""))
                if not title:
                    continue

                link = ""
                if isinstance(content.get("canonicalUrl"), dict):
                    link = content["canonicalUrl"].get("url", "")
                elif isinstance(content.get("clickThroughUrl"), dict):
                    link = content["clickThroughUrl"].get("url", "")
                else:
                    link = content.get("link", "")

                pub_dt = datetime.now(timezone.utc)
                if content.get("pubDate"):
                    try:
                        pub_dt = datetime.fromisoformat(content["pubDate"].replace("Z", "+00:00"))
                    except ValueError:
                        pass
                elif content.get("providerPublishTime"):
                    pub_dt = datetime.fromtimestamp(content["providerPublishTime"], tz=timezone.utc)

                if pub_dt < cutoff:
                    continue

                provider = content.get("provider", {})
                source = provider.get("displayName", "Yahoo Finance") if isinstance(provider, dict) else content.get("publisher", "Yahoo Finance")

                items.append({
                    "title": title,
                    "link": link,
                    "source": source,
                    "lang": "en",
                    "published_utc": pub_dt,
                })
        except Exception as e:
            print(f"[WARN] yfinance 뉴스 수집 실패 ({sym}): {e}")
    return items


def analyze_article(article: dict) -> dict:
    text = article["title"].lower()
    lang = article["lang"]

    cat_scores = {"macro": 0, "policy": 0, "semi": 0}
    matched_keywords = []

    for cat_key, cat_data in RISK_DICT.items():
        for kw, weight in cat_data[lang].items():
            if kw in text:
                cat_scores[cat_key] += weight
                matched_keywords.append((kw, weight))

    raw_score = sum(cat_scores.values())

    # 부정 키워드가 잡혔더라도 완화 표현이 동반되면 리스크를 60% 감쇄
    if raw_score > 0 and any(mod in text for mod in RELIEF_MODIFIERS[lang]):
        raw_score = int(raw_score * 0.4)
        for k in cat_scores:
            if cat_scores[k] > 0:
                cat_scores[k] = int(cat_scores[k] * 0.4)

    # 관련 종목 태깅
    tickers = [
        name for name, aliases in TICKER_KEYWORDS.items()
        if any(alias in text for alias in aliases)
    ]

    # 대표 카테고리 선정
    primary_cat = max(cat_scores, key=lambda k: abs(cat_scores[k]))
    if cat_scores[primary_cat] == 0:
        primary_cat = "general"

    sentiment = "risk" if raw_score >= 10 else ("positive" if raw_score <= -10 else "neutral")

    return {
        **article,
        "risk_score": raw_score,
        "cat_scores": cat_scores,
        "category": primary_cat,
        "sentiment": sentiment,
        "keywords": [k for k, _ in matched_keywords[:4]],
        "tickers": tickers,
    }


def apply_glossary(text: str) -> str:
    for wrong, fixed in FINANCE_GLOSSARY.items():
        text = text.replace(wrong, fixed)
    return text


def batch_translate_en_to_ko(titles: list[str]) -> list[str]:
    if not titles:
        return []

    translator = GoogleTranslator(source="en", target="ko")
    results = []
    chunk, chunk_len = [], 0

    def flush(batch: list[str]) -> list[str]:
        if not batch:
            return []
        joined = "\n".join(batch)
        try:
            translated = translator.translate(joined)
            lines = [line.strip() for line in translated.split("\n")]
            if len(lines) == len(batch):
                return [apply_glossary(line) for line in lines]
        except Exception as e:
            print(f"[WARN] 배치 번역 실패, 개별 번역 폴백 실행: {e}")

        # 줄 수가 어긋나거나 배치 실패 시 개별 번역 폴백 (최후엔 원문 유지)
        fallback = []
        for item in batch:
            try:
                time.sleep(0.25)
                fallback.append(apply_glossary(translator.translate(item)))
            except Exception:
                fallback.append(item)
        return fallback

    for title in titles:
        if chunk_len + len(title) > 3000 and chunk:
            results.extend(flush(chunk))
            chunk, chunk_len = [], 0
            time.sleep(0.5)
        chunk.append(title)
        chunk_len += len(title) + 1

    results.extend(flush(chunk))
    return results


def calculate_gauge(raw_sum: float, scale: float) -> int:
    # 0~100 사이로 부드럽게 포화시키는 점수식 (기본 중립선 30)
    score = 30 + (raw_sum / scale) * 70
    return int(max(0, min(100, round(score))))


def get_risk_level(score: int) -> tuple[str, str]:
    if score >= 80:
        return "위험", "#ef4444"
    if score >= 60:
        return "경계", "#f97316"
    if score >= 35:
        return "주의", "#eab308"
    return "안정", "#22c55e"


def build_summary(overall_score: int, cat_gauges: dict, top_risks: list[dict]) -> str:
    top_cat_key = max(cat_gauges, key=lambda k: cat_gauges[k]["score"])
    top_cat_name = cat_gauges[top_cat_key]["name"]
    top_cat_val = cat_gauges[top_cat_key]["score"]

    if overall_score < 35 or not top_risks:
        return "현재 뚜렷한 거시·반도체 돌발 악재는 감지되지 않았으며, 전반적으로 안정적인 뉴스 흐름을 보이고 있습니다."

    top_tickers = []
    for art in top_risks[:5]:
        for t in art["tickers"]:
            if t not in top_tickers:
                top_tickers.append(t)

    ticker_note = f" 특히 {', '.join(top_tickers[:3])} 관련 보도가 집중되고 있습니다." if top_tickers else ""
    return f"현재 가장 큰 위험 요인은 '{top_cat_name}' 부문(위험도 {top_cat_val}점)입니다.{ticker_note} 단기 변동성에 유의하세요."


def main():
    raw_articles = fetch_google_rss() + fetch_yfinance_news()
    if not raw_articles:
        print("[ERROR] 수집된 뉴스가 0건입니다. 기존 news_risk.json을 보존하고 종료합니다.")
        return

    # 중복 제거 (최신 기사 우선)
    raw_articles.sort(key=lambda x: x["published_utc"], reverse=True)
    seen = set()
    unique_articles = []
    for art in raw_articles:
        key = normalize_key(art["title"])
        if not key or key in seen:
            continue
        seen.add(key)
        unique_articles.append(analyze_article(art))

    # 전체 및 카테고리별 위험 점수 집계
    total_raw = sum(a["risk_score"] for a in unique_articles)
    overall_score = calculate_gauge(total_raw, scale=180.0)
    level_label, level_color = get_risk_level(overall_score)

    cat_gauges = {}
    for cat_key, cat_meta in RISK_DICT.items():
        c_sum = sum(a["cat_scores"][cat_key] for a in unique_articles)
        cat_gauges[cat_key] = {
            "name": cat_meta["name"],
            "score": calculate_gauge(c_sum, scale=90.0),
        }

    # 핵심 위험 뉴스(상위 12개) + 핵심 호재 뉴스(상위 5개) 추출
    risk_news = sorted([a for a in unique_articles if a["risk_score"] > 0], key=lambda x: (x["risk_score"], x["published_utc"]), reverse=True)[:12]
    pos_news = sorted([a for a in unique_articles if a["risk_score"] < 0], key=lambda x: (x["risk_score"], x["published_utc"]))[:5]

    # 선별된 영문 기사만 배치 번역 (호출 최소화)
    selected = risk_news + pos_news
    en_targets = [a for a in selected if a["lang"] == "en"]
    translated_titles = batch_translate_en_to_ko([a["title"] for a in en_targets])

    for art, ko_title in zip(en_targets, translated_titles):
        art["title_ko"] = ko_title

    def serialize(art: dict) -> dict:
        return {
            "title_ko": art.get("title_ko", art["title"]),
            "title_orig": art["title"] if art["lang"] == "en" else "",
            "source": art["source"],
            "link": art["link"],
            "published_kst": art["published_utc"].astimezone(KST).strftime("%m/%d %H:%M"),
            "risk_score": art["risk_score"],
            "category": RISK_DICT.get(art["category"], {}).get("name", "일반"),
            "sentiment": art["sentiment"],
            "tickers": art["tickers"],
        }

    # 종목별 리스크 요약 (기존 15개 종목 카드에 경고 배지 붙일 때 사용)
    ticker_alerts = {}
    for ticker in TICKER_KEYWORDS:
        related = [a for a in unique_articles if ticker in a["tickers"]]
        if not related:
            continue
        t_score = sum(a["risk_score"] for a in related)
        status = "위험" if t_score >= 30 else ("주의" if t_score >= 12 else ("호재" if t_score <= -12 else "중립"))
        ticker_alerts[ticker] = {
            "status": status,
            "score": t_score,
            "count": len(related),
            "headline": related[0].get("title_ko", related[0]["title"]),
        }

    payload = {
        "updated_at_kst": datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"),
        "analyzed_count": len(unique_articles),
        "overall": {
            "score": overall_score,
            "level": level_label,
            "color": level_color,
            "summary": build_summary(overall_score, cat_gauges, risk_news),
        },
        "categories": cat_gauges,
        "ticker_alerts": ticker_alerts,
        "top_risks": [serialize(a) for a in risk_news],
        "top_positives": [serialize(a) for a in pos_news],
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"[OK] 총 {len(unique_articles)}건 분석 완료 -> 종합 위험도 {overall_score} ({level_label})")


if __name__ == "__main__":
    main()
