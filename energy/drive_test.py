import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as a:
 b=a.chromium.launch(args=['--disable-webgl']);p=b.new_page()
 p.set_default_timeout(55000)
 p.on('pageerror',lambda e:print('ERROR',str(e)[:160]))
 p.goto(sys.argv[1]+'/globe/solar/',wait_until='domcontentloaded')
 p.wait_for_timeout(1700)
 print(p.locator('#boot').text_content()[:90],p.locator('#stamp').text_content(),p.locator('#energyNow').text_content())
 before=p.locator('#stamp').text_content()
 p.press('#dial','ArrowRight');p.wait_for_timeout(1200)
 assert p.locator('#stamp').text_content()!=before and p.locator('#weather').is_hidden()
 for i in ['0','1']:
  p.select_option('#event',i);p.click('#peak');p.wait_for_selector('#eye')
  print(p.locator('#status').inner_text(),p.locator('#kind').inner_text())
 p.click('#watch');p.wait_for_timeout(800);p.click('#play')
 p.click('#now');p.wait_for_selector('#weather')
 print('PASS')
 for w in (1440,390,320):
  p.set_viewport_size(dict(width=w,height=840))
  print(w,p.locator('#jump b').inner_text(),p.locator('#jump').evaluate('e=>[e.scrollWidth,e.clientWidth]'))
  assert p.locator('#jump').evaluate('e=>e.scrollWidth<=e.clientWidth') and p.locator('#jump b').evaluate('e=>parseFloat(getComputedStyle(e).gap)>4')
 p.goto(sys.argv[1]+'/globe/watch/',wait_until='domcontentloaded')
 p.click('#worldDesk summary')
 p.wait_for_selector('#globalData small')
 print(p.locator('#globalData small').inner_text())
 p.wait_for_selector('#trialResults details summary')
 print('ALL PASS')
