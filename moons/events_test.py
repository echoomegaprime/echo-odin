from playwright.sync_api import sync_playwright
import sys
with sync_playwright() as a:
 b=a.chromium.launch(args=['--disable-webgl'])
 p=b.new_page(viewport=dict(width=1440,height=900));p.set_default_timeout(18000)
 p.goto(sys.argv[1]+'/globe/solar/',wait_until='domcontentloaded')
 p.click('#openAtlas')
 p.click('[data-key="501"]')
 p.wait_for_selector('#notesA summary:has-text("Eclipses")')
 p.click('#notesA summary:has-text("Eclipses")')
 p.click('#notesA summary:has-text("Juno")')
 print(p.locator('#notesA').inner_text()[:860])
 assert p.locator('#notesA canvas').is_visible()
 assert 'Laplace' in p.locator('#notesA').inner_text()
 p.click('#recordA summary');assert 'Io' in p.locator('#rawA').inner_text()
 print('PASS')
