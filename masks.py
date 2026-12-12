"""Same executed trajectories. Keep twelve whole batches in every run."""
import gzip
import json
from statistics import mean
from fleet import infer, observe, WINDOW
from benchmark import episode, save, OUT


def check(data,phase):
    obs=[]
    rows=[]
    for r in data['rounds']:
        keep = (r['t']-phase)%8<4
        obs.append(observe(r['jobs']) if keep else [])
        d,_=infer(obs[-WINDOW:])
        rows.append(dict(r,observer=d))
    assert sum(map(len,obs))==36
    events=[episode(rows[k:k+12],'observer') for k in (0,12)]
    return dict(phase=phase,seed=data['layout']['seed'],scenario=data['scenario'],
                eligible=sum(r['observer']['cut']>=3 for r in rows),
                correct=sum(r['observer']['label']==r['truth'] for r in rows),
                wrong=sum(r['observer']['label'] not in (r['truth'],'?') for r in rows),
                resolved=sum(x[0] for x in events))


if __name__=='__main__':
    with gzip.open(OUT/'traces.jsonl.gz') as f:
        rows=[check(d,p) for d in map(json.loads,f) if d['policy']=='coded'
              and 'first' in d['scenario'] for p in range(8)]
    save('masks.csv',rows)
    for p in range(8):
        print(p,{k:sum(r[k] for r in rows if r['phase']==p) for k in
                 ('eligible','correct','wrong','resolved')})
