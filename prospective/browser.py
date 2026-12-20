from playwright.sync_api import sync_playwright
import sys
with sync_playwright() as a:
 b=a.chromium.launch(args=['--disable-webgl']);p=b.new_page()
 p.set_default_timeout(18000)
 p.on('pageerror',lambda e:print('error',str(e)[:100]))
 p.goto(sys.argv[1]+'/globe/watch/',wait_until='domcontentloaded')
 p.wait_for_function('document.querySelector("#trialState").textContent.includes("issued")')
 print(p.locator('#trialState').inner_text(),p.locator('#trialResults').inner_text())
 p.click('#experiment details summary')
 assert p.locator('#trialZones p').count()==6
 if 'https:' in sys.argv[1]:p.wait_for_function('document.querySelector("#pulse").textContent.includes("8 of 8")')
 for w in [1440,390]:
  p.set_viewport_size(dict(width=w,height=850));assert p.locator('#experiment').bounding_box()['width']<=w
 print('PASS')
