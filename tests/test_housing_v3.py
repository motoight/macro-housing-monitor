import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from housing_v3 import price_chain, derive_balances, parse_rvd
class V3(unittest.TestCase):
 def test_chain_peak_not_january(self):
  rows=[{'period':'2021-01','mom':1,'yoy':2},{'period':'2021-02','mom':10,'yoy':3},{'period':'2021-03','mom':-10,'yoy':4}]
  out=price_chain(rows)
  self.assertAlmostEqual(out[1]['price'],100);self.assertAlmostEqual(out[-1]['price'],90)
 def test_gap_not_bridged(self):
  with self.assertRaises(ValueError):price_chain([{'period':'2021-01','mom':1},{'period':'2021-03','mom':1}])
 def test_same_month_yoy(self):
  b={'2024-01':{'loans':100,'demand':40,'deposit':100,'term':60,'mlt':80},'2025-01':{'loans':110,'demand':44,'deposit':120,'term':76,'mlt':90}}
  r=derive_balances(b)[-1];self.assertAlmostEqual(r['loan_yoy'],10);self.assertAlmostEqual(r['term_share'],76/120*100);self.assertIsNone(r['mlt_change'])
 def test_beijing_single_month_leading_zero(self):
  from fetch_monthly_chen_indicators import parse_beijing_rows
  rows=[['北京市中外资金融机构本外币存贷款主要项目表'],['2024年01月 单位:亿元人民币'],['项目','月末余额','比年初增减额'],['住户存款',100,10],['活期存款',40,4],['定期及其他存款',60,6],['住户贷款',70,7],['中长期贷款',50,5]]
  self.assertEqual(parse_beijing_rows(rows,'2024-01')['loans'],70)
 def test_shanghai_city_title_variant(self):
  from fetch_monthly_chen_indicators import parse_shanghai_rows
  rows=[[None,'上海市中外资金融机构本外币信贷收支表'],[None,None,'2026年','9月','单位','亿元人民币'],['住户存款',100,10,'住户贷款',60,6],['活期存款',40,4,'中长期贷款',50,5],['定期及其他存款',60,6]]
  self.assertEqual(parse_shanghai_rows(rows,'2026-09')['loans'],60)
 def test_rvd_real_fixture(self):
  p=Path(__file__).resolve().parents[1]/'data/rvd_probe/16.xls'
  if not p.exists():self.skipTest('Live raw fixture not present')
  r=parse_rvd(p.read_bytes(),16)
  self.assertEqual(r[-1]['value'],r[-1]['primary']+r[-1]['secondary'])
