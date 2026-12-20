from playwright.sync_api import sync_playwright
import sys
with sync_playwright() as a:
 b=a.chromium.launch(args=['--enable-unsafe-swiftshader'])
 p=b.new_page();p.set_default_timeout(16000)
 p.on('pageerror',lambda e:print('error',str(e)[:110]))
 url=sys.argv[1]+'/globe/'
 p.goto(url,wait_until='domcontentloaded')
 p.wait_for_function("document.querySelector('#forward')?.textContent.includes('pending')")
 for w in (1440,390):
  p.set_viewport_size(dict(width=w,height=850));p.wait_for_timeout(450)
  assert p.locator('[data-k=score2]+span').text_content()=='Historical hits'
  assert p.locator('#weather').count()
  print(w,p.locator('#forward').text_content(),p.locator('#forward').bounding_box())
 p.route('**/trial-signed.json',lambda r:r.abort())
 p.reload(wait_until='domcontentloaded')
 p.wait_for_function("document.querySelector('#forward')?.textContent.includes('unavailable')")
 p.unroute('**/trial-signed.json')
 p.goto(url+'watch/',wait_until='domcontentloaded')
 p.wait_for_function("document.querySelector('#trialResults').textContent.includes('recheck')")
 p.wait_for_function("document.querySelector('#nws').textContent.includes('highest severity')")
 p.fill('#filter','Midland');p.check('#keepArea');p.reload(wait_until='domcontentloaded')
 p.wait_for_selector('#nws button')
 assert p.input_value('#filter')=='Midland'
 p.click('#nws button');assert not p.input_value('#filter')
 p.route('**/nws.signed',lambda r:r.abort());p.reload(wait_until='domcontentloaded')
 p.wait_for_function("document.querySelector('#nws').textContent.includes('Unavailable')")
 print('PASS Earth, failure handling, recheck, NWS filter persistence and clear')
