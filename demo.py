"""Try any one corrupted timing. Run with --diagram to regenerate the README."""
import argparse
from pathlib import Path
from codec import decode


def example(index=5, value=100):
    if not 0<=index<9:
        raise ValueError("record index must be 0 through 8")
    records = [(i,j,2*i+3*j) for i in range(3) for j in range(3)]
    i,j,_ = records[index]
    records[index] = i,j,value
    fit = decode(3,3,records,s=1)
    return records,fit


def diagram(records,fit):
    art = ['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="416" viewBox="0 0 1120 416" font-family="Arial, sans-serif">',
           '<title>Robot and route effects recover one corrupted timing</title>']
    def box(x,y,w,h,color):
        art.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')
    def label(x,y,caption,size,color,weight=500,align='middle'):
        art.append(f'<text x="{x}" y="{y}" text-anchor="{align}" fill="{color}" font-size="{size}" font-weight="{weight}">{caption}</text>')
    ink,green,light,orange='#102e32','#5be3b5','#f0f7f1','#ffbb68'
    box(0,0,1120,416,ink)
    label(38,53,'RECORDED DELAY  /  SECONDS',20,green,700,'start')
    for i in range(3):
        label(205+155*i,99,'T'+str(i),23,light,600)
        label(68,166+87*i,'R'+str(i),23,light,600)
    for k,(i,j,v) in enumerate(records):
        x,y=131+155*j,111+87*i
        bad=k in fit['bad']
        box(x,y,147,79,orange if bad else '#23494b')
        label(x+74,y+53,str(v),40,ink if bad else light,700)
    box(622,26,472,364,light)
    label(655,76,'DECODED  /  CUT '+str(fit['cut']),19,'#086859',700,'start')
    k,=fit['bad']
    i,j,v=records[k]
    label(655,139,f'R{i} on T{j}',42,ink,700,'start')
    label(655,203,f'{v} s',48,ink,700,'start')
    box(651,187,126,4,'#aa4027')
    label(836,203,f'{fit["robot"][i]+fit["route"][j]} s',52,'#076456',700,'start')
    label(655,267,'Robot effects',23,ink,500,'start')
    label(655,319,'Route effects',23,ink,500,'start')
    for j in range(3):
        label(868+j*77,267,str(fit['robot'][j]),28,ink,700)
        label(868+j*77,319,str(fit['route'][j]),28,ink,700)
    art.append('</svg>')
    Path('docs/decoded.svg').write_text('\n'.join(art)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record',type=int,default=5,choices=range(9))
    parser.add_argument('--value',type=int,default=100)
    parser.add_argument('--diagram',action='store_true')
    args=parser.parse_args()
    records,fit=example(args.record,args.value)
    print('Minimum cut',fit['cut'])
    print('Robot effects',fit['robot'])
    print('Route effects',fit['route'])
    for k in fit['bad']:
        i,j,v=records[k]
        print(f'Record {k} (R{i}, T{j}) corrected from {v} to {fit["robot"][i]+fit["route"][j]} seconds')
    if not fit['bad']:
        print('No alteration detected')
    if args.diagram:
        diagram(*example())
