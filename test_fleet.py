import unittest
from fractions import Fraction
from itertools import product, combinations, permutations
from pathlib import Path
import gzip
import json
from codec import cut, decode, twins, design
from fleet import run, workload, encode, forecast, HOME, WINDOW, I, infer, observe
from robotarium.analyze import analyze


class Theory(unittest.TestCase):
    def test_all_small_multigraphs(self):
        pairs = list(product(range(2),repeat=2))
        for counts in product(range(4),repeat=4):
            edges = [e for e,c in zip(pairs,counts) for _ in range(c)]
            # Independent minimum support over binary differences.
            lam = min(sum(x[i]!=x[j+2] for i,j in edges)
                      for x in product(range(2),repeat=4) if x[0]==0 and any(x))
            self.assertEqual(cut(2,2,edges)[0],lam)
            for s in range(3):
                if lam<=2*s:
                    a,b,y = twins(2,2,edges)
                    self.assertNotEqual(a,b)
                    for x in (a,b):
                        self.assertLessEqual(sum(v!=x[i]-x[2+j] for (i,j),v in zip(edges,y)),s)
                    self.assertEqual(decode(2,2,[(i,j,0) for i,j in edges],s)['status'],'insufficient')
                else:
                    for bad in combinations(range(len(edges)),s):
                        rows = [(i,j,2*i-3*j+(-19 if k in bad else 0)) for k,(i,j) in enumerate(edges)]
                        d = decode(2,2,rows,s)
                        self.assertEqual((d['robot'],d['route'],d['bad']),([0,2],[0,-3],list(bad)))

    def test_bounds_and_rejection(self):
        h = Fraction(1,7)
        d = decode(1,1,[(0,0,v) for v in (2,2+h,100)],1,h)
        self.assertEqual(d['route_bounds'],[(2,2+h)])
        self.assertEqual(d['bad'],[2])
        self.assertEqual(decode(1,1,[(0,0,i) for i in range(3)],1)['status'],'reject')
        d = decode(1,1,[(0,0,v) for v in (0,2,4)],1,1)
        self.assertEqual(d['route_bounds'],[(1,3)])
        self.assertEqual(d['bad'],[])
        with self.assertRaises(ValueError):
            decode(1,1,[(0,0,float('nan'))])

    def test_cost_and_feasibility(self):
        self.assertIsNone(design(3,3,[[tuple(enumerate(HOME))]]*9,lambda _:0))
        seen=set()
        for seed in range(1,101):
            w=workload(seed)
            if w['forbidden'] in seen:
                continue
            seen.add(w['forbidden'])
            b=[[0]*3 for i in I]
            seq=encode(w,HOME,b)
            def score(q):
                return sum(forecast(w,a,c,b) for a,c in zip([HOME]+list(q),q))
            def lam(q):
                return cut(3,3,[e for p in q for e in enumerate(p)])[0]
            good=[q for q in product(w['menu'],repeat=4) if lam(q)>=3]
            self.assertEqual(len(good),36)
            self.assertEqual(lam(w['menu']),4)
            self.assertIn(tuple(seq),good)
            self.assertEqual(score(seq),min(map(score,good)))
        self.assertEqual(len(seen),6)

    def test_indistinguishable(self):
        a,b=[run(2,s,'passive') for s in ('robot-first','route-first')]
        self.assertEqual([observe(r['jobs']) for r in a['rounds']],
                         [observe(r['jobs']) for r in b['rounds']])
        self.assertNotEqual(a['rounds'][0]['truth'],b['rounds'][0]['truth'])

    def test_drift(self):
        for t in range(1,10):
            h=min(.1*t,.8)
            self.assertLessEqual(abs(h-min(.1*(t-1),.8)),.10000001)
            if t<=4:
                self.assertLessEqual(h/2,.2)
        # Two crosses in round 5 can still be split with one error per world.
        self.assertEqual(sum(x!=y for x,y in zip([.5,0],[.5,.5])),1)
        self.assertEqual(sum(x!=y for x,y in zip([0,.5],[.5,.5])),1)


class Evidence(unittest.TestCase):
    def test_ledgers(self):
        layouts = {}
        total=0
        for name in ('traces','additional'):
            with gzip.open('results/'+name+'.jsonl.gz') as f:
                for data in map(json.loads,f):
                    total+=1
                    w=data['layout']
                    self.assertEqual(w,layouts.setdefault(w['seed'],w))
                    prev=HOME
                    for r in data['rounds']:
                        p=r['assignment']
                        self.assertIn(p,w['menu'])
                        jobs=r['jobs']
                        self.assertEqual([z['j'] for z in jobs],p)
                        self.assertEqual(r['duration'],max(z['elapsed'] for z in jobs))
                        self.assertAlmostEqual(r['cost'],r['duration']+sum(z['elapsed']+z['penalty'] for z in jobs))
                        for z in jobs:
                            i,j=z['i'],z['j']
                            self.assertEqual(z['setup'],.34*(prev[i]!=j))
                            self.assertEqual(z['noise'],w['shocks'][r['t']][j])
                            self.assertEqual(z['penalty'],8*(z['elapsed']>11.5))
                            self.assertAlmostEqual(z['elapsed'],sum(z[k] for k in ('travel','queue','work','setup','noise','effect')))
                            self.assertAlmostEqual(z['record'],z['elapsed']+z['corruption'])
                        prev=p
        self.assertEqual((len(layouts),total),(40,2640))

    def test_local_logs(self):
        for mode in ('baseline','robot_hold','route_hold'):
            d=analyze('robotarium/local_'+mode+'.log','local-kinematics',5)
            self.assertEqual(d['hold_removed']['status'],'ok')
            self.assertEqual(d['raw']['cut'],6)
            self.assertEqual(sum(a['imposed_ticks'] for a in d['records']),270*(mode!='baseline'))
            if mode=='robot_hold':
                self.assertLess(d['raw']['robot_bounds'][1][1],-25)
            if mode=='route_hold':
                self.assertGreater(d['raw']['route_bounds'][0][0],165)


if __name__=='__main__':
    unittest.main()
