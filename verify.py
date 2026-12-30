import agent,json,re,math,io
from unittest.mock import patch
from pathlib import Path
def verify(path):
    refs=dict(re.findall(r'(Q\d+)\s+([^\n]+)',(agent.folder/'参考答案.md').read_text(encoding='utf8')))
    rows=[json.loads(l) for l in path.read_text(encoding='utf8').splitlines()]
    answers={r['id']:r['answer'] for r in rows if 'answer' in r}
    assert len(refs)==50 and refs.keys()==answers.keys()
    n=0
    for k,v in refs.items():
        expected=dict(p.split('=') for p in v.split('，'))
        a=answers[k]
        assert a.keys()==expected.keys(),(k,a,expected)
        for field,val in a.items():
            t=expected[field]
            assert (math.isclose(val,float(t),rel_tol=1e-6,abs_tol=1e-6) if isinstance(val,float) else str(val)==t),(k,field,val,t)
            n+=1
    print(path.name,len(answers),n)
if __name__=='__main__':
    import sys
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else max(agent.CACHE.glob('run-*.jsonl')))
    log=io.StringIO()
    with patch.object(agent,'api',side_effect=[('bad command',{}),('join',{})]):
        a=agent.run('test','三表匹配',True,log)
    assert '行数' in a and len(log.getvalue().splitlines())==2
    print('retry OK')
