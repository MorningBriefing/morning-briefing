"""Collect and describe the two configured official sources without news/LLM/PAT."""
import csv
import io
import json
import os
import statistics
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from .core import KST, dump, number, empty_issue
from .collectors import ecos_rows, collect_ecos, EXIM
from .http import json_request, RemoteError

CURRENCIES = ("USD", "EUR", "JPY(100)", "CNH", "GBP", "AUD")

def safe_series(rows, item_code, item_name=None):
    result = []
    for r in rows:
        value = number(r.get("DATA_VALUE"))
        if (r.get("ITEM_CODE1") != item_code or value is None or not r.get("TIME")
                or (item_name is not None and r.get("ITEM_NAME1") != item_name)):
            continue
        result.append({"period": r["TIME"], "value": value, "unit": r.get("UNIT_NAME", ""),
                       "item": r.get("ITEM_NAME1", ""), "source": "한국은행 ECOS"})
    return sorted(result, key=lambda x: x["period"])

def summarize_series(rows):
    if not rows:
        return None
    # A base-year or unit change is not a comparable time series.
    latest_unit = rows[-1]["unit"]
    rows = [r for r in rows if r["unit"] == latest_unit]
    values = [r["value"] for r in rows]
    first, last = rows[0], rows[-1]
    return {"start": first["period"], "end": last["period"], "observations": len(rows),
            "first": first["value"], "latest": last["value"], "change": round(last["value"]-first["value"], 6),
            "minimum": min(values), "maximum": max(values), "mean": round(statistics.mean(values), 6), "unit": latest_unit}

def fx_day(day, key):
    try:
        rows = json_request(EXIM + "?" + urlencode({"authkey": key, "searchdate": day.strftime("%Y%m%d"), "data": "AP01"}))
        if not rows:
            return day.isoformat(), [], None
        if not isinstance(rows, list) or any(str(r.get("result")) != "1" for r in rows):
            return day.isoformat(), [], "authentication_or_provider_error"
        clean = [{"date": day.isoformat(), "currency": r["cur_unit"], "value": number(r.get("deal_bas_r")),
                  "unit": "원", "source": "한국수출입은행 매매기준율"} for r in rows
                 if r.get("cur_unit") in CURRENCIES and number(r.get("deal_bas_r")) is not None]
        return day.isoformat(), clean, None
    except (RemoteError, TypeError, KeyError):
        return day.isoformat(), [], "request_failed"

def fx_analysis(rows):
    result = []
    for code in CURRENCIES:
        data = sorted([r for r in rows if r["currency"] == code], key=lambda x:x["date"])
        if not data:
            result.append({"currency": code, "latest": None})
            continue
        latest = data[-1]
        previous = data[-2] if len(data)>1 else None
        value = latest["value"]
        result.append({"currency": code, "latest": value, "as_of": latest["date"],
                       "previous_as_of": previous["date"] if previous else None,
                       "change": round(value-previous["value"], 4) if previous else None,
                       "change_percent": round((value/previous["value"]-1)*100, 4) if previous and previous["value"] else None,
                       "window": summarize_series([{"period":r["date"],"value":r["value"],"unit":"원"} for r in data])})
    return result

def collect(now=None, days=45):
    now = now or datetime.now(KST)
    days = max(2, min(days, 90))
    issue = empty_issue(now)
    result = {"schema_version":1, "kind":"official-sources-only", "collected_at":now.isoformat(),
              "date":now.date().isoformat(), "source_commit":os.environ.get("GITHUB_SHA"),
              "sources":{}, "macro":[], "ecos_catalog":[], "rate_history":[], "cpi_history":[],
              "fx_history":[], "fx":[], "diagnostics":[]}
    ecos_state = {"key_present":bool(os.environ.get("ECOS_API_KEY")),"available":False,"records":0}
    result["sources"]["ECOS"] = ecos_state
    if ecos_state["key_present"]:
        try:
            catalog = ecos_rows("KeyStatisticList", limit=100)
            result["ecos_catalog"] = catalog
            ecos_state.update(available=bool(catalog),records=len(catalog))
            collect_ecos(issue, now, catalog=catalog)
            if not catalog:
                ecos_state["error"]="empty_catalog"
        except RemoteError as error:
            ecos_state["error"] = f"api_error_{error.status}"
        # Independent requests can still succeed when an individual ECOS service fails.
        for label, suffix, item, name, max_rows in [
            ("rate_history",f"/722Y001/D/{(now-timedelta(days=366)).strftime('%Y%m%d')}/{now.strftime('%Y%m%d')}/0101000","0101000",None,1000),
            ("cpi_history",f"/901Y009/M/{(now-timedelta(days=1100)).strftime('%Y%m')}/{now.strftime('%Y%m')}/0","0","총지수",100)]:
            try:
                result[label] = safe_series(ecos_rows("StatisticSearch",suffix,limit=max_rows),item,name)
            except RemoteError as error:
                result["diagnostics"].append({"source":"ECOS","series":label,"error":f"api_error_{error.status}"})
    result["macro"] = issue["metrics"][:4]
    result["diagnostics"].extend(issue["diagnostics"])
    result["rate_analysis"] = summarize_series(result["rate_history"])
    result["cpi_analysis"] = summarize_series(result["cpi_history"])
    exim_state = {"key_present":bool(os.environ.get("EXIM_API_KEY")),"available":False,"records":0}
    result["sources"]["EXIM"] = exim_state
    if exim_state["key_present"]:
        offset = 0 if now.hour>=11 else 1
        dates = [(now-timedelta(days=i)).date() for i in range(offset,offset+days)]
        with ThreadPoolExecutor(max_workers=4) as pool:
            responses=list(pool.map(lambda d:fx_day(d,os.environ["EXIM_API_KEY"]),dates))
        errors={error for _,_,error in responses if error}
        result["fx_history"] = sorted([r for _,rows,_ in responses for r in rows],key=lambda x:(x["date"],x["currency"]))
        exim_state.update(available=bool(result["fx_history"]),records=len(result["fx_history"]),
                          requested_calendar_days=days,failed_requests=sum(bool(e) for _,_,e in responses))
        if errors:
            exim_state["errors"] = sorted(errors)
    result["fx"] = fx_analysis(result["fx_history"])
    result["usable"] = any(r["available"] for r in result["sources"].values())
    result["both_sources_available"] = all(r["available"] for r in result["sources"].values())
    return result

def display(value, signed=False):
    if value is None: return ""
    return (f"{value:+,.4f}" if signed else f"{value:,.4f}").rstrip("0").rstrip(".") if isinstance(value,(float,int)) else str(value)

def markdown(data):
    lines=["# ECOS·수출입은행 공식자료 수집·분석", "", f"수집 완료: {data['collected_at']}", "",
           "확인된 관측치의 기술통계입니다. 전망·인과 추정·투자의견은 포함하지 않습니다. 빈칸은 미확인 값입니다.", "",
           "## 인증키와 실제 사용 여부", "", "| 출처 | 키 전달됨 | 실제 자료 수신 | 수신 행 수 |", "|---|---|---|---|"]
    for name,s in data["sources"].items():
        lines.append(f"| {name} | {'예' if s['key_present'] else '아니오'} | {'성공' if s['available'] else '미확인'} | {s['records']} |")
    lines += ["", "키가 전달되었다는 사실과 실제 API 인증·조회 성공은 구분합니다. 키 값은 저장하거나 출력하지 않았습니다.", "",
              "## 핵심 경제지표", "", "| 지표 | 확인값 | 단위 | 기준 시점 | 출처·산출 기준 |", "|---|---|---|---|---|"]
    for r in data["macro"]:
        lines.append(f"| {r['label']} | {display(r['value'])} | {r['unit']} | {r['as_of'] or ''} | {r['source'] or ''}; {r['method'] or ''} |")
    lines += ["", "출처: [한국은행 ECOS](https://ecos.bok.or.kr/). 최신 공표치의 기준 기간을 표시했으며 실시간 수치가 아닙니다.", "",
              "## 환율과 직전 확인 고시일 대비", "", "| 통화 | 매매기준율(원) | 고시일 | 직전 확인일 | 차이(원) | 변화율(%) |", "|---|---|---|---|---|---|"]
    for r in data["fx"]:
        lines.append(f"| {r['currency']} | {display(r.get('latest'))} | {r.get('as_of','')} | {r.get('previous_as_of','')} | {display(r.get('change'),True)} | {display(r.get('change_percent'),True)} |")
    lines += ["", "JPY는 100엔 기준, CNH는 역외 위안화입니다. 전일 대비는 달력 전일이 아닌 직전 확인 고시일 대비입니다.",
              "출처: [한국수출입은행 환율 API](https://www.koreaexim.go.kr/ir/HPHKIR020M01?apino=2&viewtype=C).", "",
              "## 조회 구간의 환율 기술통계", "", "| 통화 | 구간 시작 | 구간 끝 | 관측일 수 | 구간 변화(원) | 최솟값(원) | 최댓값(원) | 평균(원) |", "|---|---|---|---|---|---|---|---|"]
    for r in data["fx"]:
        w=r.get("window")
        if w:
            lines.append(f"| {r['currency']} | {w['start']} | {w['end']} | {w['observations']} | {display(w['change'],True)} | {display(w['minimum'])} | {display(w['maximum'])} | {display(w['mean'])} |")
    lines += ["", "실제로 수신된 날짜만 계산했습니다. 누락일을 보간하지 않았으며 통화별 유효 관측일 수는 다를 수 있습니다.", "",
              "## 기준금리와 소비자물가지수 시계열", ""]
    for name,key in [("기준금리","rate_analysis"),("소비자물가지수 총지수","cpi_analysis")]:
        w=data[key]
        if w:
            unit="%p" if name=="기준금리" else "지수 포인트"
            lines.append(f"- {name}: {w['start']}~{w['end']}, {w['observations']}개 관측. 시작 {display(w['first'])}, 끝 {display(w['latest'])}, 구간 차이 {display(w['change'],True)} {unit}. 원자료 단위: {w['unit']}.")
        else: lines.append(f"- {name}: 확인된 시계열 없음.")
    lines += ["", "CPI 지수의 구간 차이를 물가상승률로 해석하지 않습니다. 물가상승률은 핵심 경제지표의 전년동월비 값을 참고합니다.", "",
              "## 제공 범위와 한계", "", "- ECOS 핵심통계 원자료와 기준금리·CPI 시계열, 수출입은행 6개 통화의 최근 달력일 구간을 저장했습니다.",
              "- KRX·기사 요약 키가 아직 없으므로 주가지수·국가별 기사 요약은 이번 보고서에 포함하지 않습니다.",
              "- 이 결과는 두 공식자료 수집 시험이며, 전체 뉴스 브리핑의 실발행 승인이나 날짜별 저장소 생성 시험을 대신하지 않습니다."]
    return "\n".join(lines)+"\n"

def html_report(data):
    # A standalone report keeps offline preview and sharing independent of a CDN.
    blocks=[]; table=False; head=True
    for line in markdown(data).splitlines():
        if line.startswith('|'):
            cells=[x.strip() for x in line.strip('|').split('|')]
            if all(set(x)<=set('-: ') for x in cells):
                continue
            if not table:
                blocks.append('<div class="table"><table>'); table=True; head=True
            tag='th' if head else 'td'
            blocks.append('<tr>'+''.join(f'<{tag}>'+escape(x)+f'</{tag}>' for x in cells)+'</tr>')
            head=False
            continue
        if table:
            blocks.append('</table></div>'); table=False
        if line.startswith('# '): blocks.append('<h1>'+escape(line[2:])+'</h1>')
        elif line.startswith('## '): blocks.append('<h2>'+escape(line[3:])+'</h2>')
        elif line: blocks.append('<p>'+escape(line)+'</p>')
    if table: blocks.append('</table></div>')
    style='body{font:16px/1.75 system-ui,sans-serif;background:#f4f8fa;color:#122c3a;margin:0}main{max-width:1240px;margin:auto;padding:32px 24px}h1{background:#102e3e;color:#fff;padding:28px;border-radius:12px}h2{margin-top:40px}table{width:100%;border-collapse:collapse;background:white;font-size:14px}th,td{text-align:left;padding:12px;border:1px solid #d7e2e8;vertical-align:top}th{background:#e4f3ef}.table{overflow:auto}p{overflow-wrap:anywhere}'
    return '<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>공식 경제자료 수집·분석</title><style>'+style+'</style></head><body><main>'+''.join(blocks)+'</main></body></html>'

def csv_text(rows):
    if not rows: return ""
    output=io.StringIO(newline="")
    fields=list(dict.fromkeys(key for row in rows for key in row))
    writer=csv.DictWriter(output,fieldnames=fields)
    writer.writeheader(); writer.writerows(rows)
    return output.getvalue()

def write_report(data,out):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    for key in ("rate_history","cpi_history","fx_history","ecos_catalog","macro","fx"):
        (out/f"{key}.csv").write_text(csv_text(data[key]),encoding="utf-8-sig")
    (out/"snapshot.json").write_text(dump(data),encoding="utf-8")
    (out/"analysis.md").write_text(markdown(data),encoding="utf-8")
    (out/"index.html").write_text(html_report(data),encoding="utf-8")
