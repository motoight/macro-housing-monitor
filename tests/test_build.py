import sys,unittest,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import update_and_build as b
class BuildTests(unittest.TestCase):
 def test_reject_bad_source_run_without_overwriting_publication(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);(root/'data').mkdir();(root/'docs').mkdir();(root/'docs/index.html').write_text('previous-good')
   snapshot={'as_of':'today','generated_at':'now','indicators':{},'series':{},'summary':{'counts':{'OK':0,'ERROR':12}}}
   with self.assertRaises(RuntimeError):b.publish_snapshot(snapshot,root)
   self.assertEqual((root/'docs/index.html').read_text(),'previous-good');self.assertFalse((root/'docs/dashboard_data.json').exists())
 def test_inline_json_cannot_terminate_script(self):
  text=b.render_dashboard({'unsafe':'</script><script>bad()</script>'})
  self.assertEqual(text.count('</script>'),2);self.assertIn('\\u003c/script>',text)
if __name__=='__main__':unittest.main()
