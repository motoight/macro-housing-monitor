"""Public housing-only projection. No raw request logs, stock series or local paths."""
from history_store import cih_esf_payload,load_json
from housing_v3 import derive_balances,shift
STOCK=('index_','mvp_','sh_cyb','sh_minus_cyb','financing','turnover')
def housing_key(k):return not k.startswith(STOCK) and k not in ['margin','module_prices','module_derivatives']
def build_payload(snapshot,root):
 h=load_json(root/'data/history/indicators_history.json',{});a={k:{f:r[f] for f in ['value','unit','status','source','period','reason','collection_method'] if f in r} for k,r in snapshot['indicators'].items() if housing_key(k)}
 counts={s:sum(r['status']==s for r in a.values()) for s in ['OK','NEED_WEB','ERROR']}
 def hist(k):
  months={p[:7]:{'period':p[:7],'value':r['value']} for p,r in sorted(h.get(k,{}).items()) if r.get('status')=='OK' and isinstance(r.get('value'),(int,float))}
  return [months[p] for p in sorted(months)]
 keys=['m2_yoy','m1_yoy','cpi_yoy','ppi_yoy','consumer_confidence','gdp_real_yoy_ytd']
 history={k:hist(k) for k in keys};m2={r['period']:r['value'] for r in history['m2_yoy']}
 history['m1_m2_spread']=[{'period':r['period'],'value':r['value']-m2[r['period']]} for r in history['m1_yoy'] if r['period'] in m2]
 for city in ['sh','bj']:
  history[city]=snapshot.get('series',{}).get(city+'_household_monthly',[])
 balances={}
 for p,r in h.get('household_deposits',{}).items():
  if p<'2015-01':continue
  b={f:h.get(key,{}).get(p,{}).get('value') for f,key in [('deposit','household_deposits'),('loans','household_loans'),('demand','household_demand_deposits'),('term','household_term_and_other_deposits'),('mlt','household_mlt_loans_balance')]}
  if b.get('deposit') is not None and b.get('loans') is not None:balances[p]=b
 history['national']=derive_balances(balances)
 # Publish every complete nominal-growth observation, not only latest snapshot.
 gdp=snapshot.get('series',{}).get('gdp',[]);by={str(r['REPORT_DATE'])[:7]:r for r in gdp};nom=[]
 for p,r in sorted(by.items()):
  old=by.get(shift(p,-12),{}).get('DOMESTICL_PRODUCT_BASE');now=r.get('DOMESTICL_PRODUCT_BASE')
  if old and now:nom.append({'period':p,'value':(float(now)/float(old)-1)*100})
 history['gdp_nominal_yoy_ytd']=nom
 quarter_ratios=[]
 for p,r in sorted(by.items()):
  if p<'2015-01' or p not in balances:continue
  current=r.get('DOMESTICL_PRODUCT_BASE');annual=by.get(str(int(p[:4])-1)+'-12',{}).get('DOMESTICL_PRODUCT_BASE');prior=by.get(shift(p,-12),{}).get('DOMESTICL_PRODUCT_BASE')
  denominator=current if p.endswith('-12') else float(annual)+float(current)-float(prior) if all(v is not None for v in [annual,current,prior]) else None
  if denominator and balances[p].get('deposit') is not None and balances[p].get('loans') is not None:quarter_ratios.append({'period':p,'value':(balances[p]['deposit']-balances[p]['loans'])/(float(denominator)/10000)*100})
 history['pessimism_quarterly']=quarter_ratios

 cities={city:snapshot.get('series',{}).get('city_price_'+city,[]) for city in ['上海','北京','深圳','广州','杭州','成都']}
 cities['香港']=snapshot.get('series',{}).get('hk_price_index',[])
 hk={k:snapshot.get('series',{}).get('hk_'+k,[]) for k in ['price_index','rent_index','yield_a','sales_count']}
 ratio=snapshot.get('series',{}).get('resident_pessimism_history',[])
 return {'data_schema':3,'as_of':snapshot['as_of'],'generated_at':snapshot['generated_at'],'summary':{'counts':counts,'total_indicator_records':len(a)},'indicators':a,'history':history,'cih_esf_100':cih_esf_payload(h,snapshot.get('series',{}).get('cih_esf_100',{}),snapshot['as_of']),'cities':cities,'hong_kong':hk,'pessimism_history':ratio,'regional_quality':{city:snapshot.get('series',{}).get(city+'_history_quality',{}) for city in ['sh','bj']},'manual_supplements':load_json(root/'data/manual_supplements.json',{'indicators':{}}),'methodology':['国家统计局宏观与70城数据经东财免费接口转发；不是官方直连接口。','全国及京沪住户数据来自央行官方公开统计表；香港数据来自差饷物业估价署官方XLS。','居净/GDP为用户定义的资产负债表代理指标，不是官方悲观调查。季度末存量严格匹配GDP TTM。','京沪本外币余额，深圳人民币年内增减；不可直接横比。历史同比不插值，不以最新值回填。','内地二手住宅与香港私人住宅指数统计方法不同；统一2021年内峰值只用于周期参照。']}
