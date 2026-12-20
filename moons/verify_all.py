from playwright.sync_api import sync_playwright
import json,sys
from collections import Counter
db=json.load(open('moons.json'))
with sync_playwright() as a:
 b=a.chromium.launch(args=['--disable-webgl'])
 p=b.new_page(viewport=dict(width=1400,height=900));p.set_default_timeout(18000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)[:100]))
 p.goto(sys.argv[1]+'/globe/solar/',wait_until='domcontentloaded');p.click('#openAtlas')
 count=0;images=0
 for g,n in list(Counter(v[0] for v in db.values()).items())+[('Eris',1),('Haumea',2),('Makemake',1)]:
  p.select_option('#systemA',g)
  p.wait_for_function('g=>document.querySelector("#categoryA").textContent.startsWith(g.toUpperCase())',arg=g)
  p.wait_for_timeout(500)
  keys=p.locator('#itemsA button').evaluate_all('l=>l.map(e=>e.dataset.key)')
  assert len(keys)==n
  for k in keys:
   item=p.evaluate('''async k=>{let b=document.querySelector('[data-key="'+k+'"]');b.click();let q=s=>document.querySelector(s),pic=q('#portrait')
    if(!pic.hidden)await pic.decode()
    return [q('#nameA').textContent,q('#coordsA').textContent,!pic.hidden]}''',k)
   assert item[0]==(db[k][1] if k in db else k),(k,item)
   assert ('km from' in item[1])==(k in db and k!='635'),(k,item)
   count+=1;images+=item[2]
   p.wait_for_timeout(85)
  print(g,count,images,errors[:2])
 assert count==464 and not errors,errors[:4]
 print('PASS',count,images)
