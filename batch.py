"""V0.1 online benchmark. Never feed grading information into the planner."""
import csv,getpass,json,math,os,re,sys,hashlib
from pathlib import Path
from urllib.error import HTTPError
import agent
from run_ds import estimate
from prepare import CACHE,ROOT

OUT=CACHE/'v01'
LOG=OUT/'baseline.jsonl'
MODEL='deepseek-flash'
def rows():
    return [json.loads(s) for s in LOG.read_text(encoding='utf8').splitlines() if s.strip()]
def grade(a,ref):
    def good(x,t):
        if isinstance(x,float):return math.isclose(x,float(t),rel_tol=1e-6,abs_tol=1e-6)
        return str(x)==t
    return [k for k,t in ref.items() if k not in a or not good(a[k],t)]
def report():
    refs=dict(re.findall(r'(Q\d+)\s+([^\n]+)',(agent.folder/'参考答案.md').read_text(encoding='utf8')))
    if len(refs)!=50 or refs.keys()!=agent.questions.keys():raise ValueError('题库版本不匹配')
    history=rows()
    done=set()
    correct=0
    data=[]
    for i,v in refs.items():
        ref=dict(p.split('=') for p in v.split('，'))
        runs=[r for r in history if r['id']==i]
        if any(r['mode']!='api' or r['model']!=MODEL or r['messages'][1]['content']!=agent.questions[i] for r in runs):
            raise ValueError('日志来源或题干不匹配')
        last=runs[-1] if runs else {}
        answer=last.get('answer',{})
        final='answer' in last or (last.get('attempt')==3 and 'plan' in last)
        if final:done.add(i)
        wrong=grade(answer,ref)
        ok=final and not wrong and answer.keys()==ref.keys()
        correct+=int(ok)
        usage=[r['usage'] for r in runs if estimate(r.get('usage')) is not None]
        cost=[estimate(u) for u in usage]
        state=('通过' if ok else '需复核') if final else ('中断' if runs else '待跑')
        data.append([i,state,len(runs),json.dumps([r.get('plan') for r in runs],ensure_ascii=False),json.dumps(answer,ensure_ascii=False),v,','.join(wrong) if final else '',round(60*(1-len(wrong)/len(ref)),3) if final else '',sum(u['prompt_tokens'] for u in usage),sum(u['completion_tokens'] for u in usage),round(sum(r['seconds'] for r in runs),3),round(sum(c[0] for c in cost),9),round(sum(c[1] for c in cost),9),len(runs)-len(usage)])
    with (OUT/'scores.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow('题号 状态 尝试次数 计划序列 实际结果 参考结果 未通过字段 结果分满分60 输入Token 输出Token 耗时秒 估算下限元 估算上限元 缺用量次数'.split())
        w.writerows(data)
    summary=f'已完成 {len(done)}/50，结果全对 {correct} 题，待复核 {len(done)-correct} 题。'
    summary+=f"\n累计输入 {sum(r[8] for r in data)}，输出 {sum(r[9] for r in data)} tokens，估算 {sum(r[11] for r in data):.8f} 至 {sum(r[12] for r in data):.8f} 元。缺少用量的尝试 {sum(r[13] for r in data)} 次，未计费。"
    (OUT/'summary.txt').write_text(summary+'\n仅核验结果。口径20分和代码方法20分须另评。',encoding='utf-8-sig')
    print(summary,flush=True)
    return done

def main():
    if '--report' in sys.argv:return report()
    for p in OUT.glob('*.py'):
        if p.read_bytes()!=(ROOT/p.name).read_bytes():raise SystemExit('当前代码与基线不同，停止混跑')
    done=report()
    if len(done)==50:return
    key=os.getenv('DEEPSEEK_API_KEY','').strip()
    if not key:
        if not sys.stdin.isatty():raise SystemExit('请用本地终端运行')
        key=getpass.getpass('DeepSeek API Key（隐藏输入，回车启动剩余题目） ').strip()
    if not key or not key.isascii() or any(c.isspace() for c in key):raise SystemExit('密钥格式错误')
    os.environ.update(FIN_KEY=key,FIN_MODEL=MODEL,FIN_ENDPOINT='https://api.deepseek.com/chat/completions')
    try:
        with LOG.open('a',encoding='utf8') as log:
            for i,q in agent.questions.items():
                if i in done:continue
                print(i,flush=True)
                try:agent.run(i,q,True,log)
                except ValueError:
                    if rows()[-1].get('attempt')!=3 or 'plan' not in rows()[-1]:raise
                report()
    except HTTPError as e:print('HTTP',e.code,'请检查权限、余额或限流后重启')
    except (OSError,KeyboardInterrupt):print('已中断，请关闭打开的成绩表并重新启动')
    finally:
        os.environ.pop('FIN_KEY',None)
        report()
if __name__=='__main__':main()
