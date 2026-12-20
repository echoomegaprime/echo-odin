from playwright.sync_api import sync_playwright
import sys
with sync_playwright() as a:
 for lite in [True,False]:
  b=a.chromium.launch(args=['--disable-webgl'] if lite else ['--enable-unsafe-swiftshader'])
  p=b.new_page(viewport={'width':1180,'height':780},device_scale_factor=2)
  p.set_default_timeout(45000);p.on('pageerror',lambda e:print('error',str(e)[:135]))
  p.goto(sys.argv[1]+'/globe/solar/?object=-143205',wait_until='domcontentloaded')
  p.wait_for_function('typeof detailCount!="undefined" && (R.lite||detailCount===13)')
  print(p.evaluate("[!!R.lite,detailCount,tex.earth_daymap.image?.width,R.getPixelRatio?.(),$('#boot').hidden,liveMode,!!flat,!!ready]"))
  assert p.evaluate('!!R.lite')==lite
  p.wait_for_timeout(2500);print(p.evaluate("[bodies[0].label.textContent,document.querySelector('#burst')?.innerText]"))
  p.select_option('#body','3')
  p.click('#zin');print(p.evaluate('[focus,zoom,!!stream3.visible]'))
  assert p.evaluate('focus===3&&zoom>1&&liveMode')
  b.close()
