from playwright.sync_api import sync_playwright
import sys
with sync_playwright() as a:
 b=a.chromium.launch(args=['--disable-webgl'])
 c=b.new_context();p=c.new_page();p.set_default_timeout(20000)
 errs=[];p.on('pageerror',lambda e:errs.append(str(e)[:140]) or print('ERR',str(e)[:140]))
 p.on('requestfailed',lambda r:print('NWS failure',r.failure) if 'weather.gov/alerts' in r.url else None)
 p.on('response',lambda r:print('NWS',r.status) if 'weather.gov/alerts' in r.url else None)
 p.goto(sys.argv[1]+'/globe/watch/#protect',wait_until='domcontentloaded')
 for w in [390,1440]:
  p.set_viewport_size(dict(width=w,height=840))
  assert p.evaluate('document.querySelector("#protect").scrollWidth<=document.querySelector("#protect").clientWidth')
 for s,v in [('placeName','Midland'),('north','31.9973'),('east','-102.0779')]:p.fill('#'+s,v)
 p.check('#placeForm input[type=checkbox]');p.click('#placeForm .primary')
 p.wait_for_function("document.querySelector('#locations').textContent.includes('NWS checked')")
 p.wait_for_function("document.querySelector('#locations').textContent.includes('USGS M2.5+')")
 p.click('summary:text("Evacuation, shelters")');p.click('#findShelters');p.wait_for_function("document.querySelector('#shelters').textContent.includes('FEMA checked')");print(p.locator('#shelters').inner_text()[:110])
 print(p.locator('#locations').inner_text()[:240])
 p.click('summary:text("Family check-in")');p.fill('#meeting','Midland');p.click('#savePlan')
 p.wait_for_function("document.querySelector('#offlineState').textContent.includes('ready')")
 assert p.locator('#safe').get_attribute('href').startswith('sms:')
 print(p.evaluate('navigator.serviceWorker.controller?.scriptURL'),p.evaluate('caches.keys()'))
 c.set_offline(True)
 p.wait_for_function("document.querySelector('#locations').textContent.includes('Offline')")
 p.reload(wait_until='domcontentloaded')
 assert p.input_value('#meeting')=='Midland'
 assert 'NWS checked' not in p.locator('#locations').inner_text()
 print('Offline reload PASS')
 c.set_offline(False)
 p.locator('#locations button').first.click()
 assert not p.locator('.place').count()
 assert not errs,errs
 print('PASS')
