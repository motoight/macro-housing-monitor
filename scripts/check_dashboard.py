"""Static, dependency-light artifact checks suitable for GitHub Actions."""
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
 payload=json.loads((ROOT/'docs/dashboard_data.json').read_text());assert len(payload['indicators'])==106
 marker='window.__DASHBOARD_DATA__=';inline=scripts[0].split(marker,1)[1].rstrip().removesuffix(';');assert json.loads(inline)==payload
 for path in [ROOT/'docs/dashboard_data.json',ROOT/'docs/index.html',ROOT/'data/history/indicators_history.json',ROOT/'data/public_latest.json']:
  text=path.read_text();assert not re.search(r'/Users/|/home/|BEGIN (?:RSA |OPENSSH )?PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20}',text),path.name
 print(json.dumps({'status':'PASS','script_blocks':len(scripts),'indicator_count':len(payload['indicators']),'external_assets':0,'html_bytes':(ROOT/'docs/index.html').stat().st_size},ensure_ascii=False))
if __name__=='__main__':main()
