import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as a:
 b=a.chromium.launch(args=['--enable-unsafe-swiftshader'])
 p=b.new_page()
 p.set_default_timeout(50000)
 p.on('pageerror',lambda e: print('Error',str(e)[:120]))
 p.goto(sys.argv[1]+'/globe/#midland',wait_until='domcontentloaded')
 card=p.locator('#atlasBox aside')
 for city in ['Midland','Odessa']:
  if city=='Odessa':p.locator('#atlasBox').get_by_text(city,exact=True).click()
  card.get_by_text(city+' area',exact=False).first.wait_for()
  p.wait_for_function("document.querySelector('#atlasBox aside img')?.naturalWidth>0")
  print(city,card.inner_text()[:190])
  card.get_by_text('Street map here').click()
  p.locator('iframe[title^="Street map"]').wait_for()
  assert p.locator('#atlasBox a[href^="https://earth.google.com/"]').count()==1
  p.get_by_text('Close street map',exact=True).click()
 print('PASS')
 b.close()
