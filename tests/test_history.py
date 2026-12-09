import sys,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
try:import history_store as h
except ImportError:h=None
class HistoryTests(unittest.TestCase):
 def setUp(self):self.assertIsNotNone(h,'history_store must exist')
 def test_upsert_repeat_does_not_duplicate_or_rewrite_timestamp(self):
  history={};r={'value':7.1,'unit':'%','status':'OK','source':'https://www.pbc.gov.cn','notes':'published'}
  h.upsert(history,'m2_yoy','2026-10',r,'2026-12-09');before=copy.deepcopy(history)
  h.upsert(history,'m2_yoy','2026-10',r,'2026-12-10');self.assertEqual(history,before)
 def test_error_never_destroys_valid_history(self):
  history={};h.upsert(history,'x','2026-10',{'value':5,'status':'OK'},'day1')
  h.upsert(history,'x','2026-10',{'value':None,'status':'ERROR'},'day2')
  self.assertEqual(history['x']['2026-10']['value'],5)
 def test_year_seal_requires_every_month_and_household_component(self):
  history={}
  for month in range(1,13):
   for key in h.HOUSEHOLD_FIELDS.values():h.upsert(history,key,'2024-%02d'%month,{'value':1,'unit':'CNY trillion','status':'OK','source':'https://www.pbc.gov.cn'},'now')
  self.assertTrue(h.is_sealed_year(history,2024,2026))
  self.assertFalse(h.is_sealed_year(history,2024,2025))
  del history['household_loans']['2024-04'];self.assertFalse(h.is_sealed_year(history,2024,2026))
 def test_rehydrate_uses_correct_yiyuan_units(self):
  history={}
  for field,key in h.HOUSEHOLD_FIELDS.items():h.upsert(history,key,'2024-12',{'value':2,'unit':'CNY trillion','status':'OK','source':'https://www.pbc.gov.cn'},'now')
  self.assertEqual(h.restore_households(history,2024)['2024-12']['deposit'],20000)
 def test_daily_snapshot_idempotent(self):
  rows=[];h.upsert_snapshot(rows,{'run_date':'2026-12-09','m2_yoy':7});h.upsert_snapshot(rows,{'run_date':'2026-12-09','m2_yoy':8});self.assertEqual(len(rows),1);self.assertEqual(rows[0]['m2_yoy'],8)
 def test_public_projection_excludes_raw_private_paths(self):
  s={'as_of':'2026-12-09','generated_at':'now','indicators':{'x':{'value':1,'source':'https://www.pbc.gov.cn','status':'OK','period':'2026-10','reason':'public'}},'series':{},'source_probes':[{'raw_file':'/Users/example/private'}],'secret':'do-not-copy'}
  payload=h.public_snapshot(s);self.assertNotIn('source_probes',payload);self.assertNotIn('secret',payload);self.assertNotIn('/Users',str(payload))
 def test_whole_ingest_is_idempotent(self):
  import tempfile
  snapshot={'generated_at':'now','as_of':'2026-12-09','indicators':{'m2_yoy':{'value':7.1,'unit':'%','status':'OK','source':'https://www.pbc.gov.cn','period':'2026-10'}},'summary':{'counts':{'OK':1,'NEED_WEB':0}},'series':{}}
  with tempfile.TemporaryDirectory() as td:
   path=Path(td)/'indicators_history.json'
   first=h.update_history(snapshot,path);before=path.read_bytes();snapshot['generated_at']='later';second=h.update_history(snapshot,path)
   self.assertEqual(first['changed_records'],1);self.assertEqual(second['changed_records'],0);self.assertEqual(before,path.read_bytes())
if __name__=='__main__':unittest.main()
