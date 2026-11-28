"""Official numerical sources. All observation times are source times, not fetch times."""
import os
import re
from datetime import timedelta
from urllib.parse import quote, urlencode
from .core import settings, number, metric, diagnostic
from .http import json_request, RemoteError

ECOS = "https://ecos.bok.or.kr/api"
EXIM = "https://oapi.koreaexim.go.kr/site/program/financial/exchangeJSON"
KRX = "https://data-dbg.krx.co.kr/svc/apis/idx"

def ecos_rows(service, suffix="", limit=100):
    key = os.environ.get("ECOS_API_KEY")
    if not key:
        raise RemoteError(401)
    data = json_request(f"{ECOS}/{service}/{quote(key, safe='')}/json/kr/1/{limit}{suffix}")
    if not isinstance(data, dict) or "RESULT" in data:
        raise RemoteError(422)
    rows = data.get(service, {}).get("row")
    if not isinstance(rows, list):
        raise RemoteError(422)
    return rows

def normalize_name(name):
    return re.sub(r"\s+", "", name or "")

def collect_ecos(issue, cutoff, catalog=None):
    try:
        catalog = ecos_rows("KeyStatisticList") if catalog is None else catalog
    except RemoteError:
        diagnostic(issue, "ECOS", "unavailable_or_key_missing")
        return
    aliases = settings()["ecos_aliases"]
    for key in ("base_rate", "inflation", "gdp", "unemployment"):
        matches = [r for r in catalog if normalize_name(r.get("KEYSTAT_NAME")) in
                   {normalize_name(x) for x in aliases[key]}]
        if len(matches) != 1:
            diagnostic(issue, f"ECOS:{key}", "series_not_unambiguously_identified")
            continue
        r = matches[0]
        as_of = str(r.get("CYCLE", ""))
        # Do not guess whether an index is a growth rate.
        if "%" not in r.get("UNIT_NAME", "") or not re.fullmatch(r"\d{4}(Q[1-4]|\d{2}(\d{2})?)", as_of):
            diagnostic(issue, f"ECOS:{key}", "unit_or_period_mismatch")
            continue
        if as_of[:4] > str(cutoff.year) or (len(as_of) == 8 and as_of > cutoff.strftime("%Y%m%d")):
            diagnostic(issue, f"ECOS:{key}", "future_observation")
            continue
        metric(issue, key, value=number(r.get("DATA_VALUE")), unit=r["UNIT_NAME"],
               as_of=as_of, source="한국은행 ECOS · " + r["KEYSTAT_NAME"],
               source_url="https://ecos.bok.or.kr/", method="KeyStatisticList · 최신 공표치, 수집 시각 기준")
    # The top-100 list may expose CPI as an index. Derive YoY only from the SAME series.
    inflation = next(r for r in issue["metrics"] if r["id"] == "inflation")
    if inflation["value"] is None:
        try:
            start = (cutoff - timedelta(days=800)).strftime("%Y%m")
            end = cutoff.strftime("%Y%m")
            rows = ecos_rows("StatisticSearch", f"/901Y009/M/{start}/{end}/0")
            values = {r["TIME"]: r for r in rows if r.get("ITEM_CODE1") == "0"
                      and r.get("ITEM_NAME1") == "총지수" and number(r.get("DATA_VALUE")) is not None}
            for period in sorted(values, reverse=True):
                previous = str(int(period[:4]) - 1) + period[4:]
                if previous not in values:
                    continue
                a, b = values[period], values[previous]
                if a.get("UNIT_NAME") != b.get("UNIT_NAME"):
                    continue
                v, p = number(a["DATA_VALUE"]), number(b["DATA_VALUE"])
                if p and v and "=" in a.get("UNIT_NAME", ""):
                    metric(issue, "inflation", value=round((v / p - 1) * 100, 2), unit="%",
                           as_of=period, source="한국은행 ECOS · 소비자물가지수 총지수",
                           source_url="https://ecos.bok.or.kr/", method=f"901Y009 / 0 · ({period} 지수 {v} ÷ {previous} 지수 {p} − 1) × 100")
                    issue["diagnostics"] = [d for d in issue["diagnostics"]
                                            if not (d.get("source") == "ECOS:inflation"
                                                    and d.get("code") == "series_not_unambiguously_identified")]
                    break
        except (RemoteError, KeyError, TypeError):
            diagnostic(issue, "ECOS:inflation", "cpi_yoy_unavailable")

def collect_fx(issue, cutoff):
    key = os.environ.get("EXIM_API_KEY")
    if not key:
        diagnostic(issue, "EXIM", "key_missing")
        return
    snapshots = []
    try:
        # The 07:00 issue always starts with yesterday; today's later fixing is excluded.
        for offset in range(1, settings()["fx_lookback_days"] + 1):
            day = (cutoff - timedelta(days=offset)).date()
            rows = json_request(EXIM + "?" + urlencode({"authkey": key, "searchdate": day.strftime("%Y%m%d"), "data": "AP01"}))
            if rows is None or rows == []:
                continue
            if not isinstance(rows, list) or any(str(r.get("result")) != "1" for r in rows):
                raise RemoteError(422)
            data = {r.get("cur_unit"): number(r.get("deal_bas_r")) for r in rows}
            if any(data.get(k) is not None for k in ("USD", "EUR", "JPY(100)", "CNH", "GBP", "AUD")):
                snapshots.append((day.isoformat(), data))
            if len(snapshots) == 2:
                break
    except RemoteError:
        diagnostic(issue, "EXIM", "request_failed")
    if not snapshots:
        diagnostic(issue, "EXIM", "no_verified_fixing")
        return
    date, latest = snapshots[0]
    for code in ("USD", "EUR", "JPY(100)", "CNH", "GBP", "AUD"):
        val = latest.get(code)
        if val is None:
            continue
        p = snapshots[1][1].get(code) if len(snapshots) > 1 else None
        metric(issue, code, value=val, unit="원", as_of=date, source="한국수출입은행 · 매매기준율",
               source_url="https://www.koreaexim.go.kr/ir/HPHKIR020M01?apino=2&viewtype=C",
               change=round(val - p, 4) if p is not None else None,
               change_percent=round((val / p - 1) * 100, 4) if p else None,
               previous_as_of=snapshots[1][0] if p is not None else None,
               method="최근 고시일과 그 직전 확인 고시일 비교 · 실시간 환율 아님")

def collect_market(issue, cutoff):
    key = os.environ.get("KRX_API_KEY")
    if not key:
        diagnostic(issue, "KRX", "key_missing")
        return
    for code, api, accepted in (("KOSPI", "kospi_dd_trd", {"코스피", "KOSPI"}),
                                ("KOSDAQ", "kosdaq_dd_trd", {"코스닥", "KOSDAQ"})):
        found = []
        try:
            for offset in range(1, settings()["market_lookback_days"] + 1):
                day = (cutoff - timedelta(days=offset)).strftime("%Y%m%d")
                data = json_request(f"{KRX}/{api}?basDd={day}", headers={"AUTH_KEY": key})
                rows = data.get("OutBlock_1") if isinstance(data, dict) else None
                if not isinstance(rows, list):
                    raise RemoteError(422)
                matches = [r for r in rows if r.get("IDX_NM") in accepted and r.get("BAS_DD") == day
                           and number(r.get("CLSPRC_IDX")) is not None]
                if len(matches) == 1:
                    found.append((day, matches[0]))
                if len(found) == 2:
                    break
        except RemoteError:
            diagnostic(issue, f"KRX:{code}", "request_failed_or_not_approved")
        if not found:
            diagnostic(issue, f"KRX:{code}", "no_verified_close")
            continue
        date, row = found[0]
        v = number(row["CLSPRC_IDX"])
        p = number(found[1][1]["CLSPRC_IDX"]) if len(found) > 1 else None
        metric(issue, code, value=v, unit="pt", as_of=f"{date[:4]}-{date[4:6]}-{date[6:]} 마감",
               source="한국거래소 KRX · 일별 종가", source_url="https://openapi.krx.co.kr/",
               change=round(v - p, 2) if p is not None else None,
               change_percent=round((v / p - 1) * 100, 2) if p else None,
               previous_as_of=found[1][0] if p is not None else None,
               method=f"{api} · 요청일과 응답 기준일 일치 확인 · 최근 확인된 거래일")
