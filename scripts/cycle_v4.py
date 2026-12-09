"""V4 data-only cycle calculations; V3 compatibility fields are deprecated."""
from housing_v3 import shift
from history_store import load_json,atomic_json,upsert
from pathlib import Path
import datetime as dt

def month_delta(a,b):return (int(a[:4])-int(b[:4]))*12+int(a[5:7])-int(b[5:7])
def classify(x,y):
 if x is None or y is None:return None
 return '领涨' if x>=0 and y>=0 else '走强' if x<0 and y>=0 else '转弱' if x>=0 else '落后'
def city_cycle(rows):
 # Reconstruct from raw chain/RVD level; V3-normalized prices are not used as a new peak assumption.
 rows=sorted(rows,key=lambda r:r['period']);valid=[(r,r.get('chain',r.get('value',r.get('price')))) for r in rows];valid=[(r,v) for r,v in valid if isinstance(v,(int,float))]
 if not valid:return {'status':'NEED_WEB'}
 peak=max(v for r,v in valid);peak_period=next(r['period'] for r,v in valid if v==peak);by={r['period']:v for r,v in valid};out=[]
 for r,v in valid:
  p=r['period'];old=by.get(shift(p,-12));prev3=by.get(shift(p,-3));x=r.get('yoy') if r.get('yoy') is not None else (v/old-1)*100 if old else None;y=(v/prev3-1)*100 if prev3 else None
  out.append({'period':p,'own_peak_index':v/peak*100,'drawdown_from_own_peak':(v/peak-1)*100,'t':month_delta(p,peak_period),'yoy_pct':x,'mom_3m_pct':y,'quadrant':classify(x,y)})
 return {'status':'OK','peak_period':peak_period,'peak_value_raw':peak,'peak_tie_policy':'earliest month of equal observed maximum','months_since_peak':out[-1]['t'],'own_peak_index':out[-1]['own_peak_index'],'drawdown_from_own_peak':out[-1]['drawdown_from_own_peak'],'series':out,'t_aligned_series':[r for r in out if r['t']>=0],'peak_scope':'2021-01 onward full observed sample; ex-post peak, not PIT timing signal'}
def leverage(bank,gdp,pf=None):
 return {'narrow_household_leverage_ratio':bank/gdp*100 if bank is not None and gdp and gdp>0 else None,'broad_household_leverage_ratio_est':(bank+pf)/gdp*100 if bank is not None and pf is not None and gdp and gdp>0 else None}
def seed_files(root):
 now=dt.date.today().isoformat();pf_url='https://www.gov.cn/zhengce/zhengceku/202506/P020250601601759182303.pdf'
 thresholds=load_json(root/'data/cycle_thresholds.json',{})
 thresholds.update(schema_version=4,definitions={'narrow_household_leverage_ratio':{'formula':'bank_household_loans / nominal_GDP_TTM * 100','unit':'%','note':'季末银行住户贷款余额匹配同季末名义GDP TTM；不同于居净/GDP。'},'broad_household_leverage_ratio_est':{'formula':'(bank_household_loans + provident_fund_personal_housing_loans_est) / nominal_GDP_TTM * 100','scope':'estimated_with_provident_fund','note':'公积金口径及滞后校准估计；需审计是否与央行银行贷款重复，不等于官方杠杆率。'}},provident_fund={'value_trillion_cny':8.069866,'period':'2024-12','status':'OK','source':pf_url,'verified_on':now,'report':'全国住房公积金2024年年度报告，第9页：80698.66亿元','latest_2025_report_status':'NEED_WEB','current_estimate_method':'carry forward latest verified stock; not forecast; stale calibration explicitly flagged'})
 specs=[('japan_peak_leverage',70,'%','日本1990顶附近经验参考，非本轮独立验证'),('japan_trough_leverage',60,'%','低于此值的经验参考，不是中国交易阈值'),('japan_1992_debt_growth',3,'%','历史经验值待原始序列核验'),('leverage_first_fall_to_housing_bottom',[3,5],'years','美日经验期，不能机械平移中国'),('m2',[7,8],'%','7%底部锚，8%荣枯参照'),('consumer_confidence',100,'index','居民信心参照'),('micro_business_confidence',50,'index','小微经营信心荣枯线'),('sh_monthly_contracts',20000,'套','上海月网签经验温度线'),('bj_monthly_contracts',15000,'套','北京月网签经验温度线'),('bj_lianjia_weekend_contracts',[800,1000,1200],'套','链家周末成交经验档位，非全市网签'),('decline_rise_ratio',[10,16,20],'ratio','10荣枯参考；16–20深熊经验区间')]
 thresholds['warning_lines']={k:{'value':v,'unit':u,'explanation':n,'source':'user_requested_framework','verification_status':'NEED_WEB','is_official_policy_threshold':False} for k,v,u,n in specs};atomic_json(root/'data/cycle_thresholds.json',thresholds)
 path=root/'data/cross_validation_series.json';cross=load_json(path,{'schema_version':4,'series':{}})
 def add(k,p,v,n):
  cross['series'].setdefault(k,{}).setdefault(p,{'period':p,**v,'source':'user_supplied_verified_claim','source_url':None,'verified_on':now,'status':'USER_PROVIDED','independently_verified':False,'note':n})
 for p,v in [('2026-Q2',{'revenue_wan_cny':8.6,'revenue_yoy_pct':-22.2}),('2026-Q3',{'revenue_wan_cny':9.3,'revenue_yoy_pct':-19.5,'revenue_qoq_pct':8.2,'next_quarter_confidence':48.3}),('2026-Q4',{'confidence':48.9})]:add('pku_ant_micro_business',p,v,'用户指定录入；原始调查报告链接待补。Q4未结束，不能视作完整季度业绩；信心字段按预期口径待核。')
 for p,v in [('2026-08',-2.25),('2026-09',.25),('2026-10',-1.95)]:add('transaction_price_dual_track',p,{'mom_mean_pct':v,**({'falling_cities':11,'yoy_falling_cities':15,'yoy_mean_pct':-7.0,'super_tier1_all_falling':True} if p=='2026-10' else {})},'房见/榆叶飞云/盲牤月报样本；8月16城，10月同比15城，样本不恒定。不能替代NBS全市指数。')
 add('sh_transaction_price_defense','2026',{'price_band_cny_sqm':[45000,48000],'claimed_peak_drawdown_pct':30,'comparison':'30%+'},'用户给定样本价格带及30%+回撤口径；板块/样本/原始高点尚待来源核实，不据此重写官方曲线。')
 add('sh_secondhand_monthly_contracts','2026-11',{'value':26499,'unit':'套','reference_threshold':20000},'用户已核实输入；统计范围及来源网页待补。')
 defaults={'bj_secondhand_monthly_contracts':{'observations':[],'threshold':15000},'bj_lianjia_weekend_contracts':{'observations':[],'thresholds':[800,1000,1200]},'decline_rise_ratio':{'observations':[],'thresholds':[10,16,20]},'sh_weekly_viewings':{'observations':[]},'bj_weekly_viewings':{'observations':[]}};
 for k,v in defaults.items():cross.setdefault('placeholders',{}).setdefault(k,v)
 atomic_json(path,cross);return thresholds,cross

def enrich(payload,snapshot,root,corporate):
 thresholds,cross=seed_files(root);cities={k:city_cycle(v) for k,v in payload['cities'].items()};periods=sorted(set(r['period'] for c in cities.values() for r in c.get('series',[])))[-24:];quad=[]
 for p in periods:
  coords={}
  for city,c in cities.items():
   r=next((r for r in c.get('series',[]) if r['period']==p),None)
   coords[city]={'x':r['yoy_pct'],'y':r['mom_3m_pct'],'quadrant':r['quadrant'],'status':'OK' if r['quadrant'] else 'NEED_WEB'} if r else {'x':None,'y':None,'quadrant':None,'status':'NEED_WEB'}
  quad.append({'period':p,'cities':coords})
 h=load_json(root/'data/history/indicators_history.json',{});g={str(r['REPORT_DATE'])[:7]:r.get('DOMESTICL_PRODUCT_BASE') for r in snapshot.get('series',{}).get('gdp',[])};series=[];pf=thresholds['provident_fund']
 for p,current in sorted(g.items()):
  if p<'2015-01':continue
  bank=h.get('household_loans',{}).get(p,{}).get('value');a=g.get(str(int(p[:4])-1)+'-12');b=g.get(shift(p,-12));den=current if p.endswith('-12') else a+current-b if all(v is not None for v in [a,current,b]) else None
  if bank is None or den is None:continue
  # No back-casting a 2024 stock into earlier years. Current broad values are explicitly stale estimates.
  calibrated=pf['value_trillion_cny'] if p>=pf['period'] else None;r={'period':p,'bank_household_loans_trillion':bank,'nominal_gdp_ttm_trillion':den/10000,**leverage(bank,den/10000,calibrated),'provident_fund_period':pf['period'] if calibrated is not None else None,'broad_scope':'estimated_with_provident_fund' if calibrated is not None else None,'status':'OK','source':h['household_loans'][p]['source'],'provident_fund_source':pf['source'],'broad_estimate_stale_months':month_delta(p,pf['period']) if calibrated is not None else None};series.append(r)
  for k in ['narrow_household_leverage_ratio','broad_household_leverage_ratio_est']:
   if r[k] is not None:upsert(h,k,p,{'value':r[k],'unit':'%','status':'OK','source':[r['source'],pf['source']] if k.startswith('broad') else r['source'],'notes':'estimated_with_provident_fund; 2024-12 stock held constant' if k.startswith('broad') else 'Bank household loans / matched quarter GDP TTM'},snapshot['generated_at'])
 for city,c in cities.items():
  for r in c.get('series',[]):
   for k in ['own_peak_index','drawdown_from_own_peak']:upsert(h,'housing_'+city+'_'+k,r['period'],{'value':r[k],'unit':'own peak=100' if k=='own_peak_index' else '%','status':'OK','source':'derived from public monthly city series','notes':'Ex-post full sample peak; not PIT signal'},snapshot['generated_at'])
 atomic_json(root/'data/history/indicators_history.json',h)
 payload.update(data_schema=4,housing_cycle={'peak_definition':'Each city observed maximum since2021-01; ex-post descriptive, not investable PIT signal','cities':cities,'quadrant_history':quad,'quadrant_definition':{'x':'12-month YoY %','y':'3-month cumulative compounded change %'}},household_leverage={'series':series,'latest':series[-1] if series else None,'provident_fund':pf},cycle_thresholds=thresholds,corporate_income=corporate,cross_validation_series=cross,v3_compatibility={'cities_price_field':'deprecated_2021_peak_reference_for_existing_V3_UI_only','new_calculations':'housing_cycle cities own_peak_index','html_phase':'unchanged V3; Phase2 will consume V4 metrics'})
 return payload
