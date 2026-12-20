from playwright.sync_api import sync_playwright
import sys
url=sys.argv[1]
with sync_playwright() as a:
 b=a.chromium.launch(args=['--enable-unsafe-swiftshader'])
 p=b.new_page();p.set_default_timeout(16000);errors=[]
 p.on("pageerror",lambda e:errors.append(str(e)[:95]))
 p.goto(url+'/globe/watch/',wait_until='domcontentloaded')
 p.wait_for_timeout(3900)
 print('health',p.locator('#pulse').inner_text(),errors)
 print(p.evaluate("Object.fromEntries(feeds.map(k=>[k,cache[k]?.data.length]))"))
 print(p.locator('#PHEB').inner_text()[:170]);print(p.locator('#nws').inner_text()[:190])
 assert p.evaluate('cache.nws?.ok && cache.usgs?.ok && beat>0')
 p.locator('#filter').fill('ZZZnomatch');assert '0 matching' in p.locator('#nws').inner_text()
 p.locator('#filter').fill('')
 p.evaluate("cache.nws.at=now()-180;status()")
 assert 'Unavailable' in p.locator('#nws').inner_text()
 print('age cutoff passed')
 p.evaluate("pull('nws')")
 assert p.evaluate("cache.nws.ok")
 def damage(route):
  r=route.fetch();j=r.json();j['signature']='AAAA'+j['signature'][4:];route.fulfill(response=r,json=j)
 p.route('**/nws.signed',damage)
 p.evaluate("pull('nws')")
 assert p.evaluate('cache.nws===null')
 print('tamper rejected',errors)
 if len(sys.argv)>2:
  p.goto(url+'/globe/',wait_until='domcontentloaded')
  p.set_default_timeout(40000)
  p.locator('[data-k=qlist] button').filter(has_text='Turkey').first.click()
  print(p.locator('.og-card').inner_text()[:500])
 assert not errors,errors
 b.close()
