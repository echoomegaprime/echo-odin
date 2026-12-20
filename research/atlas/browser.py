from playwright.sync_api import sync_playwright
import sys
with sync_playwright() as pw:
 b=pw.chromium.launch(args=['--enable-unsafe-swiftshader'])
 p=b.new_page(viewport={'width':1250,'height':860})
 p.set_default_timeout(55000)
 errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)[:120]))
 p.goto(sys.argv[1]+'/globe/#layers',wait_until='domcontentloaded')
 panel=p.locator('#atlasBox')
 panel.wait_for()
 print('Layers opened')
 for k in ['field','cam','fire','quake','air','sea','ground','motion','soil','worldair','worldsea']:
  t=panel.locator('[data-atlas='+k+']')
  t.click()
  p.wait_for_function("k=>window.__odinGlobe.scene.children.some(x=>x.name==='Atlas '+k)",arg=k)
  print(t.inner_text())
  panel.locator('article button').last.wait_for()
  if k=='field':
   panel.get_by_text('▶ Replay').click()
   p.wait_for_function("document.querySelector('#atlasBox output').innerText.includes('Replay')")
   p.wait_for_function("document.querySelector('#atlasBox input').value==='1'")
   panel.get_by_text('Latest',exact=True).click()
  if k=='cam':
   panel.locator('article button').filter(has_text='Cameras').first.click()
   assert panel.locator('aside a').get_attribute('href').startswith('https://')
   print('camera link verified')
 panel.locator('article button').filter(has_text='Planes').first.click()
 print(panel.locator('aside').inner_text()[:115])
 panel.get_by_text('Follow reports',exact=True).click()
 panel.get_by_text('Stop following',exact=True).click()
 assert p.locator('#odin-grid-toggle').count()==1
 for w in [320,390,1440]:
  p.set_viewport_size({'width':w,'height':810})
  assert p.evaluate("['#jump','#atlasBox','#atlasBox section'].every(s=>{let x=document.querySelector(s);return x.scrollWidth<=x.clientWidth+2&&x.getBoundingClientRect().right<=innerWidth+1})")
 panel.get_by_text('Clear',exact=True).click()
 assert p.evaluate("!window.__odinGlobe.scene.children.some(x=>x.name.startsWith('Atlas '))")
 panel.get_by_text('Zoom to streets',exact=True).click()
 p.locator('#odinStreet .leaflet-tile-loaded').first.wait_for()
 p.keyboard.press('Escape')
 p.locator('#odinStreet').wait_for(state='detached')
 print('Street tiles and return verified')
 p.goto(sys.argv[1]+'/globe/watch/#challenger',wait_until='domcontentloaded')
 p.locator('#pairedResults tbody tr').last.wait_for()
 assert p.locator('#pairedResults tbody tr').count()==4
 print('Paired scores verified')
 print('errors',errors)
 assert not errors
 print('PASS')
 b.close()
