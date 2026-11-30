"""data/site_config.json 읽기 — 운영자 필명, 재심사 보류(러닝화·복장 noindex·제휴 끔), noindex 화면 목록을 한 곳에서."""
import json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
_P = os.path.join(ROOT, 'data', 'site_config.json')
_DEFAULT = {'editor_name': '런우리 에디터', 'contact_email': 'runwoori@gmail.com',
            'review_hold': {'affiliate_off': False, 'noindex_prefixes': []}, 'noindex_pages': []}


def load():
    try:
        c = json.load(open(_P, encoding='utf-8'))
    except OSError:
        c = {}
    out = dict(_DEFAULT); out.update(c)
    out['review_hold'] = {**_DEFAULT['review_hold'], **(c.get('review_hold') or {})}
    return out


def editor():
    return load()['editor_name']


def held(path):
    """'/shoes/x.html' 이나 'shoes/x.html' 이 재심사 보류(noindex·광고 없음) 대상인지."""
    p = '/' + path.lstrip('/')
    return any(p.startswith(x) for x in load()['review_hold'].get('noindex_prefixes') or [])


def affiliate_off():
    return bool(load()['review_hold'].get('affiliate_off'))


def noindex_pages():
    return set(load().get('noindex_pages') or [])
