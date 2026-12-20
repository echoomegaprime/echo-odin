from playwright.sync_api import sync_playwright
import time
with sync_playwright() as a:
 b=a.chromium.launch();p=b.new_page()
 p.goto('https://odinthor.echo-op.com/globe/watch/',wait_until='domcontentloaded')
 p.wait_for_function('beat>0 && feeds.every(k=>cache[k]?.ok)',timeout=25000)
 initial=p.evaluate("cache.usgs.at")
 print("Initial",initial)
 p.context.set_offline(True)
 p.wait_for_timeout(24500)
 print("Offline",p.locator('#pulse').inner_text())
 p.context.set_offline(False)
 p.wait_for_function("t=>cache.usgs?.at>t && now()-beat<15 && feeds.every(k=>cache[k]?.ok) && document.querySelector('#pulse').innerText.includes('8 of 8')",arg=initial,timeout=75000)
 print('Recovered',p.locator('#pulse').inner_text(),p.evaluate('cache.usgs.at'))
 b.close()
