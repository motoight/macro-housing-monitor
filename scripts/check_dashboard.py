"""V3 static release gate: syntax, inline parity, private data and scope."""
import json,re,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 html=(ROOT/'docs/index.html').read_text();scripts=re.findall(r'<script[^>]*>(.*?)</script>',html,re.S|re.I)
 assert len(scripts)==2 and len(html)>10000
 for s in scripts:
  with tempfile.NamedTemporaryFile(suffix='.js',mode='w') as f:
   f.write(s);f.flush();subprocess.run(['node','--check',f.name],check=True)
 assert not re.search(r'<(?:script|link|img)[^>]+(?:src|href)=["\']https?://',html,re.I)
 payload=json.loads((ROOT/'docs/dashboard_data.json').read_text());assert payload['data_schema'] in [3,4]
 assert '<title>中国核心城市楼市周期观察</title>' in html
 for forbidden in ['重远投资观','大摩','MVP-2A','mvp_2a','index_sh','index_sz','financing_buy','纳指','科创50']:
  assert forbidden not in html,forbidden
 marker='window.__DASHBOARD_DATA__=';inline=scripts[0].split(marker,1)[1].rstrip().removesuffix(';');inline_payload=json.loads(inline)
 if payload['data_schema']==3:assert inline_payload==payload
 else:
  assert inline_payload==payload,'V4 inline fallback must exactly match public JSON'
  assert len(payload['housing_cycle']['cities'])==7
  for c in payload['housing_cycle']['cities'].values():assert abs(max(r['own_peak_index'] for r in c['series'])-100)<1e-6
 assert len(payload['cities'])==7
 for city,rows in payload['cities'].items():
  assert len(rows)>=60,(city,len(rows));assert rows[0]['period']=='2021-01';assert abs(max(r['price'] for r in rows if r['period'].startswith('2021'))-100)<1e-6
 for city in ['sh','bj']:
  rows=payload['history'][city];assert sum(r['loan_yoy'] is not None for r in rows)>=(23 if city=='sh' else 24),(city,'incomplete regional YoY history')
 for path in [ROOT/'docs/dashboard_data.json',ROOT/'docs/index.html',ROOT/'data/history/indicators_history.json',ROOT/'data/public_latest.json']:
  text=path.read_text();assert not re.search(r'/Users/|/home/|BEGIN (?:RSA |OPENSSH )?PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20}',text),path.name
 print(json.dumps({'status':'PASS','script_blocks':len(scripts),'indicator_count':len(payload['indicators']),'city_months':{k:len(v) for k,v in payload['cities'].items()},'external_assets':0,'html_bytes':(ROOT/'docs/index.html').stat().st_size},ensure_ascii=False))
if __name__=='__main__':main()
