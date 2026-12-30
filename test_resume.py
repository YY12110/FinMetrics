import batch as b, tempfile,contextlib,io,shutil,os
from unittest.mock import patch
with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,DEEPSEEK_API_KEY='test'):
    old=b.OUT
    b.OUT=b.Path(t)
    b.LOG=b.OUT/'baseline.jsonl'
    shutil.copy(old/'run-1797842183415740900.jsonl',b.LOG)
    for p in old.glob('*.py'):shutil.copy(p,b.OUT)
    calls=[]
    def fake(msgs):
        calls.append(msgs[1]['content'])
        if len(calls)==4:raise TimeoutError()
        return b.agent.offline(msgs[1]['content']),dict(prompt_tokens=10,completion_tokens=2)
    with patch.object(b.agent,'api',fake),contextlib.redirect_stdout(io.StringIO()):
        b.main()
        assert len(b.report())==4
        b.main()
        b.main()
        assert len(b.report())==50 and len(calls)==50
        assert b.agent.questions['Q50'] not in calls
    print((b.OUT/'summary.txt').read_text(encoding='utf-8-sig'))
