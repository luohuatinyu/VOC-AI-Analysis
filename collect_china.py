"""Collect public JD review cards for the three in-scope camera models."""
import json
import re
from collections import Counter
from pathlib import Path

from jd_rank import collect_cards

KEYS = (
    '65250582f71a3968eb2', '9987fa56a3d5a2a5af6a', '171364c976728eb8fa80',
    '6522ff5e664a0b8d907', '9987ef4715ed7e117649', '67289a309f0370a4885e',
    '131507dbfe533192588f', '652aca3652c984f9ceb', '17130db790f57ea8ee42',
    '6524799dca62d5563c9', '9987a879f912f7354689', '652d1ac5a772c320edf',
    '6520a7e06e38b0b03d8', '652214326fbe4679915', '998768d93a08782d2c82',
    '6521caa3159b4e75247', '65296404ff4c9b3c434', '652bbeb576b6c8b002c',
    '1315bff7f517baa78db1', '652103bf542b10a4fcf', '652007dd9b9e28ecbfa',
    '998782400d155c9eb295',
)


def main():
    rows, pages = {}, []
    for url, cards, error in collect_cards([f'https://www.jd.com/phb/key_{k}.html' for k in KEYS]):
        pages.append(dict(url=url, cards=len(cards), error=error))
        for row in cards:
            title = row['listing']
            if re.match(r'^(影石|Insta360).*?\bLuna\s+Ultra\b', title, re.I):
                product = 'Insta360 Luna Ultra'
            elif re.match(r'^(大疆|DJI)', title, re.I):
                match = re.search(r'\bpocket\s*([34])(?![0-9pP])', title, re.I)
                if not match or re.search(r'\bpocket\s*4\s*(?:p\b|pro\b)', title, re.I):
                    continue
                product = 'DJI Osmo Pocket ' + match[1]
            else:
                continue
            rows.setdefault(row['url'], {**row, 'product': product, 'source': '京东'})
    out = Path('runs/china-pocket')
    out.mkdir(parents=True, exist_ok=True)
    (out / 'jd-cards.json').write_text(json.dumps(list(rows.values()), ensure_ascii=False, indent=2))
    (out / 'jd-coverage.json').write_text(json.dumps(pages, ensure_ascii=False, indent=2))
    print(Counter(r['product'] for r in rows.values()))
    for i, row in enumerate(rows.values()):
        print(i, row['product'], row['text'][:240])


if __name__ == '__main__':
    main()
