from pathlib import Path
import argparse,os,getpass,time,json,sys
from urllib.error import HTTPError
import agent
from prepare import CACHE

def estimate(u):
    if not u or not {'prompt_tokens','completion_tokens'} <= u.keys():
        return None
    p,c=u['prompt_tokens'],u['completion_tokens']
    low=u.get('prompt_cache_hit_tokens',0)
    high=u.get('prompt_cache_hit_tokens',p)
    return ((p-.98*high+4*c)/1e6,(2*p-1.96*low+8*c)/1e6)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('task',nargs='?',default='Q50',choices=[*agent.questions,'all'])
    task=parser.parse_args().task
    key=os.getenv('DEEPSEEK_API_KEY','').strip()
    if not key:
        if not sys.stdin.isatty():sys.exit('请在本机终端交互输入密钥')
        key=getpass.getpass('DeepSeek API Key（输入隐藏，仅本次有效）: ').strip()
    if not key or not key.isascii() or any(c.isspace() for c in key):sys.exit('密钥为空或格式错误')
    os.environ.update(FIN_KEY=key,FIN_MODEL='deepseek-flash',FIN_ENDPOINT='https://api.deepseek.com/chat/completions')
    path=CACHE/f'run-{time.time_ns()}.jsonl'
    print(path)
    try:
        with path.open('x',encoding='utf8') as log:
            for i in (agent.questions if task=='all' else [task]):
                try:print(i,agent.run(i,agent.questions[i],True,log))
                except ValueError:print(i,'工具规划失败，详见日志')
    except HTTPError as e:
        sys.exit(f'HTTP {e.code} '+{401:'请核对密钥',402:'请检查余额',429:'请求过于频繁'}.get(e.code,'请检查接口状态'))
    finally:
        os.environ.pop('FIN_KEY',None)
        rows=[json.loads(x) for x in path.read_text(encoding='utf8').splitlines()]
        uses=[r['usage'] for r in rows if estimate(r.get('usage')) is not None]
        if uses:
            lo,hi=map(sum,zip(*(estimate(u) for u in uses)))
            print('输入/输出 tokens',sum(u['prompt_tokens'] for u in uses),sum(u['completion_tokens'] for u in uses),f'估算 {lo:.8f}–{hi:.8f} 元')
        if len(uses)!=len(rows):print('未返回用量的请求未计入估算')
if __name__=='__main__':main()
