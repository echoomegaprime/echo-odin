from playwright.sync_api import sync_playwright
import sys
with sync_playwright() as a:
 b=a.chromium.launch(args=['--enable-unsafe-swiftshader' if 'gpu' in sys.argv else '--disable-webgl'])
 p=b.new_page(viewport=dict(width=1440,height=900));p.set_default_timeout(35000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)) or print('error',str(e)[:120]))
 for path in ['solar/','']:
  p.goto(sys.argv[1]+'/globe/'+path,wait_until='domcontentloaded')
  p.wait_for_function("document.querySelector('#energyNow')?.textContent.includes('km/s')")
  print(path,p.locator('#energyNow').text_content(),p.locator('#energyFacts').text_content(),p.locator('#energyNow').bounding_box())
  if path:
   p.wait_for_selector('#solarWind:visible')
   print(p.locator('#solarWind g').get_attribute('transform'),p.locator('#solarWind path').first.get_attribute('d'))
   if not p.locator('#windSwitch').is_visible():p.click('#weather summary')
   p.uncheck('#windSwitch');p.wait_for_selector('#solarWind',state='hidden')
   p.check('#windSwitch');p.wait_for_selector('#solarWind:visible')
  p.set_viewport_size(dict(width=390,height=840));p.wait_for_timeout(550)
  print('mobile',p.locator('#energyNow').bounding_box())
  assert not errors
 print('PASS')
