"""Real Chrome verification of file://, HTTP, offline fallback and mobile."""
import json,threading,http.server,functools
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'verification';out.mkdir(exist_ok=True);errors=[];checks=[]
 handler=functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(ROOT/'docs'))
 server=http.server.ThreadingHTTPServer(('127.0.0.1',0),handler);threading.Thread(target=server.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
  page=browser.new_page(viewport={'width':1440,'height':1100},device_scale_factor=2);page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto((ROOT/'docs/index.html').as_uri());page.wait_for_selector('html[data-ready="true"]')
  assert page.title()=='中国核心城市楼市周期观察';assert page.locator('.signals .signal').count()==5
  assert not page.locator('#audit').evaluate('(e)=>e.open')
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
  page.screenshot(path=str(out/'dashboard_v3_desktop.png'),full_page=True);checks.append('desktop file://')
  page.locator('#city-chart .legend button').nth(1).click();assert page.locator('#city-chart .legend button.off').count()==1
  page.locator('#city-tabs button[data-v="mom"]').click();assert page.locator('#city-tabs .active').inner_text()=='月度环比 %'
  page.locator('#city-chart .range[data-r="3"]').click()
  hit=page.locator('#city-chart .hit');hit.hover();assert page.locator('#city-chart .crosshair').get_attribute('visibility')=='visible';assert page.locator('#city-chart .tip').is_visible();checks.append('legend + tab + range + crosshair tooltip')
  for tab in ['deleveraging','ratio']:page.locator('#national-tabs [data-v="'+tab+'"]').click()
  for group,values in [('regional',['demand_yoy','term_share','loan_yoy']),('hk',['yield','volume','indices']),('macro',['inflation','gdp','money'])]:
   for value in values:page.locator('#'+group+'-tabs [data-v="'+value+'"]').click()
  page.locator('[data-info="cities"]').click();assert page.locator('#popover').is_visible();page.keyboard.press('Escape');checks.append('all tabs + methodology popover')
  page.locator('#audit summary').click();page.locator('#search').fill('香港无此字段');assert page.locator('#audit-body tr').count()==0;page.locator('#search').fill('');page.locator('#status').select_option('MANUAL');assert page.locator('#audit-body tr').count()==2;page.locator('#audit summary').click();checks.append('audit search + manual filter')
  page.locator('#theme').click();assert page.locator('body').evaluate('(e)=>e.classList.contains("dark")');page.locator('#theme').click()
  page.set_viewport_size({'width':390,'height':844});page.reload();page.wait_for_selector('html[data-ready="true"]');assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');assert page.evaluate('''()=>[...document.querySelectorAll('.plot svg')].every(svg=>{const a=[...svg.querySelectorAll('.xtick')].map(t=>t.getBoundingClientRect());return a.every((r,i)=>i===0||r.left>=a[i-1].right-1);})''');page.screenshot(path=str(out/'dashboard_v3_mobile.png'),full_page=True);checks.append('390px mobile no overflow + nonoverlapping date labels')
  page.goto('http://127.0.0.1:%d/index.html'%server.server_port);page.wait_for_selector('html[data-ready="true"]');checks.append('HTTP JSON')
  page.route('**/dashboard_data.json',lambda route:route.abort());page.reload();page.wait_for_selector('html[data-ready="true"]');checks.append('HTTP JSON failure inline fallback')
  assert page.locator('img').count()==0;assert not errors,errors
  browser.close()
 server.shutdown();report={'status':'PASS','checks':checks,'js_errors':errors,'screenshots':['verification/dashboard_v3_desktop.png','verification/dashboard_v3_mobile.png']};(out/'browser_v3_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
