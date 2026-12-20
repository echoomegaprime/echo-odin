import bs4,json
from pathlib import Path
def rows(k):return [[c.get_text(' ',strip=True) for c in r.select('td,th')] for r in bs4.BeautifulSoup(open(k+'.html'),'html.parser').table.select('tr')][1:]
p={r[2]:[v.split()[0] for v in r[3:]] for r in rows('phys_par')[1:]}
a={r[3]:r[1:19]+[p.get(r[3])] for r in rows('elem')}
print(len(a),list(a)[-12:])
assert len(a)==460
Path('moons.json').write_text(json.dumps(a))
