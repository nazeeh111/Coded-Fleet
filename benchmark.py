"""Matched evaluation, including records for reproducing every charge."""
import csv
import gzip
import json
import random
from pathlib import Path
from statistics import mean
from fleet import run, POLICIES, WINDOW, infer, observe

OUT = Path('results')


def episode(rounds, key, given=False):
    elapsed, streak = 0.,0
    if given:
        return True,0,0.
    for t,r in enumerate(rounds,1):
        elapsed += r['duration']
        streak = streak+1 if r[key]['label']==r['truth'] else 0
        if streak == 2:
            return True,t,elapsed
    return False,len(rounds),elapsed


def summary(data, key='diagnosis'):
    rows = data['rounds']
    jobs = [z for r in rows for z in r['jobs']]
    failures = sum(z['failed'] for z in jobs)
    time = sum(r['duration'] for r in rows)
    event = [episode(rows[k:k+12],key,data['policy']=='oracle') for k in (0,12)]
    labels = [r[key]['label'] for r in rows]
    wrong = sum(l not in ('?',r['truth']) for l,r in zip(labels,rows))
    return dict(seed=data['layout']['seed'],scenario=data['scenario'],
                policy=data['policy'] if key=='diagnosis' else 'masked',
                resolved=mean(int(x[0]) for x in event), rounds=mean(x[1] for x in event),
                seconds=mean(x[2] for x in event),wrong=wrong/len(rows),
                abstain=labels.count('?')/len(rows),
                reject=mean(r[key]['status']=='reject' for r in rows),
                jobs_min=(len(jobs)-failures)*60/time,failures=failures,
                worst=max(z['elapsed'] for z in jobs),wall=time,
                detour=sum(z['detour'] for z in jobs),interrupt=sum(z['setup'] for z in jobs),
                congestion=sum(z['queue'] for z in jobs),fee=sum(z['penalty'] for z in jobs),
                cost=sum(r['cost'] for r in rows),immediate=sum(r['immediate'] for r in rows),
                information=sum(r['information'] for r in rows))


def checks(data):
    hist, naive = [],[]
    valid = detected = ignored_queue = available = identified = wrong_id = 0
    for r in data['rounds']:
        obs = observe(r['jobs'])
        hist.append(r['jobs'])
        naive.append([(i,j,y+z['queue']) for (i,j,y),z in zip(obs,r['jobs'])])
        d = r['diagnosis']
        possible = [z for batch in hist[-WINDOW:] for z in batch]
        valid += d['cut']>=3
        detected += d['status']=='reject'
        ignored_queue += infer(naive[-WINDOW:])[0]['status']=='reject'
        available += sum(z['corruption']!=0 for z in possible)
        identified += sum(possible[h]['corruption']!=0 for h in d['bad'])
        wrong_id += sum(possible[h]['corruption']==0 for h in d['bad'])
    return dict(seed=data['layout']['seed'],scenario=data['scenario'],valid=valid,
                rejected=detected,naive_rejected=ignored_queue,exposures=available,
                identified=identified,wrong_id=wrong_id)


def save(name,rows):
    with (OUT/name).open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def build(seeds):
    metrics, controls, examples = [],[],[]
    OUT.mkdir(exist_ok=True)
    with gzip.GzipFile(OUT/'traces.jsonl.gz','wb',mtime=0) as f:
        for seed in seeds:
            for scenario in ('robot-first','route-first','interaction','clean'):
                for policy in POLICIES if 'first' in scenario else ['coded']:
                    data = run(seed,scenario,policy)
                    f.write((json.dumps(data,separators=(',',':'))+'\n').encode())
                    if 'first' in scenario:
                        metrics.append(summary(data))
                        if policy=='coded':
                            metrics.append(summary(data,'masked'))
                    else:
                        controls.append(checks(data))
                    if seed==seeds[0] and scenario in ('robot-first','interaction'):
                        examples.append(data)
    save('runs.csv',metrics)
    save('controls.csv',controls)
    (OUT/'sample.json').write_text(json.dumps(examples,separators=(',',':')))
    table = []
    for policy in (*POLICIES,'masked'):
        group = [r for r in metrics if r['policy']==policy]
        row = dict(policy=policy)
        for key in list(group[0])[3:]:
            row[key] = round(mean(x[key] for x in group),5)
        row['maximum'] = max(x['worst'] for x in group)
        table.append(row)
    save('means.csv',table)
    rng = random.Random(172)
    intervals = []
    for policy in (*POLICIES,'masked',None):
        if policy=='coded':
            continue
        for k in (['immediate','information'] if policy is None else ['cost','jobs_min','resolved','seconds','wrong','abstain','worst']):
            def series(p):
                return [mean(r[k] for r in metrics if r['seed']==s and r['policy']==p) for s in seeds]
            diff = [a-b for a,b in zip(series('coded'),series(policy) if policy else [0]*len(seeds))]
            bs = sorted(sum(rng.choices(diff,k=len(diff)))/len(diff) for _ in range(2000))
            intervals.append(dict(reference=policy or 'zero',metric=k,delta=mean(diff),
                                  low=bs[49],high=bs[1949]))
    save('paired.csv',intervals)


if __name__=='__main__':
    build(range(1000,1040))
