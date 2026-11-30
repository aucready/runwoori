"""대회별 공식 안내 보강 내용(data/race_details.json, data/overseas_details.json)을 읽어 상세 페이지 섹션으로 그린다.

형식: {"<race_id 또는 해외 slug>": {"checked": "YYYY-MM-DD",
        "sources": [{"label": "공식 대회요강", "url": "https://..."}],
        "sections": [{"h": "코스", "p": ["문단", ...]}, ...]}}
- 내용은 대회 공식 홈페이지·요강·공식 공지에서 확인한 것만 직접 문장으로 정리한다(러닝온 등 제3자 자료 금지, 추측 금지).
- 수집기(collect.py)와 무관한 별도 파일이라 매일 새벽 수집·배포에도 그대로 유지된다.
"""
import html, json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
_CACHE = {}


def load(kind='race'):
    fn = 'race_details.json' if kind == 'race' else 'overseas_details.json'
    if fn not in _CACHE:
        p = os.path.join(ROOT, 'data', fn)
        try:
            d = json.load(open(p, encoding='utf8'))
        except OSError:
            d = {}
        _CACHE[fn] = {k: v for k, v in d.items() if not k.startswith('_')}
    return _CACHE[fn]


def get(key, kind='race'):
    return load(kind).get(key)


def esc(s):
    return html.escape(str(s or ''), quote=True)


def section_html(d, no=''):
    if not d or not d.get('sections'):
        return ''
    secs = ''.join(f'<h3 class="lp-h3" style="margin-top:18px">{esc(s["h"])}</h3>' + ''.join(f'<p class="ed-body" style="line-height:1.85;margin-top:8px">{esc(p)}</p>' for p in s.get('p') or [])
                   for s in d['sections'])
    src = ' · '.join(f'<a class="ed-link" href="{esc(x["url"])}" target="_blank" rel="noopener noreferrer">{esc(x.get("label") or "공식 안내")} ↗</a>' for x in d.get('sources') or [] if str(x.get('url', '')).startswith('http'))
    ck = d.get('checked', '')
    ck_txt = f'{ck[:4]}.{ck[5:7]}.{ck[8:10]}' if len(ck) >= 10 else ck
    foot = f'<p class="ed-small" style="margin-top:14px;line-height:1.7">출처: {src}' + (f' · 확인일 {ck_txt}' if ck_txt else '') + '. 주최 측 공지로 바뀔 수 있으니 신청 전에 공식 안내를 다시 확인하세요.</p>'
    num = f'<span class="no">{no}</span>' if no else ''
    return (f'<section class="ed-section race-details" style="margin-top:36px"><div class="ed-section-head">{num}<h2 class="ed-h2">공식 안내로 본 대회 정보</h2></div>'
            f'{secs}{foot}</section>')
