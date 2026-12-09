#!/usr/bin/env python3
"""Batched earnings, current-constituent fixed universe; no per-stock requests.
CPD figures are YTD cumulative, not single-quarter flows. No fabricated industry level.
"""
import argparse,concurrent.futures as cf,datetime as dt,time,requests
from pathlib import Path
from history_store import load_json,atomic_json
ROOT=Path(__file__).resolve().parents[1];EM='https://datacenter-web.eastmoney.com/api/data/v1/get'
def attribution(rows,metric):
 groups={}
 for r in rows:groups[r['industry']]=groups.get(r['industry'],0)+r[metric]-r['prior_'+metric]
 total=sum(groups.values());items=[{'industry':k,'delta_cny':v,'contribution_pct':v/total*100 if total else None} for k,v in groups.items()]
 alerts=[r for r in items if r['contribution_pct'] is not None and abs(r['contribution_pct'])>30]
 return {'total_delta_cny':total,'positive_top5':sorted([r for r in items if r['delta_cny']>0],key=lambda r:-r['delta_cny'])[:5],'negative_top5':sorted([r for r in items if r['delta_cny']<0],key=lambda r:r['delta_cny'])[:5],'outlier_alert':bool(alerts),'outliers':alerts,'denominator':'signed total change; near-zero denominator can amplify contributions'}
def aggregate(rows):
 def calc(rs):
  d={}
  for metric in ['revenue','profit']:
   now=sum(r[metric] for r in rs);old=sum(r['prior_'+metric] for r in rs);d[metric+'_cny']=now;d['prior_'+metric+'_cny']=old;d[metric+'_yoy_pct']=(now/old-1)*100 if old>0 else None
  return d
 full=calc(rows);attrs={m:attribution(rows,m) for m in ['revenue','profit']};no_nonbank=[r for r in rows if not any(t in r['industry'] for t in ['保险','证券','多元金融','非银'])];nonfinancial=[r for r in no_nonbank if '银行' not in r['industry']]
 return {'full':full,'excluding_insurance_nonbank':calc(no_nonbank),'nonfinancial':calc(nonfinancial),'attribution':attrs,'outlier_alert':any(a['outlier_alert'] for a in attrs.values()),'outlier_details':[dict(metric=m,**r) for m,a in attrs.items() for r in a['outliers']],'level1_attribution':{'status':'NEED_WEB','value':None,'reason':'PUBLISHNAME is finer-grained; no verified level1 mapping adapter installed'},'matched_stocks':len(rows),'industry_level_status':'NEED_WEB','industry_classification':'Eastmoney CPD PUBLISHNAME; not verified as level-1; no relabelling as SW31'}
def run(full_refresh=False,as_of=None):
 as_of=as_of or dt.date.today().isoformat();started=time.monotonic();deadline=started+90;path=ROOT/'data/history/corporate_earnings_history.json';cache=load_json(path,{'schema_version':1,'raw_quarters':{},'indices':{}});requests_count=0;errors=[]
 def get(url,params=None):
  nonlocal requests_count
  remaining=deadline-time.monotonic()
  if remaining<=0:raise TimeoutError('Corporate module 90s budget exhausted')
  requests_count+=1;r=requests.get(url,params=params,timeout=min(8,remaining));r.raise_for_status();return r
 constituents={}
 for code in ['000300','000905']:
  url='https://oss-ch.csindex.com.cn/static/html/csindex/public/uploads/file/autofile/cons/'+code+'cons.xls'
  try:
   import xlrd
   sheet=xlrd.open_workbook(file_contents=get(url).content).sheet_by_index(0);head=sheet.row_values(0);col=next(i for i,v in enumerate(head) if 'Constituent Code' in v);codes={str(sheet.cell_value(i,col)).split('.')[0].zfill(6) for i in range(1,sheet.nrows)};constituents[code]={'codes':sorted(codes),'source':url,'as_of':str(sheet.cell_value(1,0)),'status':'OK'}
  except Exception as e:constituents[code]={'codes':[],'status':'NEED_WEB','reason':str(e),'source':url}
 periods=['%d-%s'%(y,m) for y in [2025,2026] for m in ['03-31','06-30','09-30','12-31'] if '%d-%s'%(y,m)<=as_of and '%d-%s'%(y,m)<='2026-09-30'];needed=set(periods+[str(int(p[:4])-1)+p[4:] for p in periods]);reused=[]
 def quarter(p):
  if not full_refresh and cache['raw_quarters'].get(p,{}).get('complete'):
   reused.append(p);return p,cache['raw_quarters'][p]
  params={'reportName':'RPT_LICO_FN_CPD','columns':'SECURITY_CODE,NOTICE_DATE,TOTAL_OPERATE_INCOME,PARENT_NETPROFIT,PUBLISHNAME','pageSize':5000,'pageNumber':1,'filter':"(REPORTDATE='"+p+"')",'sortColumns':'SECURITY_CODE','sortTypes':'1'}
  j=get(EM,params).json();res=j.get('result') or {};rows=res.get('data') or []
  if not rows:raise ValueError('No earnings '+p)
  for page in range(2,int(res['pages'])+1):params['pageNumber']=page;rows+=get(EM,params).json()['result']['data']
  keep=('SECURITY_CODE','TOTAL_OPERATE_INCOME','PARENT_NETPROFIT','PUBLISHNAME')
  seen={r['SECURITY_CODE']:{k:r.get(k) for k in keep} for r in rows if str(r.get('NOTICE_DATE',''))[:10]<=as_of};return p,{'complete':len(rows)>=res.get('count',len(rows)),'records':list(seen.values()),'source':EM+'?reportName=RPT_LICO_FN_CPD&REPORTDATE='+p,'retrieved_on':as_of}
 with cf.ThreadPoolExecutor(5) as ex:
  futures={ex.submit(quarter,p):p for p in sorted(needed)}
  for future in cf.as_completed(futures):
   try:p,record=future.result();cache['raw_quarters'][p]=record
   except Exception as e:errors.append({'period':futures[future],'status':'NEED_WEB','reason':str(e)})
 results={}
 for code,universe in constituents.items():
  out=[]
  for p in periods:
   now={r['SECURITY_CODE']:r for r in cache['raw_quarters'].get(p,{}).get('records',[])};prior={r['SECURITY_CODE']:r for r in cache['raw_quarters'].get(str(int(p[:4])-1)+p[4:],{}).get('records',[])};matched=[];missing=[]
   for stock in universe['codes']:
    a,b=now.get(stock,{}),prior.get(stock,{})
    if any(r.get(k) is None for r in [a,b] for k in ['TOTAL_OPERATE_INCOME','PARENT_NETPROFIT']):missing.append(stock);continue
    matched.append({'code':stock,'industry':a.get('PUBLISHNAME') or '未分类','revenue':a['TOTAL_OPERATE_INCOME'],'profit':a['PARENT_NETPROFIT'],'prior_revenue':b['TOTAL_OPERATE_INCOME'],'prior_profit':b['PARENT_NETPROFIT']})
   out.append({'period':p,'status':'OK' if matched and not missing else 'NEED_WEB','universe_count':len(universe['codes']),'missing_codes':missing,'figures_scope':'YTD cumulative; current constituents as fixed retrospective universe, not PIT historical index','result':aggregate(matched) if matched else None})
  results[code]={'constituents':universe,'quarters':out}
 cache.update(indices=results,as_of=as_of,run={'elapsed_seconds':round(time.monotonic()-started,3),'request_count':requests_count,'reused_quarters':sorted(reused),'errors':errors},notes=['Current constituent membership creates survivorship/composition drift; not historical PIT index earnings.','Full-universe aggregate status NEED_WEB if any constituent/year-ago observation missing.','CPD report industry is not verified level1. All-sector and industry attribution are separate quality gates.','Excluding insurance/nonbank retains banks; nonfinancial excludes banks as well.'])
 atomic_json(path,cache);return {k:v for k,v in cache.items() if k!='raw_quarters'}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--full-refresh',action='store_true');p.add_argument('--as-of');a=p.parse_args();r=run(a.full_refresh,a.as_of);print(r['run'])
