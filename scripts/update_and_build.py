#!/usr/bin/env python3
"""Collect public data, upsert history, build file/HTTP-compatible static dashboard."""
import argparse,datetime as dt,json,os,subprocess,sys,time
from pathlib import Path
from history_store import cih_esf_payload,load_json,atomic_json,merge_cih_history
ROOT=Path(__file__).resolve().parents[1]

def render_dashboard(payload):
 template=(ROOT/'scripts/dashboard_template.html').read_text(encoding='utf-8')
 inline=json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c').replace('\u2028','\\u2028').replace('\u2029','\\u2029')
 if template.count('__INLINE_DASHBOARD_JSON__')!=1:raise ValueError('Template inline data marker must occur once')
 score=(ROOT/'scripts/cycle_score.js').read_text(encoding='utf-8')
 return template.replace('__INLINE_CYCLE_SCORE__',score).replace('__INLINE_DASHBOARD_JSON__',inline)

def refresh_local_libraries(payload,root=ROOT):
 for key, default in [('cross_validation_series',{}),('research_notes',{'notes':[]}),
                      ('bellwether_compounds',{'compounds':[]})]:
  payload[key]=load_json(root/'data'/f'{key}.json', payload.get(key,default))
 return payload

def write_dashboard(payload,root=ROOT):
 rendered=render_dashboard(payload)
 atomic_json(root/'data/public_latest.json',payload)
 atomic_json(root/'docs/dashboard_data.json',payload)
 (root/'docs/index.html').write_text(rendered,encoding='utf-8')
 return payload

def publish_snapshot(snapshot,root=ROOT,corporate=None):
 from dashboard_payload import build_payload
 payload=build_payload(snapshot,root)
 current_ok=payload['summary']['counts']['OK'];errors=payload['summary']['counts']['ERROR']
 if errors or current_ok<50:
  raise RuntimeError('Source-quality gate rejected build: OK=%s ERROR=%s. Existing public files remain unchanged; good history retained.'%(current_ok,errors))
 from cycle_v4 import enrich
 corporate=corporate or load_json(root/'data/history/corporate_earnings_history.json',{})
 corporate={k:v for k,v in corporate.items() if k!='raw_quarters'}
 payload=enrich(payload,snapshot,root,corporate)
 return write_dashboard(refresh_local_libraries(payload,root),root)

def refresh_cih_only(as_of):
 from fetch_monthly_chen_indicators import Collector
 collector=Collector(as_of)
 block=collector.cih_esf()
 if block['status']!='OK':raise SystemExit(1)
 history=load_json(collector.history_path,{})
 changed=merge_cih_history(history,block,collector.today)
 atomic_json(collector.history_path,history)
 payload=load_json(ROOT/'docs/dashboard_data.json',{})
 payload['cih_esf_100']=cih_esf_payload(history,block,as_of)
 write_dashboard(refresh_local_libraries(payload))
 print(f'CIH_INCREMENTAL_OK {changed} changed records')


def main():
 parser=argparse.ArgumentParser(description=__doc__);g=parser.add_mutually_exclusive_group();g.add_argument('--build-only',action='store_true',help='Refresh local libraries and render the cached dashboard; no network requests');g.add_argument('--cih-only',action='store_true',help='Update only CIH and rebuild the cached dashboard');g.add_argument('--full-refresh',action='store_true');g.add_argument('--incremental',action='store_true');parser.add_argument('--as-of',default=dt.date.today().isoformat());a=parser.parse_args();mode='full-refresh' if a.full_refresh else 'incremental';started=time.monotonic()
 if a.cih_only:
  dt.date.fromisoformat(a.as_of);refresh_cih_only(a.as_of);return
 if a.build_only:
  payload=load_json(ROOT/'docs/dashboard_data.json',{});write_dashboard(refresh_local_libraries(payload));print('BUILD_ONLY_OK');return
 command=[sys.executable,str(ROOT/'scripts/fetch_monthly_chen_indicators.py'),'--'+mode,'--as-of',a.as_of]
 run=subprocess.run(command,cwd=ROOT)
 if run.returncode:raise SystemExit(run.returncode)
 snapshot=load_json(ROOT/'data/monthly_chen_indicators_latest.json',{})
 from fetch_corporate_income import run as corporate_run
 corporate=corporate_run(full_refresh=a.full_refresh,as_of=a.as_of)
 try:payload=publish_snapshot(snapshot,corporate=corporate)
 except Exception as error:print(str(error),file=sys.stderr);raise SystemExit(1)
 elapsed=time.monotonic()-started;metadata={'mode':mode,'as_of':a.as_of,'elapsed_seconds':round(elapsed,3),**snapshot['incremental_run'],**snapshot['history_update'],'coverage':payload['summary']['counts'],'housing_collection':snapshot.get('housing_collection',{}),'cih_esf_100_status':payload['cih_esf_100']['status'],'source_request_count':len(snapshot['source_probes']),'pbc_credit_downloads':[p['key'] for p in snapshot['source_probes'] if p['key'].startswith('pbc_credit_') and p['status']=='OK'],'history_bytes':(ROOT/'data/history/indicators_history.json').stat().st_size,'html_bytes':(ROOT/'docs/index.html').stat().st_size}
 logs=load_json(ROOT/'data/build_runs.json',[]);logs.append(metadata);atomic_json(ROOT/'data/build_runs.json',logs)
 print('BUILD_RESULT '+json.dumps(metadata,ensure_ascii=False))
if __name__=='__main__':main()
