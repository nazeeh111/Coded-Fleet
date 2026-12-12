"""Fresh paired timing study, with a separate fixed-trace diagnostic veto."""
from collections import defaultdict
from statistics import mean
import random
from benchmark import episode, save
from fleet import observe, run


def recent_label(label, history):
    """Keep a call only with recent, consistent evidence against its paired twin."""
    if label == '?':
        return label
    target = int(label[1:])
    informative = [(i, j, y) for batch in history[-2:] for i,j,y in batch
                   if (i == target) != (j == target)]
    matches = [((i if label[0]=='R' else j)==target) == (y>1.5)
               for i,j,y in informative]
    return label if matches and all(matches) else '?'


def measure(data, observer, guarded=False):
    w, rows = data['layout'], data['rounds']
    history, seen = [], []
    for row in rows:
        history.append(observe(row['jobs']))
        label = row['diagnosis']['label']
        seen.append(dict(row, readout={'label':recent_label(label,history) if guarded else label}))
    switch = w['switch_round']
    events = [episode(group,'readout') for group in (seen[:switch],seen[switch:])]
    wrong = [r for r in seen if r['readout']['label'] not in ('?',r['truth'])]
    return dict(seed=w['seed'],scenario=data['scenario'],observer=observer,
                switch=switch,phase=w['error_phase'],resolved=sum(e[0] for e in events),
                seconds=mean(e[2] for e in events),wrong=len(wrong),
                outside=sum(not switch<=r['t']<switch+4 for r in wrong),
                silent=sum(r['readout']['label']=='?' for r in seen),
                cost=sum(r['cost'] for r in rows))


def study():
    for index in range(48):
        timing = 8+index%8,index//8
        for scenario in ('route-first','robot-first'):
            data = run(2000+index,scenario,'coded',timing=timing)
            yield measure(data,'coded')
            yield measure(data,'recent',True)
            for order in ('0123','0321'):
                data = run(2000+index,scenario,'periodic',order=tuple(map(int,order)),timing=timing)
                yield measure(data,order)


def main():
    rows = list(study())
    save('timing.csv',rows)
    rng = random.Random(722)
    groups = defaultdict(list)
    for r in rows:
        groups[r['observer']].append(r)
    out = []
    for name,group in groups.items():
        delta = [a['cost']-b['cost'] for a,b in zip(groups['coded'],group)]
        paired = [mean(delta[i:i+2]) for i in range(0,len(delta),2)]
        values = sorted(mean(rng.choices(paired,k=48)) for _ in range(2000))
        result = dict(observer=name,episodes=2*len(group),decisions=24*len(group),
                      **{k:sum(r[k] for r in group) for k in ('resolved','wrong','outside','silent')},
                      seconds=mean(r['seconds'] for r in group),cost=mean(r['cost'] for r in group),
                      coded_minus=mean(paired),low=values[49],high=values[1949])
        print(result)
        out.append(result)
    save('timing_summary.csv',out)


if __name__=='__main__':
    main()
