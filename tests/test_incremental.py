import sys,unittest
from pathlib import Path
from unittest.mock import MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import fetch_monthly_chen_indicators as m
class IncrementalTests(unittest.TestCase):
 def test_latest_only_report_does_not_walk_historical_pages(self):
  c=m.Collector('2026-12-09');r=MagicMock();r.json.return_value={'result':{'pages':100,'data':[{'REPORT_DATE':'2026-12-08','value':1}]}};c.get=MagicMock(return_value=r)
  rows=c.em('latest','TEST',size=1,all_pages=False)
  self.assertEqual(len(rows),1);self.assertEqual(c.get.call_count,1)
if __name__=='__main__':unittest.main()
