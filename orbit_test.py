from playwright.sync_api import sync_playwright
import sys
url=sys.argv[1]
with sync_playwright() as a:
 b=a.chromium.launch(args=['--disable-webgl'])
 p=b.new_page(viewport=dict(width=1440,height=900),has_touch=True);p.set_default_timeout(16000);errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)[:130]))
 p.goto(url+'/globe/solar/',wait_until='domcontentloaded')
 p.wait_for_function('typeof fleet!="undefined"&&fleet.some(f=>f.id==="comet:1P")&&approaches.length>0')
 p.wait_for_timeout(500)
 print(p.locator('#minorStatus').inner_text(),p.evaluate('[approaches.length,fleet.filter(x=>x.obj.visible).length]'),errors)
 for selector in ['#gearPanel','#objects','#passes','#weather']:
  p.locator(selector+'>summary').click();p.locator(selector+'>summary').click()
 p.locator('#hideRail').click();p.locator('header .fold').click();p.locator('footer .fold').click()
 if p.locator('#weather').evaluate('e=>e.open'):p.locator('#weather>summary').click()
 p.wait_for_timeout(650)
 for i in range(10):
  p.evaluate('setView(-1,1.55)')
  x,y,hit=p.evaluate("""i=>{let v=bodies[i].o.position.clone().project(C),r=el.getBoundingClientRect(),x=r.left+r.width*(1+v.x)/2,y=r.top+r.height*(1-v.y)/2;return [x,y,document.elementFromPoint(x,y)?.tagName]}""",i)
  print(x,y,p.evaluate("([x,y])=>[el===document.elementFromPoint(x,y),el.getBoundingClientRect().width]",[x,y]));p.mouse.move(x,y);p.mouse.down();print(p.evaluate("[press,focus]"));p.mouse.up();print(p.evaluate("[press,focus]"),errors)
  print(i,hit,p.evaluate('focus'))
  assert p.evaluate('focus')==i
  assert p.evaluate("!scienceBox.hidden&&scienceBox.open&&scienceBox.querySelectorAll('dd').length>=(focus===4||!focus?3:10)&&document.querySelector('#calc').textContent.includes('UTC')")
 p.set_viewport_size(dict(width=390,height=844));p.evaluate('setView(-1,1.55)');p.wait_for_timeout(400)
 p.touchscreen.tap(195,422);assert p.evaluate('focus')==0
 p.click('#showRail')
 p.goto(url+'/globe/',wait_until='domcontentloaded');p.wait_for_timeout(1700)
 print('Earth',p.locator('.disclose').all_text_contents(),errors)
 for k in ['sun','quakes','layers','controls','zones','score']:
  btn=p.locator('.og-'+k+' .disclose')
  if btn.is_visible():btn.click();btn.click()
 p.goto(url+'/globe/watch/',wait_until='domcontentloaded')
 assert p.locator('article>details').count()==7
 for btn in p.locator('article>details>summary').all():btn.click();btn.click()
 print('errors',errors);assert not errors
