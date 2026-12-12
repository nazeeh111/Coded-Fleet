import csv
from pathlib import Path
import unittest

from fleet import run, observe
from validation import recent_label, measure


class TimingTests(unittest.TestCase):
    def test_veto(self):
        self.assertEqual(recent_label('R0',[[(0,0,3.6)]]),'?')
        cross=[(0,1,3.65),(1,0,.02),(2,2,.04)]
        self.assertEqual(recent_label('R0',[cross]),'R0')
        self.assertEqual(recent_label('T0',[cross]),'?')
        self.assertEqual(recent_label('R0',[cross,[],[]]),'?')
        self.assertEqual(recent_label('?',[cross]),'?')

    def test_phases(self):
        data=run(2002,'robot-first','coded',timing=(10,0))
        rows=data['rounds']
        self.assertTrue(rows[9]['truth'].startswith('R'))
        self.assertTrue(rows[10]['truth'].startswith('T'))
        for r in rows:
            self.assertEqual(sum(bool(z['corruption']) for z in r['jobs']),r['t']%6==0)
        with self.assertRaises(ValueError):
            run(1,'route-first','coded',timing=(24,0))

    def test_paired_table(self):
        with Path('results/timing.csv').open() as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),384)
        self.assertEqual(len({(r['switch'],r['phase']) for r in rows}),48)
        for i in range(0,len(rows),4):
            a,b,c,d=rows[i:i+4]
            self.assertEqual(a['cost'],b['cost'])
            self.assertEqual([r['observer'] for r in (a,b,c,d)],['coded','recent','0123','0321'])
            self.assertEqual(len({(r['seed'],r['scenario']) for r in (a,b,c,d)}),1)
        for row in (a,b,c,d):
            args = {} if row['observer'] in ('coded','recent') else {'order':tuple(map(int,row['observer']))}
            data=run(int(row['seed']),row['scenario'],'periodic' if args else 'coded',
                     timing=(int(row['switch']),int(row['phase'])),**args)
            rebuilt=measure(data,row['observer'],row['observer']=='recent')
            self.assertEqual({k:str(v) for k,v in rebuilt.items()},row)
