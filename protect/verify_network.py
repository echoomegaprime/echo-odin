import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as a:
 b=a.chromium.launch(args=['--disable-webgl'])
 first=b.new_page();second=b.new_page();errors=[]
 for p in (first,second):
  p.on('pageerror',lambda e:errors.append(str(e)) or print('error',str(e)[:120]))
  p.set_default_timeout(60000)
  p.goto(sys.argv[1]+'/globe/watch/',wait_until='domcontentloaded')
  p.click('#circle summary')
 first.click('#makeRoom')
 first.wait_for_function("document.querySelector('#roomState').textContent.includes('Group open')")
 first.fill('#member','Release verification')
 first.click('#well')
 first.wait_for_selector('#members p')
 second.fill('#roomCode',first.evaluate("localStorage.getItem('odin.safe.circle')"))
 second.click('#enterRoom')
 second.wait_for_selector('#members p')
 assert 'I’m safe' in second.locator('#members').text_content()
 second.fill('#member','Second device')
 second.click('#received')
 second.wait_for_selector('#members p:nth-child(2)')
 first.reload(wait_until='domcontentloaded')
 first.locator('#circle').evaluate("e=>e.open=true")
 first.wait_for_selector('#members p:nth-child(2)')
 assert 'Message received' in first.locator('#members').text_content()
 for p in [second,first]:
  p.click('#exitRoom')
  p.wait_for_function("document.querySelector('#roomState').textContent.includes('Left group')")
  p.click('#network summary')
  p.click('#joinPush')
  assert 'Select a saved' in p.locator('#pushState').text_content()
 assert not errors
 print('PASS two isolated browsers, encrypted round trip, acknowledgment, leave, consent gate')
