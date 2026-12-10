"""Idempotent public indicator history; never substitute a failed retry for good data."""
import json,os,re
from pathlib import Path
HOUSEHOLD_FIELDS={'deposit':'household_deposits','loans':'household_loans','demand':'household_demand_deposits','term':'household_term_and_other_deposits','mlt':'household_mlt_loans_balance'}

CIH_URL='https://www.cih-index.com/data/index/esfHouse.html'
CIH_CITIES=('上海','北京','深圳','广州','杭州','成都')
CIH_SCOPE='中指研究院固定样本小区挂牌均价；百城为城市均价简单平均。'

def load_json(path,default):
 p=Path(path)
 return json.loads(p.read_text(encoding='utf-8')) if p.exists() else default

def atomic_json(path,data):
 p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);temp=p.with_suffix(p.suffix+'.tmp');temp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8');os.replace(temp,p)

def upsert(history,key,period,record,now):
 if not period:return False
 row={k:record.get(k) for k in ['value','unit','status','source']};row['notes']=record.get('notes',record.get('reason',''));row['unit']=row['unit'] or '';row['updated_at']=now
 old=history.setdefault(key,{}).get(period)
 if old and old.get('status')=='OK' and (row['status']!='OK' or row['value'] is None):return False
 if old and {k:v for k,v in old.items() if k!='updated_at'}=={k:v for k,v in row.items() if k!='updated_at'}:return False
 history[key][period]=row
 return True

def is_sealed_year(history,year,current_year):
 if year>current_year-2:return False
 return all((r:=history.get(key,{}).get('%04d-%02d'%(year,month),{})).get('status')=='OK' and r.get('value') is not None and r.get('unit') in ['CNY trillion','万亿元'] for month in range(1,13) for key in HOUSEHOLD_FIELDS.values())

def restore_households(history,year):
 out={}
 for month in range(1,13):
  period='%04d-%02d'%(year,month);row={}
  for field,key in HOUSEHOLD_FIELDS.items():
   r=history.get(key,{}).get(period,{})
   if r.get('status')=='OK' and r.get('value') is not None:
    if r.get('unit') not in ['CNY trillion','万亿元']:raise ValueError('Cached household balance has incompatible unit')
    row[field]=r['value']*10000;row['source']=r['source']
  if len(row)>1:out[period]=row
 return out

def upsert_snapshot(rows,row):
 rows[:]=[r for r in rows if r['run_date']!=row['run_date']]+[row];rows.sort(key=lambda x:x['run_date'])

def merge_cih_history(history,block,now):
 if block.get('status')!='OK':return 0
 groups={'national':block['national'],**{city:[row] for city,row in block['cities'].items()}}
 changed=0
 for group,rows in groups.items():
  for row in rows:
   value={key:row[key] for key in ('average','median','averageHuanBi','averageTongBi')}
   changed+=upsert(history,'cih_esf_100_'+group,row['period'],
     {'value':value,'unit':'元/㎡、%','status':'OK','source':CIH_URL,'notes':CIH_SCOPE},now)
 return changed


def cih_esf_payload(history,block,as_of):
 def observations(group):
  return [{'period':period,**row['value']} for period,row in sorted(history.get('cih_esf_100_'+group,{}).items())
    if period<=as_of[:7] and row.get('status')=='OK']
 national=observations('national')[-12:]
 city_history={city:observations(city) for city in CIH_CITIES}
 cities={city:rows[-1] for city,rows in city_history.items() if rows}
 period=national[-1]['period'] if national else None
 status='OK' if period and period==block.get('period') and block.get('status')=='OK' else 'STALE' if period else 'NEED_WEB'
 return {'status':status,'source':CIH_URL,'methodology':CIH_SCOPE,'period':period,'national':national,
   'cities':cities,'city_history':city_history}

def update_history(snapshot,path):
 history=load_json(path,{});now=snapshot['generated_at'];changed=0;pending={};sealed=set(snapshot.get('incremental_run',{}).get('reused_sealed_years',[]))
 def put(key,period,value,unit,source,status='OK',notes=''):
  nonlocal changed
  if value is not None and period:pending[(key,period)]=dict(value=value,unit=unit,source=source,status=status,notes=notes)
 for key in list(history):
  if key.startswith(('index_','mvp_','sh_cyb','sh_minus_cyb','financing','turnover')):del history[key]
 monthly_keys={'m2_yoy','m1_yoy','m1_m2_spread','cpi_yoy','ppi_yoy','consumer_confidence','gdp_nominal_yoy_ytd','gdp_real_yoy_ytd'}
 # Remove only equivalent duplicate date spellings; never erase a conflicting vintage.
 for key in monthly_keys:
  for period,row in list(history.get(key,{}).items()):
   if len(period)>7 and history[key].get(period[:7],{}).get('value')==row.get('value'):del history[key][period]
 for key,r in snapshot['indicators'].items():
  if r.get('period'):pending[(key,r['period'][:7] if key in monthly_keys else r['period'])]=r
 for period,b in snapshot.get('series',{}).get('household_balances',{}).items():
  for field,key in HOUSEHOLD_FIELDS.items():
   value=b.get(field);put(key,period,value/10000 if value is not None else None,'CNY trillion',b.get('source'))
  if b.get('deposit') is not None and b.get('loans') is not None:put('household_net_deposits',period,(b['deposit']-b['loans'])/10000,'CNY trillion',b.get('source'))
 for r in snapshot.get('series',{}).get('resident_pessimism_history',[]):
  if r.get('status')=='OK':
   put('resident_pessimism_ratio',r['period'],r['value'],'ratio',r['source'],notes='Year-end/year GDP; latest quarter uses TTM denominator. User-defined proxy.')
   put('resident_ratio_nominal_gdp',r['period'],r['nominal_gdp_trillion'],'CNY trillion',r['source'],notes=r['denominator_method'])
 specifications={'money':[('m2_yoy','BASIC_CURRENCY_SAME'),('m1_yoy','CURRENCY_SAME')],'cpi':[('cpi_yoy','NATIONAL_SAME')],'ppi':[('ppi_yoy','BASE_SAME')],'confidence':[('consumer_confidence','CONSUMERS_FAITH_INDEX')],'gdp':[('gdp_real_yoy_ytd','SUM_SAME')]}
 for series,fields in specifications.items():
  for r in snapshot.get('series',{}).get(series,[]):
   period=str(r.get('REPORT_DATE',''))[:7]
   for key,field in fields:
    value=r.get(field)
    try:value=float(value) if value not in [None,'','--'] else None
    except (ValueError,TypeError):value=None
    put(key,period,value,'index' if series=='confidence' else '%',snapshot['indicators'].get(key,{}).get('source'),notes='Public historical series; may be revised; not point-in-time vintage.')
 for city in ['sh','bj']:
  block=snapshot.get('series',{}).get(city+'_household_official',{})
  for data_key,period_key,source_key in [('current','period','source'),('prior','prior_period','prior_source')]:
   for field,key in [('deposit','deposits'),('demand','demand_deposits'),('loans','loans'),('mlt','mlt_loans')]:put(city+'_household_'+key,block.get(period_key),block.get(data_key,{}).get(field),'亿元人民币',block.get(source_key),notes='本外币住户余额；同比需同月同口径。')
 for key,period,record in snapshot.get('series',{}).get('v3_history',[]):pending[(key,period)]=record
 for (key,period),record in pending.items():
  if int(period[:4]) in sealed and history.get(key,{}).get(period,{}).get('status')=='OK':continue
  changed+=int(upsert(history,key,period,record,now))
 changed+=merge_cih_history(history,snapshot.get('series',{}).get('cih_esf_100',{}),now)
 for k,entries in history.items():history[k]=dict(sorted(entries.items()))
 atomic_json(path,dict(sorted(history.items())))
 index_path=Path(path).parent/'snapshots_index.json';rows=load_json(index_path,[]);a=snapshot['indicators'];val=lambda k:a.get(k,{}).get('value')
 upsert_snapshot(rows,{'run_date':snapshot['as_of'],'pessimism_ratio':val('resident_pessimism_ratio'),'m2_yoy':val('m2_yoy'),'sh_loans_yoy':val('sh_household_loans_yoy'),'bj_loans_yoy':val('bj_household_loans_yoy'),'ok_count':snapshot['summary']['counts']['OK'],'need_web_count':snapshot['summary']['counts']['NEED_WEB']});
 for row in rows:row.pop('mvp_2a_state',None)
 atomic_json(index_path,rows)
 return {'changed_records':changed,'total_records':sum(map(len,history.values())),'indicator_ids':len(history)}

def public_snapshot(snapshot):
 # Strict allowlist: no request logs, raw files, local paths, task IDs or environment.
 out={k:snapshot[k] for k in ['as_of','generated_at','summary','methodology'] if k in snapshot};out['indicators']={}
 for key,r in snapshot.get('indicators',{}).items():
  out['indicators'][key]={k:r[k] for k in ['value','unit','status','source','period','reason','collection_method','comparison_period','scope','measurement','alias_for'] if k in r}
 out['pessimism_history']=snapshot.get('series',{}).get('resident_pessimism_history',[])
 serialized=json.dumps(out,ensure_ascii=False)
 if re.search(r'/Users/|/home/|BEGIN (?:RSA |OPENSSH )?PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20}',serialized):raise ValueError('Public projection contains a local path or credential-shaped value')
 return out
