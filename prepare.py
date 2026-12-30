from pathlib import Path
import zipfile,json
import pandas as pd
ROOT=Path(__file__).resolve().parent
DATA=ROOT.parent/'结课作业'
CACHE=ROOT/'private'
SCHEMA={'资产负债表':{'A001000000':'A','A002000000':'L','A001101000':'M'},
'利润表':{'B001101000':'S','B002000000':'P','B001216000':'R'},
'现金流量表':{'C001000000':'C'}}
def files():
    result={}
    for name in SCHEMA:
        f,=DATA.glob(name+'*.zip')
        result[name]=f
    return result
def version():
    return {f.name:[f.stat().st_size,f.stat().st_mtime_ns] for f in files().values()}
if __name__=='__main__':
    CACHE.mkdir(exist_ok=True)
    meta={'version':version(),'tables':{}}
    for name,f in files().items():
        fields=SCHEMA[name]
        with zipfile.ZipFile(f) as z:
            csv,=[n for n in z.namelist() if n.endswith('.csv')]
            t=pd.read_csv(z.open(csv),dtype={'Stkcd':str},usecols=['Stkcd','Accper','Typrep',*fields])
        b=t[t.Accper.isin([f'{i}-12-31' for i in range(2014,2025)]) & (t.Typrep=='A')].copy()
        k=['Stkcd','Accper']
        meta['tables'][name]=[len(t),t.Accper.min(),t.Accper.max(),len(b),b.Stkcd.nunique(),int(b.duplicated(k).sum())]
        if b.duplicated(k).any() or b[k].isna().any().any(): raise ValueError(name)
        b[k+list(fields)].rename(columns=fields).to_csv(CACHE/(name+'.csv'),index=False)
    (CACHE/'meta.json').write_text(json.dumps(meta,ensure_ascii=False),encoding='utf8')
    print(meta['tables'])
