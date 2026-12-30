import json,re,sys
from batch import grade
from agent import folder
from prepare import CACHE
refs=dict(re.findall(r'(Q\d+)\s+([^\n]+)',(folder/'参考答案.md').read_text(encoding='utf8')))
def audit(path):
    rows=list(map(json.loads,path.read_text(encoding='utf8').splitlines()))
    final={r['id']:r for r in rows}
    failed=[]
    points=0
    for k,v in refs.items():
        expected=dict(p.split('=') for p in v.split('，'))
        a=final.get(k,{}).get('answer',{})
        bad=grade(a,expected)
        if bad or expected.keys()!=a.keys():failed.append(k)
        points+=60*(1-len(bad)/len(expected))
    print(path.name,'已运行',len(final),'全对',len(refs)-len(failed),'未通过或未跑',failed,'结果分',points,'tokens',sum((r.get('usage') or {}).get('total_tokens',0) for r in rows) if all(r.get('usage') for r in rows) else '不适用或用量不全')
if __name__=='__main__':
    for p in ['v01/baseline.jsonl','v02/replay.jsonl','v02/live.jsonl']:
        if (CACHE/p).exists():audit(CACHE/p)
