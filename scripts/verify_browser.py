"""Optional local acceptance: pip install playwright; use an installed Chrome."""
import functools,http.server,json,os,threading
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
class QuietHandler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*args):pass

def main():
 verification=ROOT/'verification';verification.mkdir(exist_ok=True)
 handler=functools.partial(QuietHandler,directory=str(ROOT/'docs'));server=http.server.ThreadingHTTPServer(('127.0.0.1',0),handler);threading.Thread(target=server.serve_forever,daemon=True).start();url='http://127.0.0.1:%d/'%server.server_port;checks=[]
 with sync_playwright() as p:
  executable=os.environ.get('CHROME_EXECUTABLE','/Applications/Google Chrome.app/Contents/MacOS/Google Chrome');browser=p.chromium.launch(executable_path=executable,headless=True)
  context=browser.new_context(viewport={'width':1440,'height':1000},device_scale_factor=1);page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto((ROOT/'docs/index.html').as_uri());page.wait_for_function('window.__DASHBOARD_READY__ === true')
  assert page.locator('section').count()==6;assert page.locator('#audit-rows tr').count()==106;assert page.locator('#load-mode').inner_text()=='本地内联';checks.append('file:// inline load, six modules,106 audit rows')
  page.screenshot(path=str(verification/'dashboard_desktop.png'),full_page=True)
  page.locator('#theme').click();assert page.locator('html').get_attribute('data-theme')=='light';page.locator('#theme').click();checks.append('dark/light switch')
  page.locator('#pessimism svg rect').first.hover();assert page.locator('#tooltip').is_visible();assert '居民净存款' in page.locator('#tooltip').inner_text();checks.append('SVG tooltip exact values')
  page.locator('#status').select_option('MANUAL');assert page.locator('#audit-rows tr').count()==2;page.locator('#status').select_option('ALL')
  page.locator('#search').fill('sh_household_loans');assert 0<page.locator('#audit-rows tr').count()<106;page.locator('#search').fill('');page.locator('[data-module="宏观"]').click();assert 0<page.locator('#audit-rows tr').count()<106;checks.append('manual filter, keyword search,module tabs')
  page.goto(url);page.wait_for_function('window.__DASHBOARD_READY__ === true');assert page.locator('#load-mode').inner_text()=='在线 JSON';checks.append('HTTP JSON loading')
  page.route('**/dashboard_data.json',lambda route:route.abort());page.reload();page.wait_for_function('window.__DASHBOARD_READY__ === true');assert page.locator('#load-mode').inner_text()=='内联回退';checks.append('HTTP JSON failure falls back to inline')
  mobile=context.new_page();mobile.set_viewport_size({'width':390,'height':844});mobile.on('pageerror',lambda e:errors.append(str(e)));mobile.goto((ROOT/'docs/index.html').as_uri());mobile.wait_for_function('window.__DASHBOARD_READY__ === true');assert mobile.evaluate('document.documentElement.scrollWidth <= window.innerWidth'),mobile.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})');mobile.screenshot(path=str(verification/'dashboard_mobile.png'),full_page=True);checks.append('390px mobile, no page overflow')
  assert not errors,errors;checks.append('zero page JavaScript errors');browser.close()
 server.shutdown();result={'status':'PASS','checks':checks,'screenshots':['verification/dashboard_desktop.png','verification/dashboard_mobile.png']};(verification/'browser_acceptance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
