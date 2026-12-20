from playwright.sync_api import sync_playwright
import sys
with sync_playwright() as a:
 b=a.chromium.launch(args=['--disable-webgl'] if len(sys.argv)<3 else ['--enable-unsafe-swiftshader'])
 p=b.new_page(viewport={'width':1440,'height':900});p.set_default_timeout(14000)
 errs=[];p.on('pageerror',lambda e:(print('ERROR',str(e)[:120]),errs.append(e)))
 p.goto(sys.argv[1]+'/globe/solar/',wait_until='domcontentloaded')
 p.click('#openAtlas')
 p.wait_for_function("document.querySelector('#legendA').innerText.includes('115/115')")
 print(p.locator('#legendA').inner_text())
 p.click('[data-key="502"]');p.wait_for_function('document.querySelector("#portrait").naturalWidth>10')
 print(p.locator('#detailA').inner_text()[:380])
 p.click('#plusA');assert '1.55' in p.locator('#portrait').evaluate('e=>e.style.transform')
 p.click('#trackA');p.wait_for_timeout(600);p.locator('#skyA').click();assert p.locator('#portrait').is_visible()
 for g,n in [('Earth',1),('Mars',2),('Jupiter',115),('Saturn',292),('Uranus',29),('Neptune',16),('Pluto',5),('Dwarf planets',5),('Interstellar',3),('Asteroid belt',250),('Kuiper belt & beyond',250),('Spacecraft',1)]:
  p.select_option('#systemA',g)
  p.wait_for_function('n=>document.querySelectorAll("#itemsA button").length>=n',arg=n)
  p.wait_for_timeout(450)
  print(g,p.locator('#legendA').inner_text(),p.locator('#itemsA button').count())
  assert p.locator('#itemsA button:disabled').count()==0
  if g=='Saturn':
   p.click('[data-key="635"]');assert 'catalog only' in p.locator('#coordsA').inner_text()
 p.click('#exitA');p.select_option('#body','5');p.click('#satLink')
 p.click('[data-key="401"]');assert 'Phobos' in p.locator('#nameA').inner_text()
 p.set_viewport_size(dict(width=390,height=844));p.wait_for_timeout(450)
 p.click('#listA') if not p.locator('#findA').is_visible() else None
 p.fill('#findA','Charon');p.click('[data-key="901"]');p.click('#infoA') if not p.locator('#nameA').is_visible() else None
 print('mobile',p.locator('#nameA').inner_text());assert not errs
 print('PASS')
