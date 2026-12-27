"""Rebuild the Cat Cafe catalogue from currently open public GitHub issues."""
import base64
import json
import os
import re
import urllib.request

REPO = 'luwenjieph-cyber/cat-cafe-cats'
API = 'https://api.github.com/repos/' + REPO
SKIN = re.compile(r'CAT1:([a-f0-9]{16}):([0-4]):([0-3]):([0-2]):([0-3])')
CARD = re.compile(r'CARD1:([a-f0-9]{16}):([0-9]|1[0-6])')
SAMPLES = [
    dict(id='sample1', fur=1, pattern=1, coat=1, hat=1),
    dict(id='sample2', fur=2, pattern=2, coat=2, hat=2),
    dict(id='sample3', fur=3, pattern=3, coat=0, hat=3),
]

def build(issues):
    owners, keys, cards = set(), {}, {}
    # First valid registration reserves an ID. Later outfit changes must come from the same account.
    rows = sorted((x for x in issues if x.get('state') == 'open' and not x.get('pull_request')
                   and x.get('user') and x['user'].get('type') == 'User'), key=lambda x:x['number'])
    for x in rows:
        uid = x['user']['id']
        body = (x.get('body') or '').strip()
        outfit = SKIN.fullmatch(body)
        if outfit:
            key, fur, pattern, coat, hat = outfit.groups()
            if key in keys and keys[key][0] != uid:
                continue
            if key not in keys and uid in owners:
                continue
            owners.add(uid)
            keys[key] = (uid, dict(id=key, fur=int(fur), pattern=int(pattern),
                                   coat=int(coat), hat=int(hat)))
        receipt = CARD.fullmatch(body)
        if receipt:
            key, city = receipt.groups()
            if key in keys and uid != keys[key][0]:
                cards.setdefault(key, {})[uid] = int(city)
    cats = []
    for key, (_, cat) in keys.items():
        visits = cards.get(key, {})
        cat['homes'] = len(visits)
        cat['cities'] = sorted(set(visits.values()) - {0})
        cats.append(cat)
    return dict(version=1, examples=SAMPLES, cats=cats)

def call(path, data=None):
    req = urllib.request.Request(API + path, headers={
        'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
        'Accept': 'application/vnd.github+json', 'User-Agent': 'CatCafe-catalogue'
    }, data=None if data is None else json.dumps(data).encode(), method='GET' if data is None else 'PUT')
    with urllib.request.urlopen(req, timeout=25) as response:
        return json.load(response)

def publish():
    if os.environ.get('GITHUB_REPOSITORY') != REPO or os.environ.get('GITHUB_REF') != 'refs/heads/main':
        raise SystemExit('Only the main public catalogue can be rebuilt.')
    issues = []
    for page in range(1, 102):
        items = call('/issues?state=open&sort=created&direction=asc&per_page=100&page=' + str(page))
        issues.extend(items)
        if len(items)<100:
            break
    else:
        raise SystemExit('Review capacity before publishing. Last catalogue preserved.')
    data = (json.dumps(build(issues), indent=2)+'\n').encode()
    if len(data)>900000:
        raise SystemExit('Capacity reached. Last catalogue preserved.')
    doc = call('/contents/cats.json?ref=main')
    if base64.b64decode(doc['content']) != data:
        call('/contents/cats.json',dict(message='Refresh approved cat designs and postcards',
             content=base64.b64encode(data).decode(), branch='main', sha=doc['sha']))
    print('Approved designs:', len(build(issues)['cats']))

if __name__ == '__main__':
    publish()
