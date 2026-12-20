from playwright.sync_api import sync_playwright
import sys
with sync_playwright() as a:
 b=a.chromium.launch(args=['--disable-webgl'])
 for w,h in [(390,844),(1440,900),(1024,768)]:
  p=b.new_page(viewport=dict(width=w,height=h))
  p.goto(sys.argv[1]+'/globe/solar/',wait_until='domcontentloaded')
  p.wait_for_timeout(900)
  print(w,p.evaluate("""()=>{let r=el.getBoundingClientRect();return bodies.map(({o},i)=>{let v=o.position.clone().project(C),q=document.elementFromPoint(r.left+(1+v.x)*r.width/2,r.top+(1-v.y)*r.height/2);return q===el||q?.classList.contains('target')?i:q?.tagName+'#'+q?.id})}"""))
  p.close()
