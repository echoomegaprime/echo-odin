"""Exercise enrollment only in a fresh private browser with a public city-center point."""
import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as a:
 ctx=a.chromium.launch_persistent_context('',channel='chromium',args=['--disable-webgl'],permissions=['notifications'])
 p=ctx.new_page()
 p.set_default_timeout(45000)
 p.on('pageerror',lambda e:print('page error',str(e)[:75]))
 p.goto(sys.argv[1]+'/globe/watch/',wait_until='domcontentloaded')
 p.wait_for_function('navigator.serviceWorker.controller!==null')
 for s,v in [('placeName','Midland verification'),('north','31.9973'),('east','-102.0779')]:p.fill('#'+s,v)
 p.check('#placeForm input[type=checkbox]');p.click('#placeForm .primary')
 p.click('#network summary');p.check('#pushConsent')
 print('Push API',p.evaluate("typeof PushManager"),p.evaluate("Notification.permission"))
 p.click('#joinPush')
 try:
  p.wait_for_function("!document.querySelector('#joinPush').disabled")
  print('Enrollment',p.locator('#pushState').text_content()[:88])
  if 'incomplete' in p.locator('#pushState').text_content():raise RuntimeError('Enrollment rejected')
  if not p.evaluate("!!localStorage.getItem('odin.safe.device')"):raise RuntimeError('No browser subscription')
  blank=ctx.new_page()
  p.close()
  blank.wait_for_timeout(72000)
  p=ctx.new_page()
  p.goto(sys.argv[1]+'/globe/watch/',wait_until='domcontentloaded')
  p.click('#network summary')
  p.wait_for_function("document.querySelector('#pushState').textContent.includes('· sent')",timeout=90000)
  p.wait_for_function("navigator.serviceWorker.ready.then(r=>r.getNotifications({tag:'setup'})).then(n=>n.length>0)",timeout=40000)
  print('Setup push received, no NWS alerts activated')
 finally:
  if p.is_closed():
   p=ctx.new_page();p.goto(sys.argv[1]+'/globe/watch/',wait_until='domcontentloaded');p.click('#network summary')
  p.click('#stopPush')
  p.wait_for_function("!localStorage.getItem('odin.safe.device')")
  print('Isolated enrollment cleared')
