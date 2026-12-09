"""Official housing extensions; explicit monthly joins, no interpolation."""
import concurrent.futures as cf,io,re,datetime as dt
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from history_store import load_json,atomic_json,upsert
CITIES=['上海','北京','深圳','广州','杭州','成都']
def shift(p,n):
 y,m=map(int,p[:7].split('-'));z=y*12+m-1+n;return '%04d-%02d'%(z//12,z%12+1)
def numeric(x):
 try:return float(str(x).strip().replace(',','').strip('()'))
 except (ValueError,TypeError):return None
def price_chain(rows):
 rows=sorted(rows,key=lambda r:r['period']);out=[];v=100.;previous=None
 for row in rows:
  if previous and shift(previous,1)!=row['period']:raise ValueError('Missing month in housing chain: '+previous)
  if row.get('mom') is None:raise ValueError('Missing monthly relative')
  v*=1+row['mom']/100;out.append({**row,'chain':v});previous=row['period']
 peak=max((r['chain'] for r in out if r['period'].startswith('2021-')),default=None)
 if not peak:raise ValueError('No 2021 reference peak')
 return [{**r,'price':r['chain']/peak*100,'drawdown':(r['chain']/peak-1)*100} for r in out]
def derive_balances(b):
 out=[]
 for p,r in sorted(b.items()):
  prior=b.get(shift(p,-12),{});last=b.get(shift(p,-1),{})
  def yoy(k):return (r[k]/prior[k]-1)*100 if r.get(k) is not None and prior.get(k) else None
  out.append({'period':p,**r,'loan_yoy':yoy('loans'),'demand_yoy':yoy('demand'),'term_share':r['term']/r['deposit']*100 if r.get('term') is not None and r.get('deposit') else None,'net':r['deposit']-r['loans'] if r.get('deposit') is not None and r.get('loans') is not None else None,'mlt_change':r['mlt']-last['mlt'] if r.get('mlt') is not None and last.get('mlt') is not None else None})
 return out
def parse_rvd(content,table):
 import xlrd
 book=xlrd.open_workbook(file_contents=content);s=book.sheet_by_index(0);title=' '.join(str(x) for i in range(min(9,s.nrows)) for x in s.row_values(i))
 expected={4:'PRICE  INDICES',3:'RENTAL  INDICES',15:'PRIVATE  DOMESTIC',16:'PRIMARY  AND  SECONDARY'}
 if expected[table] not in title:raise ValueError('Unexpected RVD table title')
 year=None;out=[]
 for i in range(s.nrows):
  r=s.row_values(i);y=numeric(r[1]);m=numeric(r[5]);
  if y and 1900<y<2100:year=int(y)
  if not year or m is None or not 1<=m<=12 or m!=int(m):continue
  p='%04d-%02d'%(year,int(m));entry={'period':p,'provisional':str(r[6]).strip()=='*'}
  if table in [3,4]:entry['value']=numeric(r[29])
  elif table==15:entry.update(value=numeric(r[8]),class_a=numeric(r[8]),class_b=numeric(r[11]),class_c=numeric(r[14]))
  else:
   a,b=numeric(r[8]),numeric(r[15]);entry.update(primary=a,secondary=b,value=a+b if a is not None and b is not None else None)
  if entry['value'] is not None:out.append(entry)
 if not out:raise ValueError('No dated RVD observations')
 return out

def housing_history(c):
 """Fetch latest 2 months after initialization; reuse sealed monthly observations."""
 h=c.history;pending=c.series.setdefault('v3_history',[]);stats=c.internal.setdefault('v3_stats',{'regional_download_months':[],'reused_city_months':0})
 def put(k,p,v,u,s,n=''):
  if v is not None:pending.append((k,p,{'value':v,'unit':u,'status':'OK','source':s,'notes':n}))
 for city in CITIES:
  try:
   old={p:{'period':p,'mom':r['value'],'yoy':h.get('housing_'+city+'_yoy',{}).get(p,{}).get('value')} for p,r in h.get('housing_'+city+'_mom',{}).items() if p>='2021-01' and r['status']=='OK'}
   initialized=len(old)>=60
   since=shift(max(old),-1) if c.incremental and initialized else '2021-01'
   rows=c.em('housing_v3_'+city,'RPT_ECONOMY_HOUSE_PRICE',filter_='(CITY="'+city+'")(REPORT_DATE>=\''+since+'-01\')')
   source='https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_ECONOMY_HOUSE_PRICE&CITY='+city
   for r in rows:
    p=str(r['REPORT_DATE'])[:7]
    if p<'2021-01':continue
    mom=numeric(r.get('SECOND_HOUSE_SEQUENTIAL'));yoy=numeric(r.get('SECOND_HOUSE_SAME'))
    if mom is None:continue
    old[p]={'period':p,'mom':mom-100,'yoy':yoy-100 if yoy is not None else None}
    put('housing_'+city+'_mom',p,mom-100,'%',source,'NBS secondhand monthly relative index, redistributed by Eastmoney; not direct official API.')
    put('housing_'+city+'_yoy',p,yoy-100 if yoy is not None else None,'%',source)
   series=price_chain(list(old.values()));c.series['city_price_'+city]=series
   for r in series:put('housing_'+city+'_peak2021_index',r['period'],r['price'],'2021 peak=100',source,'Monthly chained relative indices; rebasing/rounding may differ from a published fixed-base series.')
   last=series[-1]
   for metric,key in [('mom','mom'),('yoy','yoy'),('drawdown_2021','drawdown')]:c.add('housing_'+city+'_'+metric,last.get(key),last['period'],source,'%',method='derived' if key=='drawdown' else 'auto_api',reason='国家统计局二手住宅指数，东财转发；连续环比链式换算，2021年内峰值=100。')
  except Exception as e:c.fail('housing_'+city,'NBS/Eastmoney',e)
 def rvd_job(n):
  source='https://www.rvd.gov.hk/doc/en/statistics/his_data_%d.xls'%n
  all_rows=parse_rvd(c.get('rvd_'+str(n),source).content,n)
  rows=[r for r in all_rows if '2021-01'<=r['period']<=c.cutmonth]
  name={4:'price_index',3:'rent_index',15:'yield_a',16:'sales_count'}[n]
  c.series['hk_'+name]=rows
  for r in rows:
   put('hk_'+name,r['period'],r['value'],'宗' if n==16 else '%' if n==15 else '1999=100',source,'RVD; provisional figures retained. Class A yield (<40m²), not aggregate yield.' if n==15 else 'RVD official monthly series; latest figures may be provisional.')
   if n==15:
    for cl in ['b','c']:put('hk_yield_'+cl,r['period'],r['class_'+cl],'%',source,'RVD residential Class '+cl.upper())
   if n==16:
    for k in ['primary','secondary']:put('hk_sales_'+k,r['period'],r[k],'宗',source)
  last=rows[-1];c.add('hk_'+name,last['value'],last['period'],source,'宗' if n==16 else '%' if n==15 else '1999=100',method='auto_official_xls',reason='住宅A类<40平方米回报率；不是综合回报率。' if n==15 else '香港差饷物业估价署；尾部月份可能为临时数字。')
  if n==4:
   peak=max(r['value'] for r in rows if r['period'].startswith('2021-'));by={r['period']:r for r in all_rows}
   for r in rows:
    prev=by.get(shift(r['period'],-1));prior=by.get(shift(r['period'],-12));r.update(price=r['value']/peak*100,drawdown=(r['value']/peak-1)*100,mom=(r['value']/prev['value']-1)*100 if prev else None,yoy=(r['value']/prior['value']-1)*100 if prior else None)
    for k,key in [('price','peak2021_index'),('mom','mom'),('yoy','yoy')]:put('hk_'+key,r['period'],r.get(k),'2021 peak=100' if k=='price' else '%',source)
   c.add('hk_drawdown_2021',last['drawdown'],last['period'],source,'%',method='derived')
 with cf.ThreadPoolExecutor(4) as ex:
  for n,job in zip([4,3,15,16],ex.map(lambda n:_safe_rvd(c,rvd_job,n),[4,3,15,16])):pass
 for city in ['sh','bj']:
  try:regional_history(c,city,put,stats)
  except Exception as e:c.fail(city+'_history','PBOC official regional XLS/XLSX',e)
 c.series['v3_collection_stats']=stats

def _safe_rvd(c,fn,n):
 try:fn(n)
 except Exception as e:c.fail('hk_rvd_'+str(n),'https://www.rvd.gov.hk/',e)

def regional_history(c,city,put,stats):
 from fetch_monthly_chen_indicators import read_city_workbook
 directory={'sh':'https://shanghai.pbc.gov.cn/fzhshanghai/113592/index.html','bj':'https://beijing.pbc.gov.cn/beijing/132014/index.html'}[city]
 # Scan to 2023 even when latest-year peers are already found; latest files alone cannot create YoY history.
 found={};page=directory;seen=set()
 for i in range(12):
  if not page or page in seen:break
  seen.add(page);soup=BeautifulSoup(c.get(city+'_history_catalog_'+str(i),page).content,'html.parser')
  for a in soup.find_all('a',href=True):
   title=a.get_text(strip=True);m=re.search(r'(\d{4})年(?:(\d{1,2})月份?|(一季度|上半年|前三季度))',title)
   if m and ('金融统计数据' in title or '金融机构存贷款数据' in title):
    month=int(m.group(2)) if m.group(2) else {'一季度':3,'上半年':6,'前三季度':9}[m.group(3)]
    p='%s-%02d'%(m.group(1),month)
    if '2023-01'<=p<=c.cutmonth:found.setdefault(p,{'period':p,'url':urljoin(page,a['href'])})
  if c.incremental and len(c.history.get(city+'_household_term_deposits',{}))>=30:break
  if found and min(found)<='2023-01':break
  nxt=next((a for a in soup.find_all('a') if a.get_text(strip=True)=='下一页'),None);target=(nxt.get('href') or nxt.get('tagname')) if nxt else None
  if target=='[NEXTPAGE]':break
  page=urljoin(page,target) if target and target.startswith(('/','http')) else None
 if not found:raise ValueError('No regional dated catalog entries')
 latest=max(found);start=shift(latest,-35);balances={}
 fields={'deposit':'deposits','demand':'demand_deposits','term':'term_deposits','loans':'loans','mlt':'mlt_loans'}
 for p,r in c.history.get(city+'_household_deposits',{}).items():
  if p<start:continue
  b={f:c.history.get(city+'_household_'+key,{}).get(p,{}).get('value') for f,key in fields.items()};b['source']=r['source']
  if all(b[f] is not None for f in fields):balances[p]=b
 if city=='sh':entries=[e for p,e in found.items() if start<=p<=latest and (not c.incremental or p>=shift(latest,-1) or p not in balances)]
 else:
  entries=[]
  for year in sorted({p[:4] for p in found if p>=start}):
   targets=[p for p in found if p.startswith(year) and p>=start]
   # 2025 onward: annual workbooks carry Jan..latest. Older releases are single-month.
   if year>='2025':targets=[max(targets)]
   for p in targets:
    if not c.incremental or p>=shift(latest,-1) or any(shift(p,-i) not in balances for i in range(int(p[5:])) if shift(p,-i)>=start) and year>='2025' or p not in balances:entries.append(found[p])
 def get_entry(e):
  p=e['period'];soup=BeautifulSoup(c.get(city+'_hist_detail_'+p,e['url']).content,'html.parser');a=next((a for a in soup.find_all('a',href=True) if re.search(r'\.xlsx?(?:[?#]|$)',a['href'],re.I)),None)
  if not a:raise ValueError('No workbook '+p)
  u=urljoin(e['url'],a['href']);content=c.get(city+'_hist_xls_'+p,u).content
  periods=[p] if city=='sh' or p[:4]<'2025' else ['%s-%02d'%(p[:4],m) for m in range(1,int(p[5:])+1)]
  parsed={}
  year_rows=None
  if city=='bj' and p[:4]>='2025':
   from fetch_monthly_chen_indicators import parse_beijing_rows
   if content.startswith(b'PK'):
    import openpyxl
    book=openpyxl.load_workbook(io.BytesIO(content),read_only=True,data_only=True)
    try:
     sheet=next(s for s in book if '本外币' in s.title);year_rows=list(sheet.iter_rows(max_row=min(sheet.max_row,70),max_col=16,values_only=True))
    finally:book.close()
   else:
    import xlrd
    book=xlrd.open_workbook(file_contents=content);sheet=next(s for s in book.sheets() if '本外币' in s.name);year_rows=[sheet.row_values(i) for i in range(sheet.nrows)]
  for period in periods:
   if period<start:continue
   try:
    b=parse_beijing_rows(year_rows,period) if year_rows is not None else read_city_workbook(content,city,period)
    if all(b.get(k) is not None for k in fields):parsed[period]={**b,'source':u}
   except ValueError as error:
    if period==p:raise
    continue
  return p,parsed
 failures=[]
 with cf.ThreadPoolExecutor(4) as ex:
  jobs={ex.submit(get_entry,e):e for e in entries}
  for job in cf.as_completed(jobs):
   try:
    p,parsed=job.result();balances.update(parsed);stats['regional_download_months'].append(city+':'+p)
   except Exception as e:failures.append(str(e))
 stats['reused_city_months']+=len([p for p in balances if p<shift(latest,-1)]) if c.incremental else 0
 for p,b in sorted(balances.items()):
  for f,key in fields.items():put(city+'_household_'+key,p,b.get(f),'亿元人民币',b['source'],'本外币，折合人民币；月末存量。')
 if city=='sh':
  for p,b in list(balances.items()):
   december=str(int(p[:4])-1)+'-12'
   if december not in balances and all(b.get(k+'_ytd') is not None for k in fields):
    prior={k:b[k]-b[k+'_ytd'] for k in fields};prior['source']=b['source'];prior['derived_from_ytd']=p;balances[december]=prior
    for f,key in fields.items():put(city+'_household_'+key,december,prior[f],'亿元人民币',b['source'],'由'+p+'官方月末余额减比年初增减反推上年12月；不插值。')
 series=derive_balances(balances);c.series[city+'_household_monthly']=series
 for r in series:
  for field,key in [('loan_yoy','loans_yoy'),('demand_yoy','demand_yoy'),('term_share','term_share')]:put(city+'_household_'+key,r['period'],r[field],'%',r['source'],'同月去年本外币存量比较；定期含其他存款。')
 c.series[city+'_history_quality']={'latest':latest,'balance_months':len(balances),'yoy_months':sum(r['loan_yoy'] is not None for r in series),'failures':failures}
 if not series or not any(r['loan_yoy'] is not None for r in series):raise ValueError('No matched regional YoY months: '+str(failures))

def derived_national_history(c):
 """Persist reproducible derived long series alongside source balances."""
 from history_store import HOUSEHOLD_FIELDS
 b=c.series.get('household_balances',{});pending=c.series.setdefault('v3_history',[])
 for r in derive_balances(b):
  for field,key,unit,scale in [('loan_yoy','household_loans_yoy','%',1),('demand_yoy','household_demand_yoy','%',1),('term_share','household_term_share','%',1),('mlt_change','household_mlt_balance_change','CNY trillion',.0001)]:
   if r.get(field) is not None:pending.append((key,r['period'],{'value':r[field]*scale,'unit':unit,'status':'OK','source':r.get('source'),'notes':'同月同比/同月占比；中长期贷款余额月差非新增贷款流量。'}))
 for r in c.series.get('money',[]):
  a,b=numeric(r.get('CURRENCY_SAME')),numeric(r.get('BASIC_CURRENCY_SAME'))
  if a is not None and b is not None:pending.append(('m1_m2_spread',str(r['REPORT_DATE'])[:7],{'value':a-b,'unit':'percentage points','status':'OK','source':c.indicators['m2_yoy']['source'],'notes':'M1同比减M2同比；2025年M1口径变更。'}))
 g={str(r['REPORT_DATE'])[:7]:r for r in c.series.get('gdp',[])}
 for p,r in g.items():
  v=numeric(r.get('DOMESTICL_PRODUCT_BASE'));old=numeric(g.get(shift(p,-12),{}).get('DOMESTICL_PRODUCT_BASE'))
  if v is not None and old:pending.append(('gdp_nominal_yoy_ytd',p,{'value':(v/old-1)*100,'unit':'%','status':'OK','source':c.indicators['gdp_real_yoy_ytd']['source'],'notes':'现价GDP累计同比；不是季度单季同比。'}))
