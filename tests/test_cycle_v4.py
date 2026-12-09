import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from cycle_v4 import city_cycle,classify,leverage
from fetch_corporate_income import aggregate,attribution
class V4(unittest.TestCase):
 def test_own_peak_after2021(self):
  c=city_cycle([{'period':'2021-01','chain':100},{'period':'2022-01','chain':120},{'period':'2022-02','chain':90}]);self.assertEqual(c['peak_period'],'2022-01');self.assertEqual(c['months_since_peak'],1);self.assertEqual(c['own_peak_index'],75);self.assertEqual(c['t_aligned_series'][0]['t'],0)
 def test_quadrants(self):
  self.assertEqual([classify(a,b) for a,b in [(0,0),(-1,0),(0,-1),(-1,-1)]],['领涨','走强','转弱','落后']);self.assertIsNone(classify(None,1))
 def test_three_month_compounded(self):
  c=city_cycle([{'period':'2021-01','chain':100},{'period':'2021-02','chain':110},{'period':'2021-03','chain':121},{'period':'2021-04','chain':133.1}]);self.assertAlmostEqual(c['series'][-1]['mom_3m_pct'],33.1)
 def test_leverage(self):
  r=leverage(80,140,8);self.assertAlmostEqual(r['narrow_household_leverage_ratio'],80/140*100);self.assertAlmostEqual(r['broad_household_leverage_ratio_est'],88/140*100);self.assertIsNone(leverage(80,0,8)['narrow_household_leverage_ratio'])
 def test_attribution_signed_denominator_and_outlier(self):
  rows=[{'industry':'保险','revenue':150,'prior_revenue':100,'profit':30,'prior_profit':10},{'industry':'制造','revenue':80,'prior_revenue':100,'profit':8,'prior_profit':10}];r=aggregate(rows);self.assertTrue(r['attribution']['revenue']['outlier_alert']);self.assertAlmostEqual(r['full']['revenue_yoy_pct'],15);self.assertAlmostEqual(r['nonfinancial']['revenue_yoy_pct'],-20);self.assertEqual(r['attribution']['revenue']['negative_top5'][0]['industry'],'制造')
 def test_outlier_strictly_greater30(self):
  r=attribution([{'industry':'a','profit':30,'prior_profit':0},{'industry':'b','profit':70,'prior_profit':0}],'profit');self.assertEqual([x['industry'] for x in r['outliers']],['b'])
 def test_zero_delta_no_infinite_contribution(self):
  r=attribution([{'industry':'a','profit':2,'prior_profit':1},{'industry':'b','profit':0,'prior_profit':1}],'profit');self.assertFalse(r['outlier_alert']);self.assertIsNone(r['positive_top5'][0]['contribution_pct'])
