#!/usr/bin/env python3
"""롱테일 검색어 랜딩(2026-12-03) — '접수 중인 하프 마라톤', '마라톤 참가비', '마라톤 다이어리', 지역·월별 보강 문단.

build_landing.py 가 매일 실행 중에 불러 쓴다(별도 실행 X).
- 모든 문장은 data/races.json(공식 확인값 우선, 러닝온 미사용)에서 계산한 숫자이거나, '공식 안내에서 확인하세요' 형태의 확인 요청이다.
- 기후·지형·특정 장소 같은 근거 없는 사실 주장은 쓰지 않는다. 쿠팡 등 제휴 링크도 쓰지 않는다.
- 새 페이지는 본문 MIN_CHARS 자 미만이거나 대회가 적으면 만들지 않거나 noindex(build_landing.main 의 후처리)로 돌린다.
build_landing 모듈은 bind() 로 받는다(순환 import 방지)."""
import os, re, collections, statistics
import build_race_pages as brp

MIN_CHARS = 1500      # 색인할 페이지 본문 최소 글자 수(공백 제외)
MIN_OPEN = 8          # 접수 중 종목 페이지: 그 종목이 접수 중인 대회가 이 수 미만이면 만들지 않는다
bl = None
esc = brp.esc
TAGLAB = {'5K': '5km', '10K': '10km', '하프': '하프', '풀': '풀코스'}
TAGLONG = {'5K': '5km', '10K': '10km', '하프': '하프 마라톤', '풀': '풀코스 마라톤'}


def bind(mod):
    global bl
    bl = mod


# ── 공통 계산 ─────────────────────────────────────────────────────
def won(n): return '무료' if n == 0 else f'{n:,}원'
def md(s): d = brp.pd(s); return f'{d.month}월 {d.day}일'
def a_race(r): return f'<a class="ed-link" href="race/{r["id"]}.html">{esc(r["name"])}</a>'
def is_open(r): return r['st']['key'] in ('open', 'urgent')


def race_fee(r, tag):
    """그 종목(tag)의 참가비 중 가장 낮은 값. 없으면 None."""
    f = [d['fee'] for d in r['distances'] if d.get('fee') is not None and d.get('km') is not None and brp._norm and brp._norm.tag_of(d['km']) == tag]
    return min(f) if f else None


def fee_stats(L, tag):
    fees = [f for f in (race_fee(r, tag) for r in L) if f is not None]
    if not fees: return None
    return {'n': len(fees), 'min': min(fees), 'med': int(statistics.median(fees)), 'max': max(fees)}


def rng(a, b): return won(a) if a == b else f'{won(a)}~{won(b)}'


def fee_sentence(L, tags=('5K', '10K', '하프', '풀')):
    out = []
    for t in tags:
        s = fee_stats(L, t)
        if s: out.append(f'{TAGLAB[t]}는 {s["n"]}개 대회 기준 {rng(s["min"], s["max"])}' + (f'(가운데 값 {won(s["med"])})' if s['n'] > 1 else ''))
    return ('참가비가 확인된 종목만 보면 ' + ', '.join(out) + '이에요.') if out else '이 목록의 참가비는 아직 확인된 값이 많지 않아요. 각 대회 공식 접수 안내에서 확인하세요.'


def p(t): return f'<p class="ed-body lp-p">{t}</p>'
def ul(items): return '<ul class="ed-body lp-p" style="line-height:1.9;margin:8px 0 0 18px;padding:0">' + ''.join(f'<li>{x}</li>' for x in items) + '</ul>'
def faq(items): return '<dl class="ed-dl ov-dl ov-ways">' + ''.join(f'<dt>{esc(q)}</dt><dd>{a}</dd>' for q, a in items) + '</dl>'


def closing_sentence(L):
    allop = [r for r in L if is_open(r)]
    op = sorted([r for r in allop if r['close']], key=lambda r: (r['close'], r['start']))
    if allop and not op: return f'접수 중인 {len(allop)}개 대회는 마감일이 공지되지 않았어요. 정원이 차면 마감될 수 있으니 공식 접수 페이지를 확인하세요.'
    if not op: return ''
    f = op[0]; same = [r for r in op if r['close'] == f['close']]
    s = f'접수 중인 대회 가운데 접수가 가장 먼저 끝나는 곳은 {md(f["close"])} 마감인 {a_race(f)}'
    if len(same) > 1: s += f' 등 {len(same)}곳'
    return s + '이에요.'


def nearest_sentence(L):
    up = sorted([r for r in L if r['st']['key'] != 'ended'], key=lambda r: (r['start'], r['name']))
    if not up: return ''
    r = up[0]
    return f'날짜가 가장 가까운 대회는 {md(r["start"])}({bl.WDK[brp.pd(r["start"]).weekday()]}) 열리는 {a_race(r)}예요.'


def clash_sentence(L):
    c = collections.defaultdict(list)
    for r in L: c[r['start']].append(r)
    multi = sorted([(d, v) for d, v in c.items() if len(v) >= 2])
    if not multi: return '같은 날 두 대회가 겹치는 날은 없어요.'
    d, v = max(multi, key=lambda x: (len(x[1]), -brp.pd(x[0]).toordinal()))
    return f'같은 날 대회가 겹치는 날은 {len(multi)}일이고, 가장 많이 겹치는 날은 {md(d)}({len(v)}개)예요. 가고 싶은 대회가 겹치면 접수 마감이 빠른 쪽부터 신청 여부를 정하세요.'


def firstcome_count(L):
    return sum(1 for r in L if r.get('regNote') and '선착순' in r['regNote'])


# ── 기존 페이지에 붙이는 보강 섹션: [(제목, html)] ───────────────────
def region_extra(g, L):
    openn = [r for r in L if is_open(r)]
    soon = [r for r in L if r['st']['key'] == 'soon']; info = [r for r in L if r['st']['key'] == 'info']
    dist = collections.Counter(t for r in L for t in r['distTags'])
    bm = collections.Counter(r['start'][:7] for r in L)
    tips = [p(' '.join(x for x in [nearest_sentence(L), closing_sentence(L) or f'지금 접수 중인 대회는 없고, 접수 예정이 {len(soon)}개, 접수 일정 미공지가 {len(info)}개예요.'] if x)),
            p(fee_sentence(L)),
            p(clash_sentence(L))]
    fc = firstcome_count(L)
    pts = [f'종목: ' + (' · '.join(f'{TAGLAB[t]} {dist[t]}개' for t in ('풀', '하프', '10K', '5K') if dist.get(t)) or '종목 정보가 아직 없어요') + '. 처음이라면 5km·10km부터, 하프·풀코스는 훈련 기간을 고려해 접수 마감 전에 일정을 먼저 잡아 두세요.',
           f'접수: 접수 중 {len(openn)}개, 접수 예정 {len(soon)}개, 일정 미공지 {len(info)}개. 미공지 대회는 공식 홈페이지 공지를 확인하세요.' + (f' 비고에 선착순 접수가 적힌 대회는 {fc}개라 마감 전에 정원이 찰 수 있어요.' if fc else ''),
           '이동: 출발지까지 가는 방법(대중교통·셔틀·주차)과 짐 보관은 대회마다 달라요. 각 대회 페이지의 공식 홈페이지 링크에서 확인하세요.']
    sec1 = (f'{g}에서 대회 고를 때 보는 순서', ''.join(tips) + ul(pts))
    q = []
    q.append((f'{g}에서 지금 신청할 수 있는 마라톤 대회는 몇 개인가요?', f'{bl.TODAY.month}월 {bl.TODAY.day}일 기준 접수 중인 대회는 {len(openn)}개예요.' + (' ' + closing_sentence(L) if openn else ' 접수 예정인 대회는 위 목록에서 확인하세요.')))
    for t in ('하프', '10K', '풀'):
        sub = [r for r in L if t in r['distTags']]
        if t == '하프' or sub:
            if sub:
                f = sub[0]
                q.append((f'{g} {TAGLONG[t]} 대회는 언제 열리나요?', f'앞으로 열리는 {g} {TAGLAB[t]} 종목 대회는 {len(sub)}개예요. 가장 빠른 대회는 {md(f["start"])} {a_race(f)}입니다.'))
            elif t == '하프':
                q.append((f'{g} 하프 마라톤 대회는 언제 열리나요?', f'지금 수집된 {g} 대회 중 하프 종목이 있는 곳은 없어요. 대회가 추가되면 이 페이지에 자동으로 나타나요. 전국 하프 대회는 <a class="ed-link" href="distance/half.html">하프 마라톤 대회 일정</a>에서 볼 수 있어요.'))
    q.append((f'{g} 마라톤 대회 참가비는 얼마인가요?', fee_sentence(L) + ' 기념품·기록칩 포함 여부와 접수 시기별 요금은 대회마다 달라서 공식 접수 페이지의 요금표를 확인하세요.'))
    if bm:
        pk = bm.most_common(1)[0]
        q.append((f'{g}에서 대회가 가장 많은 달은 언제인가요?', f'수집된 일정으로는 {int(pk[0][:4])}년 {int(pk[0][5:])}월이 {pk[1]}개로 가장 많아요. 월별 대회 수는 위 표에 정리했어요.'))
    return [sec1, (f'{g} 마라톤 대회 자주 묻는 질문', faq(q))]


def month_extra(key, L):
    y, m = int(key[:4]), int(key[5:])
    live = [r for r in L if r['st']['key'] != 'ended']
    openn = [r for r in live if is_open(r)]; soon = [r for r in live if r['st']['key'] == 'soon']
    dist = collections.Counter(t for r in live for t in r['distTags'])
    reg = collections.Counter(r['region'] for r in live if r['region'])
    tips = p(' '.join(x for x in [
        f'{y}년 {m}월에 아직 열리지 않은 대회는 {len(live)}개예요.' if live else '이 달 대회는 모두 끝났어요.',
        nearest_sentence(live), closing_sentence(live)] if x))
    tips += p(fee_sentence(live)) + p(clash_sentence(live))
    q = [(f'{m}월에 신청할 수 있는 마라톤 대회는 어디인가요?', f'{bl.TODAY.month}월 {bl.TODAY.day}일 기준으로 {m}월 대회 중 접수 중인 곳은 {len(openn)}개, 접수 예정은 {len(soon)}개예요.' + (' ' + closing_sentence(live) if openn else ''))]
    for t in ('하프', '10K'):
        sub = [r for r in live if t in r['distTags']]
        q.append((f'{m}월 {TAGLAB[t]} 대회는 몇 개인가요?', f'{m}월에 {TAGLAB[t]} 종목이 있는 대회는 {len(sub)}개예요.' + (f' 가장 빠른 대회는 {md(sub[0]["start"])} {a_race(sub[0])}입니다.' if sub else '')))
    if reg:
        q.append((f'{m}월 마라톤 대회는 어느 지역에 많은가요?', '수집된 일정으로는 ' + ', '.join(f'{g} {c}개' for g, c in reg.most_common(3)) + ' 순으로 많아요. 지역별 일정은 아래 지역 모아보기에서 확인하세요.'))
    q.append((f'{m}월 대회 일정이 바뀌기도 하나요?', '대회 일정과 접수 기간은 주최 측 사정으로 바뀔 수 있어요. 이 페이지는 하루 한 번 다시 만들어지지만, 신청 전에는 각 대회 공식 홈페이지의 최신 공지를 꼭 확인하세요.'))
    return [(f'{y}년 {m}월 대회, 숫자로 보면', tips), (f'{m}월 마라톤 대회 자주 묻는 질문', faq(q))]


def dist_extra(slug, tag, label, L, openn):
    st = fee_stats(L, tag)
    reg = collections.Counter(r['region'] for r in L if r['region'])
    tips = p(' '.join(x for x in [nearest_sentence(L), closing_sentence(L)] if x)) + p(fee_sentence(L, (tag,))) + p(clash_sentence(L))
    q = [(f'접수 중인 {label} 대회는 몇 개인가요?', f'{bl.TODAY.month}월 {bl.TODAY.day}일 기준으로 {label} 종목이 있고 접수 중인 대회는 {len(openn)}개예요. 마감일 순 목록은 <a class="ed-link" href="registration/{slug}.html">접수 중인 {label} 대회</a>에서 볼 수 있어요.' if os.path.exists(os.path.join(bl.ROOT, 'registration', slug + '.html')) else f'{bl.TODAY.month}월 {bl.TODAY.day}일 기준으로 {label} 종목이 있고 접수 중인 대회는 {len(openn)}개예요.'),
         (f'{label} 대회 참가비는 보통 얼마인가요?', fee_sentence(L, (tag,)) + ' 거리별 비교는 <a class="ed-link" href="marathon-fee.html">마라톤 참가비 비교</a>에서 볼 수 있어요.')]
    if reg: q.append((f'{label} 대회는 어느 지역에 많은가요?', '수집된 일정으로는 ' + ', '.join(f'{g} {c}개' for g, c in reg.most_common(3)) + ' 순으로 많아요.'))
    q.append((f'{label} 대회 신청 전에 무엇을 확인하나요?', '종목별 접수 마감일과 정원, 제한 시간, 참가 자격(연령·기록증 제출 여부), 환불 기한을 공식 접수 페이지에서 확인하세요. 이 페이지의 값은 참고용이에요.'))
    return [(f'{label} 대회 숫자로 보기', tips), (f'{label} 대회 자주 묻는 질문', faq(q))]


def window_extra(L_open, L_soon, unk, kind):
    """마감 임박·접수 중 페이지 보강."""
    tips = p(' '.join(x for x in [closing_sentence(L_open), fee_sentence(L_open)] if x)) + p(clash_sentence(L_open) if L_open else '')
    fc = firstcome_count(L_open)
    q = [('접수 중인 마라톤 대회는 지금 몇 개인가요?', f'{bl.TODAY.month}월 {bl.TODAY.day}일 기준으로 접수 중인 대회는 {len(L_open)}개, 곧 접수가 시작되는 대회는 {len(L_soon)}개, 접수 일정이 아직 공개되지 않은 대회는 {len(unk)}개예요.'),
         ('마감일이 지나면 신청할 수 없나요?', '대부분 마감일 이후에는 신청할 수 없어요. 다만 추가 접수나 2차 접수를 여는 대회도 있으니, 마감된 대회는 공식 홈페이지 공지를 한 번 더 확인해 보세요.'),
         ('선착순 대회는 마감일 전에 끝나기도 하나요?', (f'비고에 선착순 접수가 적힌 대회가 {fc}개 있어요. ' if fc else '') + '정원이 차면 마감일 전에 접수가 끝날 수 있으니, 관심 있는 대회는 일찍 신청하는 편이 안전해요.'),
         ('이 목록의 일정은 믿어도 되나요?', '대회 공식 홈페이지에서 확인한 값을 우선하고, 확인 전 항목은 공개 목록(KorMarathon) 값을 참고용으로 보여 줘요. 신청 전 공식 접수 페이지의 표시가 기준이에요.')]
    return [('접수 상황 숫자로 보기', tips), ('접수 중인 대회 자주 묻는 질문', faq(q))]


# ── 새 페이지 ─────────────────────────────────────────────────────
def _write(path, title, desc, h1, sub, lede, secs, ld, trail, months, regions, here, fetched, indexable=True):
    nav = bl.nav_block(months, regions, here)
    body = (f'<main class="ed-wrap" id="main"><div id="view">{bl.crumbs_html(trail)}'
            f'<div class="landing-title"><h1 class="ed-h1">{esc(h1)}</h1><p class="ed-small ed-tab-num">{sub}</p></div>'
            f'<p class="ed-lede lp-lede">{lede}</p>{nav}{"".join(secs)}<div class="lp-end">{bl.stamp(fetched)}</div></div></main>\n')
    html_ = bl.head(title, desc, f'{bl.SITE}/{path}', ld) + body + bl.tail()
    if not indexable: html_ = html_.replace('content="index,follow"', 'content="noindex,follow"')
    d = os.path.dirname(os.path.join(bl.ROOT, path))
    os.makedirs(d, exist_ok=True)
    open(os.path.join(bl.ROOT, path), 'w', encoding='utf8').write(html_)


def _sec(secs, title, inner, major=False):
    secs.append(bl.section(len(secs) + 1, title, inner, major=major))


def fee_table(L, tag, limit=None):
    rows = sorted([(race_fee(r, tag), r) for r in L if race_fee(r, tag) is not None], key=lambda x: (x[0], x[1]['start']))
    if limit: rows = rows[:limit]
    trs = ''.join(f'<tr><td>{a_race(r)}</td><td>{bl.ks(r["start"])}</td><td>{esc(r["region"]) or "-"}</td><td>{won(f)}</td><td><span class="ed-status {r["st"]["key"]}">{r["st"]["label"]}</span></td></tr>' for f, r in rows)
    return (f'<div class="lp-tablewrap"><table class="ed-table lp-sched"><thead><tr><th scope="col">대회</th><th scope="col">날짜</th><th scope="col">지역</th><th scope="col">참가비</th><th scope="col">접수</th></tr></thead><tbody>{trs}</tbody></table></div>')


def build_reg(slug, tag, cur, fetched, months, regions, others):
    label = TAGLONG[tag]
    L = sorted([r for r in cur.values() if r['st']['key'] != 'ended' and tag in r['distTags']], key=lambda r: (r['start'], r['name']))
    openn = sorted([r for r in L if is_open(r)], key=lambda r: (r['close'] or '9999', r['start']))
    path = f'registration/{slug}.html'
    fp = os.path.join(bl.ROOT, path)
    if len(openn) < MIN_OPEN:
        if os.path.exists(fp): os.remove(fp)
        return None
    soon = sorted([r for r in L if r['st']['key'] == 'soon'], key=lambda r: (r['open'] or '9999', r['start']))
    info = [r for r in L if r['st']['key'] == 'info']
    reg = collections.Counter(r['region'] for r in openn if r['region'])
    wk = [r for r in openn if r['close'] and 0 <= (brp.pd(r['close']) - bl.TODAY).days <= 7]
    T = bl.TODAY; n = len(openn)
    title = f'접수 중인 {label} 대회 {n}곳 — 마감일·참가비 정리 ({T.month}월 {T.day}일 기준) | Run우리'
    desc = f'지금 신청할 수 있는 {label} 대회 {n}곳을 접수 마감일 순으로 정리했어요. 참가비 범위와 지역별 분포, 신청 전 확인할 점까지.'
    first = openn[0]
    lede = (f'{T.month}월 {T.day}일 기준으로 지금 접수 중인 {label} 대회는 <b>{n}개</b>예요. 접수가 가장 먼저 끝나는 곳은 {md(first["close"]) if first["close"] else "마감일 미정"} 마감인 {a_race(first)}이고, '
            f'7일 안에 접수가 끝나는 대회는 {len(wk)}개예요. 아래 목록은 접수 마감일이 빠른 순서예요.')
    secs = []
    intro = p(' '.join(x for x in [closing_sentence(openn), fee_sentence(openn, (tag,)), ('접수가 가장 많은 지역은 ' + ', '.join(f'{g} {c}개' for g, c in reg.most_common(3)) + ' 순이에요.') if reg else ''] if x))
    intro += ul(['마감일 확인: 목록의 마감일은 참고용이에요. 종목별 마감일, 정원 마감 여부, 마감 시각은 공식 접수 페이지의 표시가 기준이에요.',
                 '결제까지 확인: 신청서를 낸 뒤 참가비 결제(입금 기한)까지 끝나야 접수가 완료되는 대회가 많아요. 공식 안내에서 결제 기한을 확인하세요.',
                 '자격과 제한: 연령, 기록증 제출, 제한 시간은 대회마다 달라요. ' + ('풀코스·하프는 특히 제한 시간과 참가 자격을 먼저 보세요.' if tag in ('풀', '하프') else '처음이라면 제한 시간이 여유 있는 대회부터 골라 보세요.'),
                 '일정이 겹치면: 같은 날 대회는 접수 마감이 빠른 쪽부터 신청 여부를 정하세요.'])
    _sec(secs, f'접수 중인 {label} 대회, 신청 전에 이렇게 보세요', intro, True)
    _sec(secs, f'접수 중인 {label} 대회 {n}개 (마감일 순)', f'<div class="ed-list" style="border-top:0">{bl.rows(openn)}</div>')
    if soon: _sec(secs, f'곧 접수가 열리는 {label} 대회 ({len(soon)}개)', p('접수 시작일과 시각은 공식 홈페이지 공지를 확인하세요.') + f'<div class="ed-list" style="border-top:0">{bl.rows(soon)}</div>')
    _sec(secs, f'{label} 참가비 낮은 순 (접수 중)', fee_table(openn, tag, 12))
    if reg:
        trs = ''.join(f'<tr><td>{esc(g)}</td><td>{c}개</td></tr>' for g, c in reg.most_common())
        _sec(secs, '지역별 접수 중인 대회 수', f'<table class="ed-table"><thead><tr><th scope="col">지역</th><th scope="col">대회 수</th></tr></thead><tbody>{trs}</tbody></table>')
    q = [(f'지금 접수 중인 {label} 대회는 몇 개인가요?', f'{T.month}월 {T.day}일 기준 {n}개예요. 접수 예정 {len(soon)}개, 접수 일정 미공지 {len(info)}개는 별도로 표시했어요.'),
         (f'{label} 대회 참가비는 얼마인가요?', fee_sentence(openn, (tag,)) + ' 기념품·기록칩 포함 여부와 접수 시기별 요금은 대회마다 달라요.'),
         (f'{label} 대회 접수는 언제 마감되나요?', (closing_sentence(openn) + ' ' if openn else '') + '정원이 있는 대회는 마감일 전에 접수가 끝날 수 있어요. 공식 접수 페이지의 마감 표시를 확인하세요.'),
         (f'{label}을 처음 신청하는데 무엇부터 준비하나요?', '대회일까지 남은 기간으로 훈련 계획을 세울 수 있는지 먼저 따져 보세요. 접수 마감일과 대회일은 다를 수 있어요. 준비 방법은 아래 가이드를 참고하세요.')]
    _sec(secs, f'접수 중인 {label} 대회 자주 묻는 질문', faq(q))
    gl = ''.join(f'<li><a class="ed-link" href="guide/{g}.html">{esc(bl._guide_title(g, t))}</a></li>' for g, t in bl.DIST_GUIDES.get(tag, []) if os.path.exists(os.path.join(bl.ROOT, 'guide', g + '.html')))
    pills = ''.join(f'<a href="registration/{s}.html">접수 중인 {TAGLONG[t]} 대회</a>' for s, t in others if s != slug)
    _sec(secs, '함께 보면 좋은 페이지', f'<div class="lp-pills"><a href="distance/{slug}.html">{label} 대회 전체 일정</a>{pills}<a href="open.html">접수 중인 모든 대회</a><a href="deadline.html">마감 임박</a><a href="marathon-fee.html">마라톤 참가비 비교</a></div>' + (f'<ul class="ed-small" style="line-height:2;margin:10px 0 0 18px;padding:0">{gl}</ul>' if gl else ''))
    ld = bl.ld_for(f'접수 중인 {label} 대회', f'{bl.SITE}/{path}', [('대회 달력', bl.SITE + '/'), (f'{label} 대회', f'{bl.SITE}/distance/{slug}.html'), (f'접수 중인 {label}', f'{bl.SITE}/{path}')], openn)
    _write(path, title, desc, f'접수 중인 {label} 대회', f'<b style="color:var(--ink)">{n}</b>개 · 마감일 순', lede, secs, ld,
           [('대회 달력', '/'), (f'{label} 대회', f'distance/{slug}.html'), (f'접수 중인 {label}', path)], months, regions, 'reg' + slug, fetched)
    return {'path': path, 'url': f'{bl.SITE}/{path}', 'indexable': True, 'count': n, 'changefreq': 'daily', 'priority': '0.8', 'lastmod': T.isoformat(), 'hash': bl.list_hash(openn, soon)}


def build_fee(cur, fetched, months, regions):
    L = sorted([r for r in cur.values() if r['st']['key'] != 'ended'], key=lambda r: (r['start'], r['name']))
    T = bl.TODAY
    stats = [(t, fee_stats(L, t)) for t in ('5K', '10K', '하프', '풀')]
    stats = [(t, s) for t, s in stats if s]
    if len(stats) < 2: return None
    path = 'marathon-fee.html'
    title = f'마라톤 참가비 얼마? 5km·10km·하프·풀코스 대회 참가비 비교 ({T.year}~{T.year + 1}) | Run우리'
    desc = '전국 마라톤 대회 참가비를 거리별로 비교했어요. 최저·중간·최고 참가비와 참가비가 낮은 대회, 신청 전에 확인할 포함 항목까지 공식 안내 기준으로 정리했어요.'
    tot = sum(s['n'] for _, s in stats)
    lede = (f'{T.month}월 {T.day}일 기준으로 앞으로 열리는 대회 {len(L)}개 중 참가비가 확인된 종목을 거리별로 모았어요. '
            + '거리별 참가비 범위는 ' + ', '.join(f'{TAGLAB[t]}는 {rng(s["min"], s["max"])}' for t, s in stats) + '이에요.'
            + ' 각 대회의 참가비는 종목마다 달라서, 아래 표에서 거리별로 비교해 보세요.')
    secs = []
    trs = ''.join(f'<tr><th scope="row">{TAGLONG[t]}</th><td>{s["n"]}개</td><td>{won(s["min"])}</td><td>{won(s["med"])}</td><td>{won(s["max"])}</td></tr>' for t, s in stats)
    _sec(secs, '거리별 참가비 한눈에 보기', p('종목별로 참가비가 확인된 대회만 셌어요(한 대회에 같은 거리 종목이 여러 개면 가장 낮은 값 기준). 가운데 값은 대회를 참가비 순으로 줄 세웠을 때 한가운데 값이에요.') +
         f'<table class="ed-table"><thead><tr><th scope="col">거리</th><th scope="col">대회 수</th><th scope="col">최저</th><th scope="col">가운데 값</th><th scope="col">최고</th></tr></thead><tbody>{trs}</tbody></table>', True)
    for t, s in stats:
        _sec(secs, f'{TAGLONG[t]} 참가비 낮은 순 (최대 12개)', p(f'{TAGLAB[t]} 종목 참가비가 확인된 대회 {s["n"]}개 중 낮은 순서예요. 전체 일정은 <a class="ed-link" href="distance/{ {"5K":"5k","10K":"10k","하프":"half","풀":"full"}[t]}.html">{TAGLONG[t]} 대회 일정</a>에서 볼 수 있어요.') + fee_table(L, t, 12))
    zero = [r for r in L if any(d.get('fee') == 0 for d in r['distances'])]
    n_unk = sum(1 for r in L if not any(d.get('fee') is not None for d in r['distances']))
    notes = ul(['참가비에 포함된 것: 기념품(티셔츠·메달), 기록칩, 보급, 보험 같은 항목은 대회마다 달라요. 같은 금액이라도 구성이 다를 수 있어요.',
                '접수 시기: 일부 대회는 접수 시기나 단체 여부에 따라 요금이 달라요. 공식 접수 페이지의 요금표에서 본인 조건을 확인하세요.',
                '환불: 환불 가능 기한과 수수료는 대회마다 달라요. 신청 전에 환불 규정을 먼저 읽어 보세요.',
                f'확인 중인 대회: 참가비가 아직 확인되지 않은 대회가 {n_unk}개 있어요. 이런 대회는 목록에서 빠져 있어요.' + (f' 참가비 0원 종목이 있는 대회는 {len(zero)}개예요.' if zero else '')])
    _sec(secs, '참가비 볼 때 같이 확인할 것', notes)
    q = [('마라톤 참가비는 보통 얼마인가요?', '거리별 가운데 값은 ' + ', '.join(f'{TAGLAB[t]}는 {won(s["med"])}(범위 {rng(s["min"], s["max"])})' for t, s in stats) + '이에요.'),
         ('거리가 길수록 참가비도 비싼가요?', '대체로 비교해 보면 거리별 가운데 값에 차이가 있지만, 대회 규모와 포함 항목에 따라 같은 거리에서도 폭이 커요. 위 표의 최저~최고 범위를 함께 보세요.'),
         ('참가비가 싼 대회를 찾으려면?', '위 거리별 표가 참가비 낮은 순으로 정렬돼 있어요. 참가비만 보지 말고 접수 상태와 마감일, 포함 항목도 확인하세요.'),
         ('참가비를 낸 뒤에 취소하면 환불되나요?', '대회마다 환불 규정이 달라요. 환불 가능 기한과 수수료는 공식 접수 안내에서 확인하세요.')]
    _sec(secs, '마라톤 참가비 자주 묻는 질문', faq(q))
    pills = ''.join(f'<a href="registration/{s}.html">접수 중인 {TAGLONG[t]} 대회</a>' for s, t in REG_TAGS if os.path.exists(os.path.join(bl.ROOT, 'registration', s + '.html')))
    _sec(secs, '관련 모아보기', f'<div class="lp-pills">{pills}<a href="open.html">접수 중인 대회</a><a href="deadline.html">마감 임박</a><a href="marathon-schedule/{T.year}.html">{T.year} 마라톤 일정</a></div>')
    ld = bl.ld_for('마라톤 참가비 비교', f'{bl.SITE}/{path}', [('대회 달력', bl.SITE + '/'), ('마라톤 참가비', f'{bl.SITE}/{path}')], L)
    _write(path, title, desc, '마라톤 참가비 비교', f'<b style="color:var(--ink)">{tot}</b>개 종목 · 거리별', lede, secs, ld, [('대회 달력', '/'), ('마라톤 참가비', path)], months, regions, 'fee', fetched)
    return {'path': path, 'url': f'{bl.SITE}/{path}', 'indexable': True, 'count': len(L), 'changefreq': 'daily', 'priority': '0.8', 'lastmod': T.isoformat(), 'hash': bl.list_hash(L) + str(tot)}


def build_diary(cur, fetched, months, regions):
    T = bl.TODAY
    path = 'marathon-diary.html'
    live = [r for r in cur.values() if r['st']['key'] != 'ended']
    openn = sorted([r for r in live if is_open(r)], key=lambda r: (r['close'] or '9999', r['start']))
    wk = [r for r in openn if r['close'] and 0 <= (brp.pd(r['close']) - T).days <= 7]
    title = '마라톤 다이어리 — 대회 일정 저장하고 참가 계획·기록 남기는 법 | Run우리'
    desc = '마라톤 다이어리를 쓰는 방법. 마라톤 대회 일정을 저장하고, 접수일·대회일을 적고, 대회 뒤에 기록과 느낀 점을 남기는 항목을 정리했어요.'
    lede = (f'마라톤 다이어리는 어렵지 않아요. 가고 싶은 대회를 정하고, 접수일과 대회일을 적고, 달린 뒤에 기록과 느낀 점을 남기면 끝이에요. '
            f'Run우리에서는 전국 마라톤 대회 일정 {len(live)}개를 볼 수 있고, 마음에 드는 대회는 북마크로 저장할 수 있어요. 이 글에서는 일정을 고르는 법부터 대회 뒤 기록 항목까지 순서대로 알려 드려요.')
    secs = []
    steps = ul(['<b>대회 고르기</b>: <a class="ed-link" href="index.html">대회 달력</a>에서 날짜·지역·거리로 거르고, 마음에 드는 대회 카드의 북마크를 눌러 저장해요. 저장한 대회는 <a class="ed-link" href="saved.html">저장 화면</a>에서 모아 볼 수 있어요.',
                '<b>접수일·마감일 적기</b>: 접수 시작일과 마감일, 결제 기한을 다이어리에 같이 적어 두세요. 정원이 있는 대회는 마감일 전에 끝날 수 있어요.',
                '<b>목표 정하기</b>: 대회 거리와 목표 기록을 정하고 <a class="ed-link" href="tools/pace-calculator.html">페이스 계산기</a>로 1km당 페이스를 계산해 적어요.',
                '<b>훈련 계획 짜기</b>: 대회일에서 거꾸로 세어 주차별 훈련 일정을 적어요. 거리별 준비법은 아래 가이드를 참고하세요.',
                '<b>대회 뒤 기록하기</b>: 공식 기록, 평균 페이스, 컨디션, 배운 점을 그날 안에 적어요. 시간이 지나면 기억이 흐려져요.'])
    _sec(secs, '마라톤 다이어리, 이렇게 시작하세요', p('저장한 대회 목록은 이 기기의 브라우저에만 보관돼요. 브라우저 데이터를 지우거나 다른 기기에서 열면 보이지 않을 수 있으니, 중요한 접수일은 휴대폰 캘린더나 종이 노트에도 함께 적어 두세요.') + steps, True)
    tbl = [('대회 이름·날짜·장소', '대회 공식 이름, 대회일, 출발 장소', '접수 전에 대회 페이지에서 복사해 두면 편해요'),
           ('종목·참가비', '신청한 거리, 낸 참가비, 결제일', '환불 기한도 같이 적어요'),
           ('접수·결제 기한', '접수 시작일, 마감일, 입금 기한', '캘린더 알림과 같이 쓰면 놓치지 않아요'),
           ('목표', '목표 기록, 목표 페이스, 이번 대회의 목적', '완주·기록 단축·즐기기처럼 한 줄이면 충분해요'),
           ('훈련 요약', '대회 전 4~8주 주간 거리, 가장 긴 롱런', '무리한 증가는 피하고 쉬는 날도 적어요'),
           ('대회 당일', '공식 기록, 구간 페이스, 날씨와 컨디션, 보급', '기억나는 장면도 한 줄 남겨요'),
           ('배운 점', '잘된 것, 아쉬운 것, 다음에 바꿀 것', '다음 대회 계획의 출발점이 돼요')]
    trs = ''.join(f'<tr><th scope="row">{a}</th><td>{b}</td><td>{c}</td></tr>' for a, b, c in tbl)
    _sec(secs, '대회 기록 다이어리에 적을 항목', p('종이 노트, 휴대폰 메모, 스프레드시트 무엇이든 괜찮아요. 아래 항목을 대회마다 한 번씩 채워 보세요.') +
         f'<table class="ed-table"><thead><tr><th scope="col">항목</th><th scope="col">적을 내용</th><th scope="col">메모</th></tr></thead><tbody>{trs}</tbody></table>')
    soon5 = openn[:5]
    _sec(secs, f'지금 접수 중인 대회에서 고르기 ({T.month}월 {T.day}일 기준)', p(f'접수 중인 대회는 {len(openn)}개이고, 그중 7일 안에 접수가 끝나는 대회는 {len(wk)}개예요. 접수가 빨리 끝나는 순서로 5개를 골랐어요.') + (f'<div class="ed-list" style="border-top:0">{bl.rows(soon5)}</div>' if soon5 else '') +
         '<p class="ed-small lp-p"><a class="ed-link" href="open.html">접수 중인 대회 전체</a> · <a class="ed-link" href="deadline.html">마감 임박 대회</a> · <a class="ed-link" href="marathon-fee.html">마라톤 참가비 비교</a></p>')
    gl = [(g, t) for g, t in [('running-log-and-goals', '러닝 기록 관리와 목표 설정'), ('first-marathon-checklist', '마라톤 첫 참가 준비'), ('half-marathon-prep', '하프마라톤 준비'), ('10k-training-plan', '10km 대회 준비'), ('after-race-recovery', '대회 후 회복')] if os.path.exists(os.path.join(bl.ROOT, 'guide', g + '.html'))]
    _sec(secs, '다이어리와 함께 읽으면 좋은 가이드', '<ul class="ed-small" style="line-height:2;margin:10px 0 0 18px;padding:0">' + ''.join(f'<li><a class="ed-link" href="guide/{g}.html">{esc(bl._guide_title(g, t))}</a></li>' for g, t in gl) + '</ul>')
    q = [('Run우리에서 기록을 저장할 수 있나요?', '지금은 관심 대회를 북마크로 저장하는 기능만 있어요. 기록과 참가 계획을 저장하는 기능은 정식으로 제공하지 않아서, 위 항목을 노트나 메모 앱에 적는 방법을 권해요.'),
         ('저장한 대회가 사라졌어요.', '저장 목록은 이 기기의 브라우저에만 보관돼서, 브라우저 데이터를 지우면 사라질 수 있어요. 중요한 일정은 캘린더에도 적어 두세요.'),
         ('마라톤 대회 일정은 어디서 확인하나요?', '<a class="ed-link" href="index.html">대회 달력</a>에서 전국 대회를 볼 수 있고, <a class="ed-link" href="marathon-schedule/' + str(T.year) + '.html">' + str(T.year) + ' 마라톤 일정</a>과 월별 페이지에서 한 해 흐름을 볼 수 있어요. 일정은 공식 홈페이지 기준으로 정리해요.'),
         ('다이어리는 얼마나 자세히 써야 하나요?', '대회마다 위 표의 항목을 한 줄씩만 써도 충분해요. 꾸준히 쓰는 것이 자세히 쓰는 것보다 중요해요.')]
    _sec(secs, '마라톤 다이어리 자주 묻는 질문', faq(q))
    ld = (f'<script type="application/ld+json">{brp.js({"@context": "https://schema.org", "@type": "WebPage", "name": "마라톤 다이어리", "url": bl.SITE + "/" + path, "inLanguage": "ko-KR", "isPartOf": {"@id": bl.SITE + "/#website"}})}</script>\n'
          f'<script type="application/ld+json">{brp.js({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "대회 달력", "item": bl.SITE + "/"}, {"@type": "ListItem", "position": 2, "name": "마라톤 다이어리", "item": bl.SITE + "/" + path}]})}</script>')
    _write(path, title, desc, '마라톤 다이어리', '대회 일정 · 참가 계획 · 기록', lede, secs, ld, [('대회 달력', '/'), ('마라톤 다이어리', path)], months, regions, 'diary', fetched)
    return {'path': path, 'url': f'{bl.SITE}/{path}', 'indexable': True, 'count': len(openn), 'changefreq': 'weekly', 'priority': '0.7', 'lastmod': T.isoformat(), 'hash': 'diary' + str(len(openn)) + str(len(wk))}


REG_TAGS = [('half', '하프'), ('10k', '10K'), ('5k', '5K'), ('full', '풀')]


def build_all(cur, allr, fetched, months, regions):
    out = []
    for slug, tag in REG_TAGS:
        r = build_reg(slug, tag, cur, fetched, months, regions, REG_TAGS)
        if r: out.append(r)
    for f in (build_fee, build_diary):
        r = f(cur, fetched, months, regions)
        if r: out.append(r)
    return out
