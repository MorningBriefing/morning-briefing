from datetime import datetime
from html import escape
from .core import ROOT, COUNTRIES, KST, settings
from .verify import validate, digest

def site_url():
    cfg = settings()
    org, name = cfg["organization"].lower(), cfg["hub_repository"]
    return f"https://{org}.github.io/" + ("" if name.lower() == org + ".github.io" else name + "/")

def esc(value):
    return escape(str(value), quote=True) if value is not None else ""

def fmt(value, signed=False):
    return (f"{value:+,.2f}" if signed else f"{value:,.2f}") if value is not None else ""

def source(row):
    if not row.get("source"):
        return ""
    return f'<a href="{esc(row["source_url"])}" target="_blank" rel="noopener noreferrer">{esc(row["source"])}</a>'

def reference(row):
    return f'<div class="meta">기준 {esc(row["as_of"])}<br>{source(row)}</div>' if row.get("value") is not None else '<div class="meta" aria-label="확인된 값 없음"></div>'

def stories(articles, country):
    result = []
    for a in articles:
        if a is None:
            result.append('<article class="story empty" aria-label="확인된 기사 없음"></article>')
            continue
        dt = datetime.fromisoformat(a["published_at"]).astimezone(KST).strftime("%Y-%m-%d %H:%M KST")
        result.append(f'''<article class="story"><div class="publisher">{esc(a["publisher"])} · {COUNTRIES[country]}</div>
<h3><a href="{esc(a["url"])}" target="_blank" rel="noopener noreferrer">{esc(a["title_ko"])}</a></h3>
<div class="meta">게시 <time datetime="{esc(a["published_at"])}">{dt}</time></div>
<p lang="{esc(a["language"])}">{esc(a["summary"])}</p>
<div class="basis">{esc(a["summary_basis"])} 기준 요약 · <a href="{esc(a["url"])}" target="_blank" rel="noopener noreferrer">원문 보기</a></div></article>''')
    return '<div class="news-grid">' + "".join(result) + '</div>'

def render(issue, archive=None):
    report = validate(issue)
    archive = archive or []
    cards = []
    for row in issue["metrics"][:4]:
        cards.append(f'''<article class="metric"><h3>{esc(row["label"])}</h3>
<div class="value" aria-label="{esc(row['label'])} {fmt(row['value'])}">{fmt(row['value'])}<small>{esc(row['unit']) if row['value'] is not None else ''}</small></div>
{reference(row)}<details><summary>산출 기준</summary>{esc(row.get('method'))}</details></article>''')
    rows = []
    for row in issue["metrics"][4:]:
        delta = fmt(row["change"], True)
        pct = fmt(row["change_percent"], True)
        if pct:
            delta += f" ({pct}%)"
        rows.append(f'''<tr><td>{esc(row['label'])}</td><td class="num empty-cell">{fmt(row['value'])} {esc(row['unit']) if row['value'] is not None else ''}</td>
<td class="num empty-cell">{delta}<div class="meta">{esc(row.get('previous_as_of'))}</div></td>
<td>{reference(row)}<details><summary>산출 기준</summary>{esc(row.get('method'))}</details></td></tr>''')
    archive_links = "".join(f'<li><a href="{site_url()}issues/{esc(x["date"])}/">{esc(x["date"])}</a></li>' for x in archive)
    archive_nav = f'<details><summary>과거호 {len(archive)}개</summary><ul>{archive_links}</ul></details>' if archive else '<span class="subtle">저장된 과거호 없음</span>'
    global_sections = "".join(f'<h2 class="country-heading">{COUNTRIES[k]}<span>본문 요약: {"Français" if k == "FR" else "English"} · {report["articles"][k]}/5건</span></h2>{stories(issue["news"][k], k)}' for k in ("US", "GB", "FR", "AU"))
    demo = '<div class="notice demo">미발행 미리보기 · 실제 수치와 기사를 넣지 않은 화면입니다. 이 파일은 발행할 수 없습니다.</div>' if issue["mode"] == "demo" else ''
    status = '<span class="status">일부 자료 미확인</span>' if report["quality"] == "degraded" else ''
    return f'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="국내 경제지표와 세계 경제 뉴스를 출처와 함께 전하는 아침 경제 브리핑">
<meta name="briefing-date" content="{issue['date']}"><meta name="briefing-digest" content="{digest(issue)}">
<title>{issue['date']} · Morning Briefing</title><style>{(ROOT / 'web/style.css').read_text()}</style></head><body>
<a href="#main" class="skip">본문으로 이동</a><header><div class="masthead"><div class="topline"><span class="brand">MORNING BRIEFING</span><span class="edition">{issue['date']} · 07:00 SEOUL</span></div>
<h1>하루를 여는 경제 브리핑</h1><p>공표된 지표와 보도된 사실을, 기준 시점과 출처까지.</p></div></header>
<main id="main" class="shell">{demo}<div class="toolbar"><nav role="tablist" aria-label="브리핑 구분">
<button id="tab-domestic" type="button" role="tab" aria-selected="true" aria-controls="domestic">국내</button>
<button id="tab-global" type="button" role="tab" aria-selected="false" aria-controls="global" tabindex="-1">글로벌</button></nav>
<div class="archive-nav"><a href="{site_url()}">최신호</a>{archive_nav}</div></div>
<div class="notice">빈칸은 확인되지 않은 자료입니다. 환율·주가지수는 최근 확인된 고시일·거래일 기준이며, 전일 대비는 직전 확인일과 비교합니다. 모든 시각은 별도 표시가 없으면 한국 시간입니다. {status}</div>
<section id="domestic" role="tabpanel" aria-labelledby="tab-domestic"><div class="section-title"><h2>한국 경제의 현재</h2><span>관측치의 기준 기간은 지표별 표시</span></div>
<div class="metrics">{''.join(cards)}</div><div class="section-title"><h2>환율과 주식시장</h2><span>JPY는 100엔 기준 · 환율 단위: 원</span></div>
<div class="table-scroll"><table><thead><tr><th scope="col">지표</th><th scope="col">확인값</th><th scope="col">전일 대비 · 비교일</th><th scope="col">기준 시점 · 출처</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<div class="section-title"><h2>국내 경제 뉴스</h2><span>서로 다른 언론사 · {report['articles']['KR']}/5건</span></div>{stories(issue['news']['KR'], 'KR')}</section>
<section id="global" role="tabpanel" aria-labelledby="tab-global">{global_sections}</section>
<footer><p>뉴스 마감: {esc(issue['cutoff'])} · 수집 완료: {esc(issue['generated_at'])}<br>
수치는 수집 시점에 확인된 공식 공표치입니다. RSS 발췌문을 근거로 요약하며, 원문 전체를 읽은 요약이 아닙니다. 전망·투자의견은 편집 정책에 따라 제외합니다.</p>
<p>출처·시각·요약 검증을 통과하지 못한 자료는 비워 둡니다. 자동 분류와 번역에는 한계가 있으므로 원문을 함께 확인하세요.</p>
<div class="hash">발행 내용 확인값: {digest(issue)}</div></footer></main><script>{(ROOT / 'web/tabs.js').read_text()}</script></body></html>'''
