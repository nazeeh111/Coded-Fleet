"""Post-review contrasts. Same held-out seeds, exploratory only."""
import gzip
import itertools
import json
from statistics import mean
from benchmark import OUT, save, summary
from fleet import run, WINDOW, infer, observe


def audit(data):
    unique, flagged, covered = set(),set(),set()
    counts = dict(stable_wrong=0,jump_wrong=0,stable_labels=0,jump_labels=0)
    equal = []
    hist = []
    for t,r in enumerate(data['rounds']):
        hist.append(r)
        recent = hist[-WINDOW:]
        jobs = [(a['t'],z) for a in recent for z in a['jobs']]
        d = r['diagnosis']
        for k,(u,z) in enumerate(jobs):
            idx = (u,z['i'])
            if z['corruption']:
                unique.add(idx)
                if d['cut']>=3:
                    covered.add(idx)
            if k in d['bad']:
                flagged.add(idx)
        if 'first' in data['scenario'] and d['label']!='?':
            grp = 'jump_' if 12<=t<16 else 'stable_'
            counts[grp+'labels'] += 1
            counts[grp+'wrong'] += d['label']!=r['truth']
        # Retain exactly the same number of whole batches as the masked observer,
        # but allow inclusion of probe batches. Average over all such subsets.
        if 'first' in data['scenario']:
            k = sum(not a['probe'] for a in recent)
            obs = [observe(a['jobs']) for a in recent]
            values = []
            for subset in itertools.combinations(range(len(recent)),k):
                val = infer([b if i in subset else [] for i,b in enumerate(obs)])[0]
                values.append(val['label']==r['truth'])
            equal.append(mean(values))
    return dict(seed=data['layout']['seed'],scenario=data['scenario'],bad=len(unique),
                covered=len(covered),found=len(flagged & unique),false_ids=len(flagged-unique),
                equal_correct=mean(equal) if equal else 0,**counts)


def main():
    with gzip.open(OUT/'traces.jsonl.gz') as f:
        audits = [audit(d) for d in map(json.loads,f) if d['policy']=='coded']
    save('unique.csv',audits)
    rows = []
    with gzip.GzipFile(OUT/'additional.jsonl.gz','wb',mtime=0) as f:
        for seed in range(1000,1040):
            for scenario in ('robot-first','route-first'):
                for variant in ('blind','unconstrained',*itertools.permutations(range(4))):
                    if isinstance(variant,str):
                        data = run(seed,scenario,'coded',variant=variant)
                        tag = variant
                    else:
                        data = run(seed,scenario,'periodic',order=variant)
                        tag = ''.join(map(str,variant))
                    data['variant'] = tag
                    f.write((json.dumps(data,separators=(',',':'))+'\n').encode())
                    rows.append(dict(variant=tag,**summary(data)))
    save('variants.csv',rows)
    table = []
    for tag in sorted({r['variant'] for r in rows}):
        group = [r for r in rows if r['variant']==tag]
        table.append(dict(variant=tag,**{k:mean(r[k] for r in group)
                     for k in ('resolved','cost','seconds','jobs_min','wrong','abstain')}))
    save('orders.csv',table)


if __name__=='__main__':
    main()
