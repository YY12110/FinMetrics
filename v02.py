"""V0.2: validate proposed commands against explicit financial specifications."""
import re,json,sys,os,time,getpass
import agent
from urllib.error import HTTPError
from engine import execute
from prepare import CACHE,SCHEMA
out=CACHE/'v02'
out.mkdir(exist_ok=True)
aliases={'货币资金':'M','营业收入':'S','净利润':'P','研发费用':'R','经营活动现金流量净额':'C','现金持有率':'Cash','资产负债率':'Lev','研发费用率':'RD'}
ratios={'货币资金/总资产':'Cash','负债合计/总资产':'Lev','经营现金流净额/总资产':'CFO','研发费用/营业收入':'RD','净利润/营业收入':'Margin','净利润/期初期末平均总资产':'ROA','营业收入/上一年营业收入':'Growth'}
def checked(q,plan):
    steps=[s.strip() for s in re.split(r'[|;；\r\n]+',plan) if s.strip()]
    if not steps or len(steps)>5:raise ValueError('需要1至5个工具命令')
    if len(steps)==2 and steps[0].startswith('raw ') and steps[1]=='years' and '报表日期' in q:
        steps=steps[:1]
    trace=[]
    for i,step in enumerate(steps):
        op,*args=step.split()
        if op in ('quality','stats','winsor','diff','rolling','corr'):
            args=[aliases.get(a,a) for a in args if a not in SCHEMA]
        if op=='groups' and args and args[1:] in (['Lev'],['比较盈亏组杠杆']):args=args[:1]
        if op in ('join','years','balanced','rdperiod'):
            if args and args not in (['三表匹配'],['研发费用'],['研发费用率']):raise ValueError('该命令不带参数')
            args=[]
        if i==len(steps)-1:
            if '中位数' in q or '缩尾' in q:
                if op not in ('stats','winsor','rdperiod'):raise ValueError('需要统计工具')
                op='winsor' if '缩尾' in q else 'stats'
                for name,field in ratios.items():
                    if name in q.replace(' ','').replace('／','/'):args=[field]
            if '缺失、零值' in q and op!='quality':raise ValueError('缺失零负统计请使用 quality 字段代码')
            if '回归' in q or '核心解释变量' in q:
                if op not in ('ols','size','fe'):raise ValueError('必须选择回归工具')
                if '证券代码固定效应' in q:op='fe'
                elif '控制Size' in q:op='size'
                elif '简单OLS' in q:op='ols'
        cmd=' '.join([op,*args])
        ans=execute(cmd)
        json.dumps(ans,allow_nan=False)
        trace.append(dict(command=cmd,result=ans))
    return trace

import ssl
from urllib.error import URLError
from http.client import IncompleteRead

def request_plan(k,msgs):
    for delay in (2,4,8,16,None):
        try:
            return agent.api(msgs)
        except HTTPError as e:
            if e.code not in (408,429,500,502,503,504):
                raise
            reason=f'HTTP {e.code}'
        except (URLError,ConnectionError,TimeoutError,ssl.SSLError,IncompleteRead) as e:
            cause=getattr(e,'reason',e)
            if isinstance(cause,ssl.SSLCertVerificationError):
                raise SystemExit('证书验证失败，请检查网络和系统时间。进度已保留。') from None
            reason=type(cause).__name__
        with (out/'network.jsonl').open('a',encoding='utf8') as log:
            print(json.dumps(dict(id=k,time=time.time(),reason=reason,delay=delay)),file=log)
        if delay is None:
            raise SystemExit(f'{k} 连接仍失败，已暂停。网络恢复后双击原启动文件续跑。')
        print(f'{k} {reason}，{delay} 秒后自动重试',flush=True)
        time.sleep(delay)

def main(live=False):
    if live:
        key=os.getenv('DEEPSEEK_API_KEY') or getpass.getpass('DeepSeek API Key（隐藏输入） ').strip()
        if not key:raise SystemExit('未输入密钥')
        os.environ.update(FIN_ENDPOINT='https://api.deepseek.com/chat/completions',FIN_KEY=key,FIN_MODEL='deepseek-flash')
        path=out/'live.jsonl'
    else:
        path=out/'replay.jsonl'
        plans={}
        for line in (CACHE/'v01'/'baseline.jsonl').read_text(encoding='utf8').splitlines():
            r=json.loads(line)
            plans.setdefault(r['id'],r['plan'])
    done=set(); previous={}
    if live and path.exists():
        previous={r['id']:r for r in map(json.loads,path.read_text(encoding='utf8').splitlines())}
        done={k for k,r in previous.items() if 'answer' in r or r['attempt']>=3}
        print(f'已处理 {len(done)}/{len(agent.questions)} 题，跳过已处理题目。')
    with path.open('a' if live else 'w',encoding='utf8') as f:
        for k,q in agent.questions.items():
            if k in done:continue
            msgs=[dict(role='system',content=agent.prompt),dict(role='user',content=q)]
            prev=previous.get(k)
            if prev:
                msgs=prev['messages']+[dict(role='assistant',content=prev['plan']),dict(role='user',content='请修正命令，错误为 '+prev['error'])]
            for n in range(prev['attempt'] if prev else 0,3 if live else 1):
                start=time.monotonic()
                try:
                    plan,u=request_plan(k,msgs) if live else (plans[k],None)
                except HTTPError as exc:
                    if exc.code!=401:
                        raise SystemExit(f'HTTP {exc.code}，批测已暂停。')
                    raise SystemExit('401 认证失败。请重新启动，粘贴完整有效的 DeepSeek API Key。已完成题目保留。') from None
                row=dict(id=k,mode='api' if live else 'replay',model='deepseek-flash',messages=list(msgs),attempt=n+1,plan=plan,usage=u)
                try:
                    row['trace']=checked(q,plan)
                    row['answer']=row['trace'][-1]['result']
                except (ValueError,KeyError,TypeError) as e:
                    row['error']=str(e)
                    msgs.extend([dict(role='assistant',content=plan),dict(role='user',content='请修正命令，错误为 '+str(e))])
                row['seconds']=time.monotonic()-start
                print(json.dumps(row,ensure_ascii=False),file=f,flush=True)
                if 'answer' in row:break
            print(k,row.get('error','完成'))
    print(path)
if __name__=='__main__':main('--live' in sys.argv)
