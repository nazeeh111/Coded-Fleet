"""Offline parser. Keep external run identity separate from printed mode."""
import argparse
from pathlib import Path
import sys
import json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from codec import decode


def analyze(path,source,radius):
    rows = []
    for line in Path(path).read_text().splitlines():
        if not line.startswith('CF '):
            continue
        _,mode,*fields = line.split()
        batch,i,j,elapsed,hold,duration,abort = map(int,fields)
        if (batch,i)!=divmod(len(rows),3) or j!=(i+batch)%3 or abort or elapsed<0:
            raise ValueError('incomplete, duplicate or aborted run')
        if mode not in ('baseline','robot_hold','route_hold') or (rows and rows[-1]['mode']!=mode):
            raise ValueError('invalid condition')
        expected = 45*int((mode=='robot_hold' and i==0) or (mode=='route_hold' and j==0))
        if hold!=expected or not hold<=elapsed<duration:
            raise ValueError('invalid timing ledger')
        rows.append(dict(mode=mode,batch=batch,i=i,j=j,total_ticks=elapsed,
                         imposed_ticks=hold,batch_ticks=duration))
    if len(rows)!=18:
        raise ValueError('expected 18 successful jobs')
    def fit(adjust):
        return decode(3,3,[(r['i'],r['j'],r['total_ticks']-adjust*r['imposed_ticks'])
                           for r in rows],1,radius)
    return dict(source=source,records=rows,raw=fit(0),hold_removed=fit(1))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('log')
    p.add_argument('--source',required=True,choices=['local-kinematics','official-simulator','hardware'])
    p.add_argument('--radius',type=int,required=True,help='independent calibration bound in ticks')
    args=p.parse_args()
    print(json.dumps(analyze(args.log,args.source,args.radius),indent=2))
