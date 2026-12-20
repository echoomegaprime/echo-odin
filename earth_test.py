from playwright.sync_api import sync_playwright
import sys
url=sys.argv[1]
with sync_playwright() as a:
 b=a.chromium.launch(args=['--disable-webgl'])
 p=b.new_page(viewport=dict(width=1440,height=900));p.set_default_timeout(45000);errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)[:155]))
 p.goto(url+'/globe/',wait_until='domcontentloaded')
 p.wait_for_timeout(2700)
 print(errors,p.evaluate("""['.og-sun','#weather','[data-k=qsum]'].map(s=>document.querySelector(s)?.innerText?.slice(0,240))"""))
 p.click('#weather>summary');p.wait_for_timeout(2400)
 print(p.locator('#near').inner_text(),errors)
 for w,h in [(1440,900),(1024,768),(390,844)]:
  p.set_viewport_size(dict(width=w,height=h));p.wait_for_timeout(500)
  r=p.locator('.og-sun').bounding_box();t=p.locator('#weather').bounding_box()
  print(w,r,t)
  assert abs(r['x']-t['x'])<2 and abs(r['y']+r['height']+10-t['y'])<2 and t['y']+t['height']<=h
 assert not errors
 b.close()
