import html
import json
import math
import re
from datetime import datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

ROOT = Path(__file__).resolve().parents[2]
KST = ZoneInfo("Asia/Seoul")
COUNTRIES = {"KR": "대한민국", "US": "미국", "GB": "영국", "FR": "프랑스", "AU": "호주"}
LANGUAGES = {"KR": "ko", "US": "en", "GB": "en", "FR": "fr", "AU": "en"}
METRICS = [("base_rate", "한국은행 기준금리"), ("inflation", "소비자물가 상승률 · 전년동월비"),
           ("gdp", "실질 GDP 성장률 · 계절조정 전기비"), ("unemployment", "실업률"),
           ("USD", "USD/KRW"), ("EUR", "EUR/KRW"), ("JPY(100)", "100 JPY/KRW"),
           ("CNH", "CNH/KRW"), ("GBP", "GBP/KRW"), ("AUD", "AUD/KRW"),
           ("KOSPI", "코스피 직전 거래일 마감"), ("KOSDAQ", "코스닥 직전 거래일 마감")]

def settings():
    return json.loads((ROOT / "config/settings.json").read_text())

def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"

def number(value):
    try:
        n = float(str(value).replace(",", "").strip())
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None

def cutoff_for(day=None, now=None):
    now = (now or datetime.now(KST)).astimezone(KST)
    day = datetime.strptime(day, "%Y-%m-%d").date() if day else now.date()
    if day > now.date():
        raise ValueError("미래 날짜로 발행할 수 없습니다.")
    return min(datetime.combine(day, time(7), KST), now)

def empty_issue(cutoff, mode="live"):
    return {"schema_version": 1, "date": cutoff.date().isoformat(), "mode": mode,
            "cutoff": cutoff.isoformat(), "generated_at": datetime.now(KST).isoformat(),
            "metrics": [{"id": k, "label": label, "value": None, "unit": "",
                         "as_of": None, "source": None, "source_url": None, "change": None,
                         "change_percent": None, "previous_as_of": None, "method": None}
                        for k, label in METRICS],
            "news": {k: [None] * 5 for k in COUNTRIES}, "diagnostics": []}

def canonical_url(url):
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.password:
        return None
    query = [(k, v) for k, v in parse_qsl(p.query) if not k.startswith("utm_") and k not in {"fbclid", "gclid"}]
    return urlunsplit((p.scheme, p.netloc.lower(), p.path, urlencode(query), ""))

def host_allowed(url, hosts):
    host = urlsplit(url).hostname or ""
    return any(host == h or host.endswith("." + h) for h in hosts)

def plain(text):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text or "")).split())

def parsed_time(text):
    from email.utils import parsedate_to_datetime
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = parsedate_to_datetime(text)
        except (TypeError, ValueError):
            return None
    return dt.astimezone(timezone.utc) if dt.tzinfo else None

def metric(issue, key, **fields):
    row = next(r for r in issue["metrics"] if r["id"] == key)
    row.update(fields)

def diagnostic(issue, source, code):
    # Only controlled codes, never exception text: some APIs put keys in URLs.
    issue["diagnostics"].append({"source": source, "code": code})
