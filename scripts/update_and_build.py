#!/usr/bin/env python3
"""Collect public data, upsert history, build file/HTTP-compatible static dashboard."""
import argparse,datetime as dt,json,os,subprocess,sys,time
from pathlib import Path
from history_store import load_json,atomic_json,public_snapshot
ROOT=Path(__file__).resolve().parents[1]

def render_dashboard(payload):
 template=(ROOT/'scripts/dashboard_template.html').read_text(encoding='utf-8')
 inline=json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c').replace('\u2028','\\u2028').replace('\u2029','\\u2029')
 if template.count('__INLINE_DASHBOARD_JSON__')!=1:raise ValueError('Template inline data marker must occur once')
 return template.replace('__INLINE_DASHBOARD_JSON__',inline)

def publish_snapshot(snapshot,root=ROOT):
 public=public_snapshot(snapshot);previous=load_json(root/'data/public_latest.json',None)
 current_ok=snapshot['summary']['counts']['OK'];errors=snapshot['summary']['counts']['ERROR'];previous_ok=previous['summary']['counts']['OK'] if previous else 0
 if errors or current_ok<max(60,previous_ok-3):
  raise RuntimeError('Source-quality gate rejected build: OK=%s ERROR=%s. Existing public files remain unchanged; good history retained.'%(current_ok,errors))
 payload={**public,'history_snapshots':load_json(root/'data/history/snapshots_index.json',[]),'manual_supplements':load_json(root/'data/manual_supplements.json',{'indicators':{}}),'data_schema':1}
 rendered=render_dashboard(payload)
 # All validation precedes replacing existing public artifacts.
 atomic_json(root/'data/public_latest.json',public)
 atomic_json(root/'docs/dashboard_data.json',payload)
 tmp=root/'docs/index.html.tmp';tmp.write_text(rendered,encoding='utf-8');os.replace(tmp,root/'docs/index.html')
 return payload

def main():
 parser=argparse.ArgumentParser(description=__doc__);g=parser.add_mutually_exclusive_group();g.add_argument('--full-refresh',action='store_true');g.add_argument('--incremental',action='store_true');parser.add_argument('--as-of',default=dt.date.today().isoformat());a=parser.parse_args();mode='full-refresh' if a.full_refresh else 'incremental';started=time.monotonic()
 command=[sys.executable,str(ROOT/'scripts/fetch_monthly_chen_indicators.py'),'--'+mode,'--as-of',a.as_of]
 run=subprocess.run(command,cwd=ROOT)
 if run.returncode:raise SystemExit(run.returncode)
 snapshot=load_json(ROOT/'data/monthly_chen_indicators_latest.json',{})
 try:payload=publish_snapshot(snapshot)
 except Exception as error:print(str(error),file=sys.stderr);raise SystemExit(1)
 elapsed=time.monotonic()-started;metadata={'mode':mode,'as_of':a.as_of,'elapsed_seconds':round(elapsed,3),**snapshot['incremental_run'],**snapshot['history_update'],'coverage':snapshot['summary']['counts'],'source_request_count':len(snapshot['source_probes']),'pbc_credit_downloads':[p['key'] for p in snapshot['source_probes'] if p['key'].startswith('pbc_credit_') and p['status']=='OK'],'history_bytes':(ROOT/'data/history/indicators_history.json').stat().st_size,'html_bytes':(ROOT/'docs/index.html').stat().st_size}
 logs=load_json(ROOT/'data/build_runs.json',[]);logs.append(metadata);atomic_json(ROOT/'data/build_runs.json',logs)
 print('BUILD_RESULT '+json.dumps(metadata,ensure_ascii=False))
if __name__=='__main__':main()
