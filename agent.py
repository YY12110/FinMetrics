import os,json,time,re,sys,urllib.request
from engine import execute,labels
from prepare import DATA,CACHE
folder=DATA/'首批50题_内部'
questions=dict(re.findall(r'\*\*(Q\d+) .*?\*\*\s*([^\n]+)',(folder/'测评题.md').read_text(encoding='utf-8-sig')))
prompt="""你是金融计量工具规划器。仅输出一行命令，无代码块。数据为2014—2024年合并年报，以证券代码和日期为键。
raw 表名 查原表；filter 表名 筛选；match 前表 后表。表名只用资产负债表、利润表、现金流量表。
以下命令无参数：join 三表匹配，balanced 连续11年，years 首尾年，rdperiod 研发费用分期。
groups 年份 比较盈亏组杠杆。其余命令加一个字段：
quality 缺失零负；stats 描述统计；winsor 缩尾；rolling 三年平均；diff 同比差；corr 与ROA相关；ols 简单回归；size 控制Size；fe 控制Size和代码固定效应。回归因变量均为ROA。
M货币资金 S营业收入 P净利润 R研发费用 C经营现金流净额 Lev资产负债率 Cash现金持有率 CFO经营现金流比率 Margin销售净利率 RD研发费用率 Growth收入增长率 Size总资产对数 ROA净利润除以平均资产。"""
def offline(q):
    ts=re.findall('资产负债表|利润表|现金流量表',q)
    if ts:return ' '.join([('match' if len(ts)==2 else 'raw' if '原始' in q else 'filter'),*ts])
    for word,op in [('内连接','join'),('全部11年','balanced'),('首尾','years'),('非缺失','rdperiod')]:
        if word in q:return op
    if '盈利与亏损' in q:return 'groups '+re.search('20[0-9]{2}',q)[0]
    fields={'负债合计':'Lev','货币资金/':'Cash','经营现金流净额/':'CFO','净利润/营业':'Margin','研发费用/':'RD','平均总资产':'ROA','上一年':'Growth','自然对数':'Size','资产负债率':'Lev','现金持有率':'Cash','经营现金流比率':'CFO','货币资金':'M','营业收入':'S','净利润':'P','研发费用':'R','经营活动':'C','Lev':'Lev','Cash':'Cash','CFO':'CFO'}
    ops={'缺失':'quality','中位数':'stats','缩尾':'winsor','移动平均':'rolling','同比差值':'diff','相关':'corr','固定效应':'fe','控制Size':'size','简单OLS':'ols'}
    def pick(mapping):
        for k,v in mapping.items():
            if k in q:return v
        raise ValueError('规则未覆盖')
    return pick(ops)+' '+pick(fields)
def api(messages):
    url=os.environ['FIN_ENDPOINT']
    if not url.startswith('https://'):raise ValueError('需要HTTPS')
    payload=dict(model=os.environ['FIN_MODEL'],messages=messages,temperature=0)
    if url=='https://api.deepseek.com/chat/completions':
        payload.update(thinking={'type':'disabled'},max_tokens=128)
    body=json.dumps(payload).encode()
    req=urllib.request.Request(url,body,{'Content-Type':'application/json','Authorization':'Bearer '+os.environ['FIN_KEY']})
    with urllib.request.urlopen(req,timeout=60) as response:
        r=json.load(response)
    return r['choices'][0]['message']['content'].strip(),r.get('usage')
def run(key,q,online,log):
    msgs=[dict(role='system',content=prompt),dict(role='user',content=q)]
    for attempt in range(3 if online else 1):
        start=time.monotonic()
        record=dict(id=key,mode='api' if online else 'rules',model=os.getenv('FIN_MODEL') if online else None,messages=msgs,attempt=attempt+1)
        try:
            plan,usage=api(msgs) if online else (offline(q),None)
            record.update(plan=plan,usage=usage)
            try:
                result=execute(plan)
                json.dumps(result,allow_nan=False)
                record['answer']=result
                return result
            except (KeyError,ValueError,TypeError) as e:
                record['error']=str(e)
                msgs=msgs+[dict(role='assistant',content=plan),dict(role='user',content='参数或结果无效，请重新选择合法命令。')]
        except Exception as e:
            record['error']=str(e)
            raise
        finally:
            record['seconds']=time.monotonic()-start
            print(json.dumps(record,ensure_ascii=False),file=log,flush=True)
    raise ValueError('无法获得有效计划')
if __name__=='__main__':
    online='--api' in sys.argv
    key=sys.argv[1] if len(sys.argv)>1 else 'Q50'
    path=CACHE/f'run-{time.time_ns()}.jsonl'
    print(path)
    with path.open('x',encoding='utf8') as log:
        for i in (questions if key=='all' else [key]):
            print(i,run(i,questions[i],online,log))

