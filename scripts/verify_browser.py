"""V4.3 real Chrome checks: offline/HTTP data, interactions, both viewports."""
import json,threading,http.server,functools
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
SCREENSHOTS = {
 'desktop': 'dashboard_v43_desktop.png',
 'mobile': 'dashboard_v43_mobile.png',
 'hz_compounds': 'dashboard_v43_hz_compounds.png',
}
SHORT_CHARTS = ['regional', 'earn', 'sme', 'dual', 'contracts']

def verify_geometry(page):
 assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
 failures = page.evaluate("""() => {
    const plots = [...document.querySelectorAll('.plot svg')].filter(svg => svg.clientWidth);
    return plots.flatMap(svg => {
      if (/NaN|Infinity/.test(svg.innerHTML)) return [svg.getAttribute('aria-label') + ': invalid coordinate'];
      const ticks = [...svg.querySelectorAll('.xtick')];
      return ticks.flatMap((tick, i) => {
        if (!i) return [];
        const previous = ticks[i - 1];
        const gap = tick.x.baseVal[0].value - previous.x.baseVal[0].value;
        const clearance = tick.getBoundingClientRect().left - previous.getBoundingClientRect().right;
        return gap >= 64 && clearance >= 0 ? [] :
          [[svg.getAttribute('aria-label'), previous.textContent, tick.textContent, gap, clearance]];
      });
    });
 }""")
 assert not failures, failures

def verify_modal(page, key):
 page.locator('[data-info="'+key+'"]').click()
 modal = page.locator('#formula-modal')
 assert modal.is_visible()
 assert modal.locator('section').count() == 4
 assert modal.locator('pre, code').count() == 0
 if key!='score':
  assert '计算公式' in modal.inner_text() and '右侧拐点怎么看' in modal.inner_text()
 assert 'warning_lines' not in modal.inner_text()
 assert modal.evaluate("""e => {
    const r = e.getBoundingClientRect();
    return Math.abs((r.left + r.right) / 2 - innerWidth / 2) <= 1 &&
      Math.abs((r.top + r.bottom) / 2 - innerHeight / 2) <= 1 &&
      r.width <= 600 && r.left >= 10 && e.scrollWidth <= e.clientWidth;
 }""")
 return modal

def verify_clock_labels(page):
 assert page.locator('#clock svg').evaluate("""svg => {
    const labels = [...svg.querySelectorAll('.clock-label')].map(el => el.getBBox());
    return labels.length > 0 && labels.every((a, i) => labels.slice(i + 1).every(b =>
      a.x + a.width <= b.x || b.x + b.width <= a.x ||
      a.y + a.height <= b.y || b.y + b.height <= a.y));
 }""")

def verify_v42_controls(page):
 assert page.locator('#cycle-total').inner_text()==str(page.evaluate('scoreCycle(DATA).total'))
 assert page.locator('#cycle-stage').inner_text()==page.evaluate('scoreCycle(DATA).stage')
 assert page.locator('#cycle-dimensions progress').evaluate_all('nodes=>nodes.map(e=>e.value)')==page.evaluate('scoreCycle(DATA).dimensions.map(row=>row.points)')
 modal = verify_modal(page,'score')
 assert '最新同季名义累计同比' in modal.inner_text()
 page.keyboard.press('Escape')
 assert not modal.is_visible()

 note = page.locator('#notes-list details').first
 assert note.evaluate('e=>e.open')
 note.locator('summary').click()
 assert not note.evaluate('e=>e.open')
 note.locator('summary').click()
 assert note.locator('.research-chain li').count()==5

 chart = page.locator('#contracts-chart')
 for code, city, threshold, count in [('hz','杭州','7,500',1),('sh','上海','20,000',3)]:
  page.locator(f'#contracts-tabs [data-v="{code}"]').click()
  assert chart.locator('.series-bar').count()==11
  assert chart.locator('.series-bar.approx').count()==count
  assert city+' '+threshold+' 套参考' in chart.inner_text()
  bar = chart.locator('.approx').first
  bar.scroll_into_view_if_needed()
  box = bar.bounding_box()
  page.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2)
  assert '公开约数' in chart.locator('.tip').inner_text()

 for city, count, name in [('杭州',4,'欧美金融城 EFC'),('上海',5,'上海康城')]:
  page.locator(f'#compound-tabs [data-v="{city}"]').click()
  assert page.locator('.compound-card').count()==count
  assert name in page.locator('#compound-list').inner_text()
  assert page.locator('#compound-list .plot').count()==0
 verify_geometry(page)


def verify_future_entries(page):
 page.evaluate("""() => {
  const notes=DATA.research_notes.notes;
  notes.push({...notes[0], date:'2026-12-01', title:'历史手记测试'});
  renderResearchNotes();
 }""")
 assert page.locator('#notes-list details').count()==2
 assert page.locator('#notes-list details').first.evaluate('e=>e.open')
 historical = page.locator('#notes-list details').last
 assert not historical.evaluate('e=>e.open')
 historical.locator('summary').click()
 assert historical.evaluate('e=>e.open')
 page.evaluate('() => { DATA.research_notes.notes.pop(); renderResearchNotes(); }')

 page.evaluate("""() => {
   const rows=DATA.bellwether_compounds.compounds[0].monthly_transactions;
   rows.push(...['2027-01','2027-02'].map(period=>({period,avg_price_wan:3.1,source:'房见成交均价'})));
   renderCompounds('上海');
 }""")
 trend=page.locator('#compound-trend-sh-kangcheng')
 assert trend.count()==0
 page.evaluate("""() => {
   const rows=DATA.bellwether_compounds.compounds[0].monthly_transactions;
   rows.push({period:'2027-04',avg_price_wan:3.2,source:'房见成交均价',source_kind:'fangjian'});
   renderCompounds('上海');
 }""")
 assert trend.locator('.series-line').count()==1
 assert '房见月度成交均价' in trend.inner_text()
 assert trend.locator('svg circle').count()>=3
 assert '2026-12' not in trend.locator('svg').text_content()
 verify_geometry(page)
 page.evaluate("""() => {
   DATA.bellwether_compounds.compounds[0].monthly_transactions.splice(-3);
   renderCompounds('上海');
 }""")


def verify_v43_controls(page):
 assert page.locator('#city-strip .city-cih').count()==7
 assert page.locator('#city-strip').inner_text().count('70城官数较峰值')==6
 payload=page.evaluate('DATA.cih_esf_100')
 assert len(payload['national'])==12 and len(payload['cities'])==6
 assert page.locator('#cih-chart .series-line').count()==2
 assert page.locator('#cih-source a').get_attribute('href')==payload['source']
 for label in ['百城','上海','杭州']:
  assert page.locator('.matrix-row').filter(has_text='中指'+label+'二手同比').count()==1
 assert '挂牌样本同比' in page.locator('#verdicts').inner_text()
 if payload['period']=='2026-11':
  text=page.locator('#city-strip').inner_text()
  for value in ['55,196','50,429','+0.02%','-2.67%','-8.21%','-4.12%','-6.75%','-7.13%','-7.06%','+8.17%']:
   assert value in text, value
  assert '-6.39%' in page.locator('#cih-summary').inner_text()

 for city, count in [('上海',5),('杭州',4)]:
  page.locator(f'#compound-tabs [data-v="{city}"]').click()
  cards = page.locator('#compound-list .compound-card')
  assert cards.count()==count
  assert cards.locator('.compound-drop').count()==count
  assert cards.locator('.compound-price').count()==count
  assert not any(placeholder in ' '.join(cards.all_inner_texts()) for placeholder in ['待补','暂无','undefined','null'])
  summary=page.locator('#compound-city-benchmark').inner_text()
  assert city+'全市样本挂牌均价' in summary
  if payload['period']=='2026-11':
   assert ('5.52 万/㎡' if city=='上海' else '3.07 万/㎡') in summary
   if city=='杭州': assert '环比 -1.06% / 同比 -7.13%' in summary
  if city=='上海':
   renheng=page.locator('[data-compound="sh-renheng"]').inner_text()
   for value in ['仁恒河滨花园','长宁天山','9.54','95,356','2004–2006','1,740','68.5%','2.69','-5.71%','309','-27%','2026-11-29']:
    assert value in renheng, value
 verify_geometry(page)
 page.locator('#compound-tabs [data-v="上海"]').click()


def main():
 out=ROOT/'verification';out.mkdir(exist_ok=True);errors=[];checks=[]
 server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(ROOT/'docs')));threading.Thread(target=server.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
  page=browser.new_page(viewport={'width':1440,'height':1100},device_scale_factor=2);page.on('pageerror',lambda e:errors.append(str(e)))
  page.set_default_timeout(8000)
  page.goto((ROOT/'docs/index.html').as_uri());page.wait_for_selector('html[data-ready="true"]',timeout=20000)
  assert page.locator('.matrix-row').count()==15
  assert not page.locator('#audit').evaluate('(e)=>e.open')
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
  assert page.evaluate('getComputedStyle(document.body).backgroundColor')=='rgb(11, 14, 20)'
  verify_v42_controls(page)
  verify_v43_controls(page)
  verify_future_entries(page)
  score=page.evaluate('({total:scoreCycle(DATA).total,dimensions:scoreCycle(DATA).dimensions.map(row=>row.points)})')
  checks.append('CIH 12 months and six cities; nine drawdown bars, Renheng facts, city benchmarks; score, notes, contracts and trends')
  checks.append('file:// V4.3 inline fallback; charcoal default; 15 signal rows; collapsed audit')
  page.locator('.matrix-row[data-target="income"]').first.click();assert page.locator('#income').evaluate('(e)=>e.classList.contains("flash")');checks.append('signal matrix drill-down highlight')
  page.locator('#earn-scope [data-v="full"]').click();full=page.locator('#earn-chart svg').inner_html();page.locator('#earn-scope [data-v="excluding_insurance_nonbank"]').click();assert full!=page.locator('#earn-chart svg').inner_html()
  page.locator('#earn-index [data-v="000905"]').click();page.locator('#earn-index [data-v="000300"]').click();assert page.locator('#earn-warning').inner_text();checks.append('earnings index + scope switch; outlier banner')
  for id in SHORT_CHARTS:
   assert page.locator(f'#{id}-chart .range').count()==0, id
  assert page.locator('#earn-chart .xtick').all_text_contents()==['25Q1','25Q2','25Q3','25Q4','26Q1','26Q2','26Q3']
  assert page.evaluate("[...document.querySelectorAll('.series-bar')].every(bar => +bar.getAttribute('width') <= 34)")
  assert page.locator('#matrix button').filter(has_text='上海住户贷款同比').locator('.dot.neutral').count()==1
  assert '+0.5%' in page.locator('#dual-comparison').inner_text()
  assert '-11.05%' in page.locator('#dual-comparison').inner_text()
  assert page.locator('#dual-comparison a').get_attribute('href')=='https://mp.weixin.qq.com/s/w_MMvj0g8vG06i4xxXpZYw'
  page.locator('#city-tabs [data-v="aligned"]').click()
  assert 'T+' in page.locator('#city-chart svg').text_content()
  assert page.locator('#city-chart .range').count()==0
  leaders = page.locator('#city-chart .endpoint-leader')
  starts = [float(leaders.nth(i).get_attribute('d').split(',')[0][1:]) for i in range(leaders.count())]
  assert len(set(starts))>2
  assert leaders.evaluate_all("""lines => lines.every(line => {
    const series = [...line.parentElement.querySelectorAll('.series-line')]
      .find(path => path.dataset.series === line.dataset.series);
    const tail = series.getPointAtLength(series.getTotalLength());
    const anchor = line.getPointAtLength(0);
    return Math.hypot(tail.x-anchor.x,tail.y-anchor.y)<0.02;
  })""")
  verify_geometry(page)
  page.locator('#city-tabs [data-v="mom"]').click()
  page.locator('#city-tabs [data-v="price"]').click()
  assert page.locator('#city-chart .range').all_text_contents()==['近3年','近5年','全部']
  page.locator('#city-chart [data-r="3"]').click()
  verify_geometry(page)
  page.locator('#city-chart [data-r="all"]').click()
  checks.append('quarter ticks, limited bar widths, source link, neutral signal, chart ranges and finite aligned geometry')
  page.locator('#city-chart .legend button').nth(1).click();assert page.locator('#city-chart .legend button.off').count()==1;page.locator('#city-chart .legend button').nth(1).click();page.locator('#city-chart .hit').hover();assert page.locator('#city-chart .tip').is_visible();checks.append('own peak + T=0 + MoM tabs; legend and crosshair')
  page.locator('#play').click();page.wait_for_timeout(800);assert page.locator('#play').inner_text()=='Ⅱ 暂停';page.locator('#play').click()
  page.locator('#timeline').evaluate('(e)=>{e.value=5;e.dispatchEvent(new Event("input",{bubbles:true}));}');assert page.locator('#clock-period').inner_text()!= '2026-10'
  page.locator('#clock [data-city="上海"] circle').click();assert page.locator('#clock [data-city="北京"]').get_attribute('opacity')=='0.17'
  page.locator('#timeline').evaluate('(e)=>{e.value=e.max;e.dispatchEvent(new Event("input",{bubbles:true}));}');page.locator('#clock [data-city="上海"] circle').click();checks.append('quadrant playback; timeline scrub; city trail focus')
  for tab in ['ratio','deleveraging','leverage']:page.locator('#national-tabs [data-v="'+tab+'"]').click()
  for group,values in [('regional',['demand_yoy','term_share','loan_yoy']),('hk',['yield','volume','indices']),('macro',['inflation','gdp','money'])]:
   for value in values:page.locator('#'+group+'-tabs [data-v="'+value+'"]').click()
  for key in page.locator('[data-info]').evaluate_all('(nodes)=>nodes.map(el=>el.dataset.info)'):
   modal = verify_modal(page,key)
   if key == 'national':
    assert '8.07万亿元' in modal.inner_text() and '3–5年' in modal.inner_text()
    page.keyboard.press('Escape')
    assert page.locator('[data-info="national"]').evaluate('e=>e===document.activeElement')
   else:
    modal.get_by_role('button',name='关闭').click()
   assert not modal.is_visible()
  verify_clock_labels(page)
  page.locator('#theme').click()
  assert page.locator('body.light').count()==1
  verify_v42_controls(page)
  verify_v43_controls(page)
  assert page.evaluate('getComputedStyle(document.body).backgroundColor')=='rgb(246, 245, 241)'
  assert page.locator('.diagnosis').evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(237, 243, 250)'
  assert page.locator('.clock-label').first.evaluate('e=>getComputedStyle(e).stroke')=='rgb(255, 255, 255)'
  verify_modal(page,'clock')
  page.mouse.click(4,4)
  assert not modal.is_visible()
  verify_geometry(page)
  verify_clock_labels(page)
  page.locator('#theme').click()
  checks.append('each four-part modal; close button, Escape and backdrop; desktop theme and clock labels')
  page.locator('#audit summary').click();page.locator('#search').fill('不存在的指标ABCDE');assert page.locator('#audit-body tr').count()==0;page.locator('#search').fill('');page.locator('#status').select_option('MANUAL');assert page.locator('#audit-body tr').count()==2;page.locator('#audit summary').click()
  page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
  page.screenshot(path=str(out/SCREENSHOTS['desktop']),full_page=True)
  page.locator('#compound-tabs [data-v="杭州"]').click()
  page.locator('#contracts-tabs [data-v="hz"]').click()
  page.locator('#price-cross-validation').screenshot(path=str(out/SCREENSHOTS['hz_compounds']),
                                                    style='.nav{position:static!important}')
  page.set_viewport_size({'width':390,'height':844})
  page.reload()
  page.wait_for_selector('html[data-ready="true"]')
  verify_geometry(page)
  verify_clock_labels(page)
  page.screenshot(path=str(out/SCREENSHOTS['mobile']),full_page=True)
  for theme in ['dark','light']:
   assert page.locator('body.light').count() == (theme=='light')
   verify_v42_controls(page)
   verify_v43_controls(page)
   verify_modal(page,'national')
   page.keyboard.press('Escape')
   page.locator('#city-tabs [data-v="aligned"]').click()
   assert page.locator('#city-chart .range').count()==0
   verify_geometry(page)
   page.locator('#city-tabs [data-v="price"]').click()
   for value in range(int(page.locator('#timeline').get_attribute('max'))+1):
    page.locator('#timeline').evaluate('(e,v)=>{e.value=v;e.dispatchEvent(new Event("input",{bubbles:true}));}', value)
    verify_clock_labels(page)
   page.locator('#theme').click()
  checks.append('1440px and 390px V4.2 and V4.3 controls verified in both themes')
  checks.append('390px dark and light: no horizontal overflow, tick collisions, invalid ranges or clock label collisions across all months')
  page.goto('http://127.0.0.1:%d/index.html'%server.server_port);page.wait_for_selector('html[data-ready="true"]');page.route('**/dashboard_data.json',lambda route:route.abort());page.reload();page.wait_for_selector('html[data-ready="true"]');checks.append('HTTP JSON + failed fetch V4.3 inline fallback')
  assert not errors,errors;browser.close()
 server.shutdown();report={'status':'PASS','score':score,'checks':checks,'js_errors':errors,'screenshots':['verification/'+name for name in SCREENSHOTS.values()]};(out/'browser_v43_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
