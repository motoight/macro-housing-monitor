import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
try:
 from fetch_monthly_chen_indicators import parse_credit_table, household_ratio, market_snapshot, switch_action, chained_drawdown, number, parse_tsf_table, html_tables, Collector
except ImportError:
 parse_credit_table=household_ratio=market_snapshot=switch_action=chained_drawdown=number=parse_tsf_table=html_tables=Collector=None
class IndicatorsTest(unittest.TestCase):
 def setUp(self): self.assertIsNotNone(number,'indicator helpers not implemented')
 def test_blank_not_zero(self):
  for v in [None,'','--','—','N/A']:self.assertIsNone(number(v))
  self.assertEqual(number('1,234.50'),1234.5)
 def test_scoped_household_table(self):
  rows=[['金融机构人民币信贷收支表'],['项目','2026.01','2026.02'],['1.住户存款 Deposits of Households','10000','12000'],['活期存款 Demand Deposits','4000','4500'],['定期及其他存款 Time & Other Deposits','6000','7500'],['2.非金融企业存款','50000','60000'],['活期存款 Demand Deposits','50000','60000'],['定期及其他存款','0','0'],['1.住户贷款 Loans to Households','4000','5000'],['短期贷款','1000','1200'],['中长期贷款','3000','3800']]
  s=parse_credit_table(rows)
  self.assertEqual(s['2026-02']['demand'],4500)
  self.assertEqual(s['2026-02']['loans'],5000)
  self.assertEqual(s['2026-02']['term'],7500)
 def test_ratio_alignment_and_units(self):
  r=household_ratio({'deposit':1200000,'loans':800000},1000000,'2025-12','2025-12')
  self.assertEqual(r['net_deposits_trillion'],40)
  self.assertEqual(r['ratio'],.4)
  self.assertIsNone(household_ratio({'deposit':1200000,'loans':800000},1000000,'2026-10','2026-09'))
 def test_ma_and_cutoff(self):
  rows=[{'date':'2026-10-%02d'%i,'close':100} for i in range(1,31)]
  rows +=[{'date':'2026-11-%02d'%i,'close':100} for i in range(1,31)]
  rows +=[{'date':'2026-12-01','close':80},{'date':'2026-12-31','close':99999}]
  v=market_snapshot(rows,'2026-12-09')
  self.assertAlmostEqual(v['ma60'],(59*100+80)/60)
  self.assertEqual(v['date'],'2026-12-01')
  self.assertEqual(v['effective_ma60_state'],'BELOW')
 def test_hysteresis(self):
  self.assertEqual(switch_action(-2,7.1,None)['state'],'DEFENSIVE')
  self.assertEqual(switch_action(-2,8,None)['state'],'UNKNOWN')
  self.assertEqual(switch_action(0,7,'DEFENSIVE')['state'],'DEFENSIVE')
  self.assertEqual(switch_action(2.6,7,'DEFENSIVE')['state'],'LONG')
  self.assertIsNone(switch_action(-2,None,None)['value'])
 def test_chain_not_base_index_division(self):
  rows=[{'period':'2020-12','mom_index':100},{'period':'2021-01','mom_index':110},{'period':'2021-02','mom_index':100},{'period':'2021-03','mom_index':90},{'period':'2022-01','mom_index':100}]
  self.assertIsNone(chained_drawdown(rows)) # gap disallows pretend continuous history
  rows=rows[:-1]
  self.assertAlmostEqual(chained_drawdown(rows)['drawdown_pct'],-10)
 def test_tsf_skip_title_and_expand_month(self):
  content='<table><tr><td colspan="5">社会融资规模存量统计表</td></tr><tr><td></td><td colspan="2">2026.1</td><td colspan="2">2026.2</td></tr><tr><td>社会融资规模存量 AFRE(stock)</td><td>449.11</td><td>8.2</td><td>451.4</td><td>8.2</td></tr></table>'
  result=parse_tsf_table(html_tables(content)[0],'stock','2026-02')
  self.assertEqual(result['2026-02'],{'value':451.4,'growth':8.2})
 def test_module_failure_isolated(self):
  c=Collector('2026-12-09')
  def boom():raise ValueError('deliberate test failure')
  c.safe('failed_test',boom)
  c.safe('continued',lambda:c.add('good_test',7,'2026-10','test'))
  self.assertEqual(c.indicators['failed_test']['status'],'ERROR')
  self.assertIsNone(c.indicators['failed_test']['value'])
  self.assertEqual(c.indicators['good_test']['status'],'OK')
 def test_tsf_flow_months_are_rows(self):
  rows=[['社会融资规模增量统计表'],['项目','社会融资规模增量','人民币贷款'],['2026.09','35547','12734'],['2026.10','11429','-5846'],['2026.11','','']]
  parsed=parse_tsf_table(rows,'flow','2026-12')
  self.assertEqual(parsed['2026-10']['value'],11429)
  self.assertNotIn('2026-11',parsed)
 def test_unicode_city_raw_caches_do_not_collide(self):
  from unittest.mock import patch, MagicMock
  import tempfile
  c=Collector('2026-12-09')
  with tempfile.TemporaryDirectory() as td:
   c.cache=Path(td)
   with patch('fetch_monthly_chen_indicators.requests.Session') as session:
    for city in ['上海','北京','深圳','杭州','成都']:
     response=MagicMock();response.content=city.encode();response.status_code=200;response.url='https://example.org/'+city
     session.return_value.get.return_value=response
     c.get('housing_'+city,response.url)
   paths=[p['raw_file'] for p in c.probes]
   self.assertEqual(len(set(paths)),5)
   self.assertEqual([Path(p).read_bytes() for p in paths],[x.encode() for x in ['上海','北京','深圳','杭州','成都']])
class V2Tests(unittest.TestCase):
 def test_beijing_october_numeric_header_and_scope(self):
  import fetch_monthly_chen_indicators as m
  rows=[['北京市金融机构本外币信贷收支表'],['单位:亿元人民币'],['项目']+[float('2026.%02d'%i) for i in range(1,13)],['1.住户存款']+[100]*10+[None]*2,['活期存款']+[40]*10+[None]*2,['定期及其他存款']+[60]*10+[None]*2,['2.非金融企业存款']+[999]*12,['活期存款']+[999]*12,['1.住户贷款']+[50]*10+[None]*2,['中长期贷款']+[30]*10+[None]*2,['2.企事业单位贷款']+[500]*12,['中长期贷款']+[900]*12]
  result=m.parse_beijing_rows(rows,'2026-10')
  self.assertEqual(result['deposit'],100)
  self.assertEqual(result['demand'],40)
  self.assertEqual(result['mlt'],30)
  with self.assertRaises(ValueError):m.parse_beijing_rows(rows,'2026-11')
 def test_shanghai_parallel_currency_and_ytd(self):
  import fetch_monthly_chen_indicators as m
  rows=[[None,'上海中外资金融机构本外币信贷收支表',None,None,None,None,None,None,'外汇表'],[None,None,'2026年','10月','单位','亿元人民币'],['1.住户存款',100,10,'1.住户贷款',50,-2,None,'住户存款',999],['活期存款',40,1,'短期贷款',20,-3],['定期及其他存款',60,9,'中长期贷款',30,1],['2.非金融企业存款',500,0,'2.企事业贷款',500,0],['活期存款',888,0,'中长期贷款',999,0]]
  r=m.parse_shanghai_rows(rows,'2026-10');self.assertEqual(r['loans_ytd'], -2);self.assertEqual(r['mlt'],30);self.assertEqual(r['demand'],40)
  with self.assertRaises(ValueError):m.parse_shanghai_rows(rows,'2026-09')
 def test_shenzhen_ytd_sign_scope_not_monthly_or_balance(self):
  import fetch_monthly_chen_indicators as m
  text='前十个月人民币存款增加100亿元。其中，住户存款增加20亿元，非金融企业存款增加90亿元。前十个月人民币贷款增加30亿元。分部门看，住户部门贷款减少6亿元，其中，短期贷款减少8亿元，中长期贷款增加2亿元；非金融企业贷款增加99亿元，中长期贷款增加80亿元。'
  r=m.parse_shenzhen_report(text,'2026-10');self.assertEqual(r,{'deposits_ytd_change':20,'loans_ytd_change':-6,'mlt_loans_ytd_change':2})
 def test_survey_house_not_cpi_and_missing_purchase_not_zero(self):
  import fetch_monthly_chen_indicators as m
  text='对下季度物价9.3%的居民预期“下降”。对下季房价，8.5%的居民预期“上涨”，54.6%的居民预期“基本不变”，25.6%的居民预期“下降”。倾向于“更多储蓄”的居民占62.9%。未来三个月准备增加支出的项目：教育(30.9%)、医疗(30.8%)。'
  r=m.parse_depositor_survey(text);self.assertEqual(r['survey_house_price_up'],8.5);self.assertEqual(r['survey_house_price_down'],25.6);self.assertEqual(r['survey_more_saving_intent'],62.9);self.assertIsNone(r['survey_home_purchase_intent'])
 def test_yoy_requires_same_month_prior_year(self):
  import fetch_monthly_chen_indicators as m
  self.assertAlmostEqual(m.aligned_city_yoy(110,100,'2026-10','2025-10'),10)
  self.assertIsNone(m.aligned_city_yoy(110,100,'2026-10','2025-12'))
 def test_async_index_feeds_use_latest_common_completed_day(self):
  import fetch_monthly_chen_indicators as m
  import datetime
  c=m.Collector('2026-12-09')
  dates=[(datetime.date(2026,9,1)+datetime.timedelta(days=i)).isoformat() for i in range(70)]
  for sym,end in [('sh000001',70),('sz399006',69)]:
   bars=[{'date':date,'close':100+i} for i,date in enumerate(dates[:end])]
   c.internal[sym]=bars
   snap=m.market_snapshot(bars,'2026-12-09');c.add('index_'+sym,snap,snap['date'],'test')
  c.derivatives()
  self.assertEqual(c.indicators['sh_cyb_bias60_spread']['period'],dates[68])
  self.assertEqual(c.indicators['sh_minus_cyb_points']['value'],0)
if __name__=='__main__':unittest.main()
