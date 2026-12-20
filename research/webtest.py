import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as a:
 b=a.chromium.launch(args=['--disable-webgl'])
 p=b.new_page();p.set_default_timeout(20000);errs=[]
 p.on('pageerror',lambda e:errs.append(str(e)[:120]))
 p.goto(sys.argv[1]+'/globe/watch/',wait_until='domcontentloaded')
 p.wait_for_function("document.querySelector('#race table')&&document.querySelector('#rep table')")
 p.wait_for_function("document.querySelector('#agency a')")
 print(p.locator('#rep').inner_text()[:430])
 p.select_option('#rep select','2016')
 for s in ['agency','cal','bursts','cross','land','dart','air']:p.locator('#'+s).locator('..').locator('summary').first.click()
 for k in ['agency','cross','dart','air','land','cal','bursts']:
  v=p.locator('#'+k).inner_text();print(k,v[:92]);assert v and 'Data unavailable' not in v
 for pic in p.locator('#lab img').all():
  pic.scroll_into_view_if_needed();pic.evaluate('i=>i.decode()');print(pic.evaluate('i=>i.naturalWidth'))
 assert p.locator('#lab img').count()==2
 for width in [390,1440]:
  p.set_viewport_size(dict(width=width,height=850));print(width,p.locator('#lab').evaluate('e=>[e.scrollWidth,e.clientWidth]'));assert p.locator('#lab').evaluate('e=>e.scrollWidth<=e.clientWidth+2')
 assert not errs,errs
 print('PASS')
