#!/usr/bin/env python3
"""신뢰·정책 페이지와 화면 정리 (AdSense 재심사 준비, 2026-11-30).

  python3 tools/build_site_pages.py

1) 루트 html 의 <!--EDITOR-->…<!--/EDITOR-->, <!--EMAIL-->…<!--/EMAIL--> 를 data/site_config.json 값으로 맞춘다(필명은 한 곳에서).
2) data/site_config.json 의 noindex_pages(나의 레이스·설치·훈련 도구·러닝 약속)를 noindex,follow 로, AdSense 스크립트 없이.
3) courses.html 의 코스 목록(#out)을 data/courses.json 으로 정적 HTML 에 미리 넣는다(JS 가 돌면 같은 자리를 다시 그림).
4) editorial-policy.html(편집·데이터 정책), corrections.html(정정 기록, data/corrections.json)을 about.html 틀로 만든다.
daily_publish.sh 가 static_nav.py 전에 돌린다. 대회 사실은 공식 출처만, 러닝온 자료는 쓰지 않는다.
"""
import html as H, json, os, re, sys, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_config, head_snippets

ROOT = site_config.ROOT
SITE = os.environ.get('SITE_URL', 'https://runwoori.com').rstrip('/')
CFG = site_config.load()
ED = CFG['editor_name']; EMAIL = CFG['contact_email']
WDK = ['월', '화', '수', '목', '금', '토', '일']


def esc(s): return H.escape(str(s or ''), quote=True)
def rd(p): return open(os.path.join(ROOT, p), encoding='utf8').read()
def wr(p, s):
    fp = os.path.join(ROOT, p)
    old = open(fp, encoding='utf8').read() if os.path.exists(fp) else None
    if old != s: open(fp, 'w', encoding='utf8').write(s)


def markers():
    n = 0
    for f in sorted(os.listdir(ROOT)):
        if not f.endswith('.html'): continue
        s = rd(f)
        s2 = re.sub(r'<!--EDITOR-->.*?<!--/EDITOR-->', f'<!--EDITOR-->{esc(ED)}<!--/EDITOR-->', s, flags=re.S)
        s2 = re.sub(r'<!--EMAIL-->.*?<!--/EMAIL-->', f'<!--EMAIL-->{esc(EMAIL)}<!--/EMAIL-->', s2, flags=re.S)
        if s2 != s: wr(f, s2); n += 1
    return n


def noindex_screens():
    done = []
    for p in sorted(site_config.noindex_pages()):
        if not os.path.exists(os.path.join(ROOT, p)): continue
        s = rd(p)
        s2 = re.sub(r'<meta name="robots" content="[^"]*">', '<meta name="robots" content="noindex,follow">', s, count=1)
        s2 = head_snippets.strip_adsense(s2)
        wr(p, s2); done.append(p)
    return done


def courses():
    L = json.load(open(os.path.join(ROOT, 'data', 'courses.json'), encoding='utf8'))
    sep = '<span class="ed-sep">·</span>'
    def km(c):
        if not c.get('kmv'): return ''
        v = f"{c['kmv']:g}"
        return v
    rows = []
    for i, c in enumerate(L):
        k = km(c)
        facts = (f'<span><b>거리</b>{esc(k + "km" + (" (" + c["kmnote"] + ")" if c.get("kmnote") else ""))}</span>' if k else '<span><b>거리</b>공식 자료에 없음</span>')
        if c.get('start'): facts += f'<span><b>출발</b>{esc(c["start"])}</span>'
        if c.get('surface'): facts += f'<span><b>노면</b>{esc(c["surface"])}</span>'
        facts += f'<span><b>출처</b>{esc(c.get("org") or "공식 누리집")}</span>'
        rows.append(f'<article class="ed-course" data-id="{esc(c["id"])}"><span class="ix">{i + 1:02d}</span>'
                    f'<div><h3>{esc(c["name"])}</h3><p class="ed-meta">{esc(c["region"])}{sep + esc(c["area"]) if c.get("area") else ""}{sep + esc(c["type"]) if c.get("type") else ""}</p>'
                    f'<p class="ed-cdesc">{esc(c.get("desc"))}</p><p class="ed-cfacts">{facts}</p>'
                    f'<div class="ed-clinks"><a class="ed-link ed-small" target="_blank" rel="noopener" href="{esc(c["src"])}">공식 안내 ↗</a></div></div>'
                    f'<div class="ed-race-side">{f"<div class=km>{k}<small>km</small></div>" if k else "<span></span>"}</div></article>')
    s = rd('courses.html')
    block = '<!--COURSELIST:START-->' + ''.join(rows) + '<!--COURSELIST:END-->'
    if '<!--COURSELIST:START-->' in s:
        s = re.sub(r'<!--COURSELIST:START-->.*?<!--COURSELIST:END-->', lambda m: block, s, flags=re.S)
    else:
        old = '<div class="ed-list ed-course-grid" id="out" style="border-top:0"></div>'
        assert old in s, 'courses.html #out 를 찾지 못했어요'
        s = s.replace(old, old[:-6] + block + '</div>', 1)
    s = re.sub(r'<b id="count" style="color:var\(--ink\)">\d+</b>', f'<b id="count" style="color:var(--ink)">{len(L)}</b>', s, count=1)
    wr('courses.html', s)
    return len(L)


def shell(path, title, desc, label, h1, lede, prose):
    """about.html 의 head·스크립트 틀을 그대로 쓰고 제목·설명·주소·본문만 바꾼다."""
    s = rd('about.html')
    head = s[:s.index('<body')]
    head = re.sub(r'<title>.*?</title>', f'<title>{esc(title)}</title>', head, count=1, flags=re.S)
    head = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{esc(desc)}">', head, count=1)
    head = re.sub(r'(property="og:title" content=")[^"]*', lambda m: m.group(1) + esc(title), head)
    head = re.sub(r'(property="og:description" content=")[^"]*', lambda m: m.group(1) + esc(desc), head)
    head = re.sub(r'(name="twitter:title" content=")[^"]*', lambda m: m.group(1) + esc(title), head)
    head = re.sub(r'(name="twitter:description" content=")[^"]*', lambda m: m.group(1) + esc(desc), head)
    head = head.replace(f'{SITE}/about.html', f'{SITE}/{path}')
    tail = s[s.index('</article>') + len('</article>'):]
    tail = re.sub(r'<!--RWNAV:FOOT-->.*?<!--/RWNAV:FOOT-->', '', tail, flags=re.S)
    body = ('<body class="ed-root">\n<main class="ed-wrap" id="main">\n<article class="ed-post">\n'
            '<div class="ed-post-top"><a class="ed-link ed-small" href="about.html">← 사이트 소개</a></div>\n'
            f'<header class="ed-post-head"><div class="ed-label accent">{esc(label)}</div><h1 class="ed-h1 ed-post-title">{esc(h1)}</h1><p class="ed-lede">{lede}</p></header>\n'
            f'<div class="ed-prose">\n{prose}\n</div>\n</article>')
    wr(path, head + body + tail)


def editorial(updated):
    ED_ = f'<!--EDITOR-->{esc(ED)}<!--/EDITOR-->'
    prose = f'''<p class="ed-small">시행일: 2026년 11월 30일 · 책임: {ED_}(Run우리 운영자의 필명) · 마지막 수정: {updated}</p>
<h2 id="why">이 정책을 두는 이유</h2>
<p>대회 일정과 참가비는 주최 측 사정으로 자주 바뀌고, 틀린 정보는 접수를 놓치게 만들어요. Run우리가 어떤 자료를 기준으로 정보를 싣는지, 어떻게 확인하고 고치는지를 여기에 공개해요.</p>
<h2 id="sources">대회 정보의 출처 순서</h2>
<ol>
<li><b>대회 공식 홈페이지·공식 요강·주최 측 공지</b>(공식 접수 페이지, 공식 SNS 공지 포함)가 기준이에요. 값이 서로 다르면 가장 최근의 공식 공지를 따르고, 차이를 상세 페이지 비고에 적어요.</li>
<li><b>공개 대회 목록(KorMarathon)</b>은 새 대회를 찾는 데 하루 한 번 참고해요. 여기서 가져온 값은 공식 확인 전까지 “수집 정보”로 보여 주고, 공식 확인 표시를 붙이지 않아요.</li>
<li>개인 블로그, 커뮤니티 글, 다른 대회 정보 사이트의 설명이나 목록은 대회 사실의 근거로 쓰지 않고 베껴 오지 않아요.</li>
</ol>
<h2 id="verify">대회를 확인하는 방법</h2>
<ul>
<li>공식 페이지를 직접 열어 대회일, 출발 시각, 장소, 접수 기간, 종목, 참가비를 하나씩 대조해요. 공지가 이미지로만 올라온 경우에는 이미지에 적힌 내용을 읽어 대조해요.</li>
<li>확인한 대회 상세 페이지에는 “공식 홈페이지 확인 완료”, 확인 날짜, 확인한 항목, 확인한 공식 페이지 링크를 적어요.</li>
<li>공식 페이지가 일시적으로 열리지 않으면 값을 새로 바꾸지 않고, 이전에 공식 페이지에서 확인한 값을 유지한 채 다시 열릴 때 재확인해요.</li>
<li>공식 자료에서 확인하지 못한 값은 추측해서 채우지 않고 비워 두거나 “확인 필요”로 표시해요.</li>
<li>접수 마감이 가까운 대회와 일정이 바뀌었다는 제보가 들어온 대회를 먼저 다시 확인해요.</li>
</ul>
<h2 id="index">검색 노출 기준</h2>
<p>정보가 충분하지 않은 페이지가 검색 결과에 나와 헛걸음하게 만들지 않으려고, 다음 기준으로 검색엔진 노출을 정해요. 노출하지 않는 페이지도 사이트 안에서는 그대로 볼 수 있어요.</p>
<ul>
<li>검색에 노출: 아직 열리지 않은 대회 중 공식 홈페이지 확인을 마쳤고, 종목·참가비·출발 시각·주최·접수 기간 가운데 빠진 항목이 1개 이하인 대회.</li>
<li>검색에 노출하지 않음(noindex): 이미 끝난 대회, 공식 확인 전인 대회, 핵심 항목이 2개 이상 빠진 대회, 지난 달 대회 목록. 공식 확인이 끝나고 항목이 채워지면 다음 갱신 때 자동으로 다시 노출돼요.</li>
<li>러닝화·러닝 복장 페이지는 내용을 다시 정비하는 동안 검색 노출과 광고를 멈추고, 제휴 링크도 빼 두었어요.</li>
</ul>
<h2 id="guides">러닝 가이드 작성 기준</h2>
<ul>
<li>가이드 글은 AI 글쓰기 도구의 도움을 받아 초안을 만들어요. 게시 전에 인용한 연구·공공기관·의학 단체 자료의 링크를 확인하고, 본문의 숫자(거리, 시간, 증가폭, 심박 범위 등)가 인용한 자료와 맞는지 대조해요.</li>
<li>글마다 근거 자료 링크, 게시일과 수정일, 의학적 진단을 대신하지 않는다는 안내를 붙여요. 연구 결과가 엇갈리거나 사람마다 다른 내용은 그렇다고 밝혀요.</li>
<li>특정 상품이나 광고주를 위해 내용을 바꾸지 않아요.</li>
</ul>
<h2 id="ads">광고와 독립성</h2>
<p>운영비를 위해 Google AdSense 광고를 게재할 수 있어요. 광고는 대회 정보와 가이드 내용에 영향을 주지 않고, 도구 화면과 내용이 얇은 페이지에는 광고를 넣지 않아요. 쿠키와 광고에 관한 내용은 <a class="ed-link" href="privacy.html">개인정보처리방침</a>을 봐 주세요.</p>
<h2 id="corrections">정정 절차</h2>
<ol>
<li><a class="ed-link" href="contact.html">문의하기</a>의 이메일(<!--EMAIL-->{esc(EMAIL)}<!--/EMAIL-->)로 페이지 주소와 틀린 내용을 알려 주세요. 공식 안내 링크가 있으면 더 빨리 확인할 수 있어요.</li>
<li>공식 자료로 사실을 확인한 뒤 고쳐요. 대회 정보 오류는 확인되는 대로 먼저 고치고, 보통 영업일 기준 3~5일 안에 답장을 드리려고 해요.</li>
<li>공식 확인으로 바뀐 대회 정보는 <a class="ed-link" href="corrections.html">정정 기록</a>에 날짜, 바뀐 내용, 근거와 함께 남겨요.</li>
</ol>
<h2 id="contact">책임자와 연락처</h2>
<p>이 정책과 사이트 내용의 책임은 {ED_}에게 있어요. 연락은 <a class="ed-link" href="contact.html">문의하기</a>로 받아요. 운영 방식은 <a class="ed-link" href="about.html">사이트 소개</a>에도 정리해 두었어요.</p>'''
    shell('editorial-policy.html', '편집·데이터 정책 · 대회 정보 확인과 정정 기준 | Run우리',
          'Run우리가 대회 정보를 공식 홈페이지 기준으로 확인하는 방법, 검색 노출 기준, 러닝 가이드 작성 기준(AI 도움 포함), 정정 절차를 공개해요.',
          'Editorial Policy', '편집·데이터 정책', '대회 정보는 공식 출처를 기준으로 확인하고, 틀린 내용은 공개적으로 고쳐요.', prose)


def corrections(updated):
    C = json.load(open(os.path.join(ROOT, 'data', 'corrections.json'), encoding='utf8'))['entries']
    races = os.path.join(ROOT, 'race')
    n = sum(len(e['items']) for e in C)
    parts = [f'<p>공식 홈페이지, 공식 요강, 주최 측 공지로 다시 확인해 고친 대회 정보예요. 최근 것부터 적었어요. 지금까지 {n}건이에요. 정정 기준은 <a class="ed-link" href="editorial-policy.html#corrections">편집·데이터 정책</a>에 있어요.</p>']
    for e in C:
        d = datetime.date.fromisoformat(e['date'])
        parts.append(f'<h2 id="d{e["date"]}">{d.year}년 {d.month}월 {d.day}일({WDK[d.weekday()]})</h2><ul>')
        for it in e['items']:
            name = esc(it['name'])
            if it.get('race_id') and os.path.exists(os.path.join(races, it['race_id'] + '.html')):
                name = f'<a class="ed-link" href="race/{esc(it["race_id"])}.html">{name}</a>'
            src = esc(it.get('source') or '공식 자료')
            if it.get('url'): src = f'<a class="ed-link" href="{esc(it["url"])}" target="_blank" rel="noopener noreferrer">{src} ↗</a>'
            parts.append(f'<li><b>{name}</b>: {esc(it["change"])}. <span class="ed-small">근거: {src}</span></li>')
        parts.append('</ul>')
    parts.append('<p class="ed-small">틀린 정보를 발견하면 <a class="ed-link" href="contact.html">문의하기</a>로 알려 주세요. 확인되면 고치고 여기에 남겨요.</p>')
    shell('corrections.html', '정정 기록 · 공식 확인으로 고친 대회 정보 | Run우리',
          f'Run우리가 대회 공식 홈페이지·요강·공지로 다시 확인해 고친 대회 정보 {n}건을 날짜순으로 공개해요.',
          'Corrections', '정정 기록', '공식 자료로 다시 확인해 고친 내용을 날짜, 바뀐 내용, 근거와 함께 남겨요.', '\n'.join(parts))
    return n


def main():
    upd = datetime.date.today().strftime('%Y.%m.%d')
    editorial(upd)
    nc = corrections(upd)
    nm = markers()
    ni = noindex_screens()
    nco = courses()
    print(f'site pages: 편집·데이터 정책, 정정 기록 {nc}건 · 필명 "{ED}" 반영 {nm}개 파일 · noindex 화면 {ni} · 코스 정적 목록 {nco}곳')


if __name__ == '__main__': main()
