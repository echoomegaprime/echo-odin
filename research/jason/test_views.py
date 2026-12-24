"""Browser acceptance for public model views. Run from the repository root.

Supply two optional public captures via MODEL2_CAPTURE and ECHO_CAPTURE.
No external requests, signing keys, real user settings or hazard notifications.
"""
import datetime as dt
import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory="public", **kwargs)

    def log_message(self, *args):
        pass


def points(n):
    return [dict(name=f"Example {i}", lat=i, lon=i) for i in range(n)]


def main():
    raw = {"axis_meridian": -120.5, "live": {"updated_utc": "2020-01-01T00:00:00Z"},
           "zones": [{"name": "test", "polygons": [[[0,0],[1,1],[1,0]]]}],
           "known_points": points(12), "cross_points": points(20), "v2_nodes": points(4)}
    if "MODEL2_CAPTURE" in os.environ:
        raw = json.loads(Path(os.environ["MODEL2_CAPTURE"]).read_text())
    echo = {}
    if "ECHO_CAPTURE" in os.environ:
        echo = json.loads(Path(os.environ["ECHO_CAPTURE"]).read_text())
    owner = json.loads(Path("public/globe/data/jason-odin-thor.json").read_text())
    assert owner["status"] == "disconnected"
    errors = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:" + str(server.server_port)
    with sync_playwright() as a:
        b = a.chromium.launch(executable_path=os.environ.get("CHROMIUM"),
                              args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"])
        p = b.new_page(viewport={"width": 800, "height": 720}, reduced_motion="reduce")
        now = dt.datetime.now(dt.timezone.utc)
        if echo:
            signed = json.loads(echo["message"])
            # Replay at the signed checkpoint, including a real coverage gap.
            now = dt.datetime.fromtimestamp(signed["checked"]+1, dt.timezone.utc)
            p.clock.set_fixed_time(now)
        p.set_default_timeout(25000)
        p.on("pageerror", lambda error: errors.append(str(error)))
        def route(r):
            u = urlsplit(r.request.url)
            if u.path.endswith("/trial-signed.json"):
                return r.fulfill(json=echo)
            if u.path.endswith("/jason-odin-thor.json"):
                return r.fulfill(json=owner)
            if u.hostname == "themostunlikely.github.io" and u.path.endswith("/data/odin.json"):
                return r.fulfill(json=raw, headers={"Access-Control-Allow-Origin":"*"})
            if u.path in ("/snapshot.json","/earthquakes.geojson"):
                return r.fulfill(json={})
            if r.request.url.startswith(base + "/"):
                return r.continue_()
            return r.abort()

        p.route("**/*", route)
        p.goto(base + "/globe/", wait_until="domcontentloaded")
        p.wait_for_function("window.__odinGlobe?.isReady && document.querySelector('#model-watch')")
        # Stop animation during DOM checks. Geometry changes still happen on the real scene.
        p.evaluate("window.__odinGlobe.paused=true")
        def choose(name):
            p.locator(f'[data-model="{name}"]').click()
            assert p.locator("html").get_attribute("data-view") == name

        def groups():
            return p.evaluate("window.__odinGlobe.scene.children.map(x=>x.name).filter(x=>x.includes('Jason'))")

        def isolated():
            assert p.evaluate("""()=>{const g=window.__odinGlobe;return !g.layers.odin&&
                !g.layers.thor&&!g.layers.zones&&!g.layers.junction&&g.layers.quakes&&
                !g.beaconGroup.visible&&!g.junctionGroup.visible&&!g.earthU.odinOn.value}""")
            assert not p.locator(".og-score").is_visible()
            assert not p.locator(".og-zones").is_visible()

        if echo:
            p.wait_for_function("document.querySelector('#forward').textContent.includes('Signed trial')")
            if signed["gaps"]:
                assert "hourly gap" in p.locator("#forward").text_content()
                assert "Coverage gap" in p.locator("#model-watch").inner_text()
        p.locator('[data-l=thor]').evaluate("b=>b.click()")
        choose("model-2")
        p.wait_for_selector("#jgrid select", state="attached")
        assert groups() == ["Jason Bell · Odin Grid"]
        assert str(len(raw["zones"])) + " zones" in p.locator("#model-watch").inner_text()
        isolated()
        p.locator("#jgrid header button").nth(1).click()
        assert p.locator("#jgrid select").is_visible()
        choose("odin-thor")
        isolated()
        assert groups() == []
        assert "No Odin-Thor feed" in p.locator("#model-watch").inner_text()
        choose("echo")
        assert groups() == []
        assert p.evaluate("window.__odinGlobe.layers.odin && !window.__odinGlobe.layers.thor")
        p.go_back()
        assert p.locator("html").get_attribute("data-view") == "odin-thor"
        p.locator("#model-watch>button").click()
        p.wait_for_selector("#model-comparison footer button:enabled")
        assert p.locator("#model-comparison section").count() == 3
        if echo:
            assert str(json.loads(echo["message"])["scored"]) + " scored" in p.locator("#model-comparison").inner_text()
            echo["message"] += " "
        owner.update(status="published",revision="test",paths=[[[10,20],[12,22]]],
                     issued_utc=(now-dt.timedelta(minutes=1)).isoformat(),
                     valid_until_utc=(now+dt.timedelta(minutes=1)).isoformat())
        p.locator("#model-comparison footer button").click()
        p.wait_for_selector("#model-comparison footer button:enabled")
        assert "Unavailable" in p.locator("#model-comparison section").first.inner_text()
        assert groups() == ["Jason Bell · Odin-Thor projection"]
        owner["model"]="wrong"
        p.locator("#model-comparison footer button").click()
        p.wait_for_selector("#model-comparison footer button:enabled")
        assert groups() == []
        p.keyboard.press("Escape")
        choose("model-2")
        for w in (320,360,390,760,1024,1440):
            p.set_viewport_size({"width":w,"height":820})
            assert p.evaluate("""()=>{const bar=document.querySelector('#model-watch').getBoundingClientRect()
                return bar.bottom<=document.querySelector('#app').getBoundingClientRect().top &&
                    [...document.querySelectorAll('#model-watch button')].every(b=>{
                      const r=b.getBoundingClientRect()
                      return r.left>=0 && r.right<=innerWidth && r.top>=bar.top && r.bottom<=bar.bottom
                    })}"""), w
        p.set_viewport_size({"width": 390, "height": 840})
        p.goto(base+"/",wait_until="domcontentloaded")
        f=p.frame_locator(".hero-globe")
        f.locator('[data-model=model-2]').click()
        p.wait_for_function("document.querySelector('#open-globe').href.endsWith('?model=model-2')")
        assert f.locator('[data-model=model-2]').get_attribute('aria-pressed')=='true'
        # A renderer failure must not substitute an Echo diagram for Jason's model.
        p.add_init_script("""const getContext=HTMLCanvasElement.prototype.getContext;
            HTMLCanvasElement.prototype.getContext=function(kind,...args){
              return kind.startsWith('webgl')?null:getContext.call(this,kind,...args)
            }""")
        p.goto(base+'/globe/?model=odin-thor',wait_until="domcontentloaded")
        p.wait_for_selector(".og-fail")
        assert not p.locator(".og-fail img").is_visible()
        assert "3D view unavailable" in p.locator("#model-watch").inner_text()
        assert not errors, errors
        print("PASS: 3 views, independent sources, failed projection removal, score isolation, layer restoration, history, six widths, Home iframe")
        b.close()
    server.shutdown()
    server.server_close()


if __name__=="__main__":
    main()
