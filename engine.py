import json,re
import numpy as np
import pandas as pd
from prepare import CACHE,SCHEMA,version
meta=json.loads((CACHE/'meta.json').read_text(encoding='utf8'))
if meta['version']!=version(): raise RuntimeError('原始文件已改变，请重跑 prepare.py')
tables={k:pd.read_csv(CACHE/(k+'.csv'),dtype={'Stkcd':str}).set_index(['Stkcd','Accper'],verify_integrity=True) for k in SCHEMA}
d=pd.concat(list(tables.values()),axis=1,join='inner').sort_index()
g=d.index.get_level_values(0)
y=pd.Series(d.index.get_level_values(1).str[:4].astype(int),index=d.index)
def lag(x,n=1):
    return x.groupby(g).shift(n).where(y.groupby(g).diff(n)==n)
a=d.A.where(d.A>0)
s=d.S.where(d.S>0)
d=d.assign(Lev=d.L/a,Cash=d.M/a,CFO=d.C/a,Margin=d.P/s,RD=d.R.where(y>=2018)/s,
           ROA=d.P/((a+lag(a))/2),Growth=d.S/lag(s)-1,Size=np.log(a))
def regression(x,mode):
    b=d[['ROA',x]+([] if mode=='ols' else ['Size'])].dropna()
    if mode=='fe':
        b=b-b.groupby(level=0).transform('mean')
    else: b['intercept']=1.
    X=b.iloc[:,1:].to_numpy()
    Y=b.ROA.to_numpy()
    Q,T=np.linalg.qr(X)
    if np.linalg.matrix_rank(T)<X.shape[1]: raise ValueError('秩不足')
    beta=np.linalg.solve(T,Q.T@Y)
    err=Y-X@beta
    return [len(Y),beta[0],err@err]
labels={'raw':'行数 最早 最晚','filter':'行数 代码数 重复','match':'共同 仅前 仅后','join':'行数 代码数','balanced':'代码数 行数','years':'首年 末年 净增','quality':'缺失 零值 负值','rdperiod':'前期 后期','stats':'N 均值 中位数','winsor':'P01 P99 均值','groups':'盈利 亏损','rolling':'窗口 全期 末年','diff':'N 均值 上升','corr':'N 相关','ols':'N 系数 RSS','size':'N 系数 RSS','fe':'N 系数 RSS'}
def compute(op,*args):
    if op in ('raw','filter'):
        t,=args
        r=meta['tables'][t]
        return r[:3] if op=='raw' else r[3:]
    if op=='match':
        t,u=args
        i,j=set(tables[t].index),set(tables[u].index)
        return [len(i&j),len(i-j),len(j-i)]
    if op=='join':return [len(d),g.nunique()]
    if op=='balanced':
        n=sum(g.value_counts()==11)
        return [n,n*11]
    if op=='years':
        n,m=sum(y==2014),sum(y==2024)
        return [n,m,m-n]
    if op=='rdperiod':return [d.R[y<2018].count(),d.R[y>=2018].count()]
    arg,=args
    if op=='groups':return [d.Lev[(y==int(arg))&h].mean() for h in [d.P>0,d.P<0]]
    x=d[arg]
    if op=='quality':return [x.isna().sum(),sum(x==0),sum(x<0)]
    if op=='stats':return [x.count(),x.mean(),x.median()]
    if op=='winsor':
        l,h=np.nanpercentile(x,[1,99])
        return [l,h,x.clip(l,h).mean()]
    if op=='rolling':
        w=(x+lag(x)+lag(x,2))/3
        return [w.count(),w.mean(),w[y==2024].mean()]
    if op=='diff':
        w=x-lag(x)
        return [w.count(),w.mean(),sum(w>0)]
    if op=='corr':return [(x.notna()&d.ROA.notna()).sum(),x.corr(d.ROA)]
    if op in ('ols','size','fe'):return regression(arg,op)
    raise ValueError(op)
def execute(plan):
    op,*args=plan.split()
    vals=compute(op,*args)
    return dict(zip(labels[op].split(),[v.item() if isinstance(v,np.generic) else v for v in vals],strict=True))

