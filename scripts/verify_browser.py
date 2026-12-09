"""V4 real Chrome checks: offline/HTTP data, interactions, both viewports."""
import json,threading,http.server,functools
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'verification';out.mkdir(exist_ok=True);errors=[];checks=[]
 server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(ROOT/'docs')));threading.Thread(target=server.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
  page=browser.new_page(viewport={'width':1440,'height':1100},device_scale_factor=2);page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto((ROOT/'docs/index.html').as_uri());page.wait_for_selector('html[data-ready="true"]',timeout=20000)
  assert page.locator('.matrix-row').count()==12
  assert not page.locator('#audit').evaluate('(e)=>e.open')
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
  assert page.evaluate('getComputedStyle(document.body).backgroundColor')=='rgb(11, 14, 20)'
  checks.append('file:// V4 inline fallback; charcoal default; 12 signal rows; collapsed audit')
  page.locator('.matrix-row[data-target="income"]').first.click();assert page.locator('#income').evaluate('(e)=>e.classList.contains("flash")');checks.append('signal matrix drill-down highlight')
  page.locator('#earn-scope [data-v="full"]').click();full=page.locator('#earn-chart svg').inner_html();page.locator('#earn-scope [data-v="excluding_insurance_nonbank"]').click();assert full!=page.locator('#earn-chart svg').inner_html()
  page.locator('#earn-index [data-v="000905"]').click();page.locator('#earn-index [data-v="000300"]').click();assert page.locator('#earn-warning').inner_text();checks.append('earnings index + scope switch; outlier banner')
  page.locator('#city-tabs [data-v="aligned"]').click();assert 'T+' in page.locator('#city-chart svg').text_content();page.locator('#city-tabs [data-v="mom"]').click();page.locator('#city-tabs [data-v="price"]').click()
  page.locator('#city-chart .legend button').nth(1).click();assert page.locator('#city-chart .legend button.off').count()==1;page.locator('#city-chart .legend button').nth(1).click();page.locator('#city-chart .hit').hover();assert page.locator('#city-chart .tip').is_visible();checks.append('own peak + T=0 + MoM tabs; legend and crosshair')
  page.locator('#play').click();page.wait_for_timeout(800);assert page.locator('#play').inner_text()=='Ⅱ 暂停';page.locator('#play').click()
  page.locator('#timeline').evaluate('(e)=>{e.value=5;e.dispatchEvent(new Event("input",{bubbles:true}));}');assert page.locator('#clock-period').inner_text()!= '2026-10'
  page.locator('#clock [data-city="上海"] circle').click();assert page.locator('#clock [data-city="北京"]').get_attribute('opacity')=='0.17'
  page.locator('#timeline').evaluate('(e)=>{e.value=e.max;e.dispatchEvent(new Event("input",{bubbles:true}));}');page.locator('#clock [data-city="上海"] circle').click();checks.append('quadrant playback; timeline scrub; city trail focus')
  for tab in ['ratio','deleveraging','leverage']:page.locator('#national-tabs [data-v="'+tab+'"]').click()
  for group,values in [('regional',['demand_yoy','term_share','loan_yoy']),('hk',['yield','volume','indices']),('macro',['inflation','gdp','money'])]:
   for value in values:page.locator('#'+group+'-tabs [data-v="'+value+'"]').click()
  page.locator('[data-info="national"]').click();assert page.locator('#popover').is_visible();page.keyboard.press('Escape')
  page.locator('#theme').click();assert page.locator('body.light').count()==1;page.locator('#theme').click();checks.append('all supporting tabs; methodology; dark/light theme')
  page.locator('#audit summary').click();page.locator('#search').fill('不存在的指标ABCDE');assert page.locator('#audit-body tr').count()==0;page.locator('#search').fill('');page.locator('#status').select_option('MANUAL');assert page.locator('#audit-body tr').count()==2;page.locator('#audit summary').click()
  page.evaluate('window.scrollTo(0,0)');page.wait_for_timeout(400);page.screenshot(path=str(out/'dashboard_v4_desktop.png'),full_page=True)
  page.locator('#cities .card').first.screenshot(path=str(out/'dashboard_v4_quadrant.png'));checks.append('desktop 1440px screenshot and quadrant close-up')
  page.set_viewport_size({'width':390,'height':844});page.reload();page.wait_for_selector('html[data-ready="true"]');assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');page.screenshot(path=str(out/'dashboard_v4_mobile.png'),full_page=True);checks.append('mobile 390px screenshot; zero horizontal overflow')
  page.goto('http://127.0.0.1:%d/index.html'%server.server_port);page.wait_for_selector('html[data-ready="true"]');page.route('**/dashboard_data.json',lambda route:route.abort());page.reload();page.wait_for_selector('html[data-ready="true"]');checks.append('HTTP JSON + failed fetch V4 inline fallback')
  assert not errors,errors;browser.close()
 server.shutdown();report={'status':'PASS','checks':checks,'js_errors':errors,'screenshots':['verification/dashboard_v4_desktop.png','verification/dashboard_v4_mobile.png','verification/dashboard_v4_quadrant.png']};(out/'browser_v4_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
