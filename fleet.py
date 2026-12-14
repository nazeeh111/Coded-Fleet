"""Synchronous depot-return service. Times in seconds. Pure Python 3.10+."""
import itertools as it
import random
from fractions import Fraction
from math import sin
from statistics import median
from codec import decode, design

I = range(3)
HOME = tuple(I)
POLICIES = ('passive', 'adaptive', 'periodic', 'random', 'coded', 'oracle')
WINDOW, ROUNDS = 5, 24
FEE, SWITCH = 8., .34


def workload(seed):
    rng = random.Random(seed)
    depots = [(0., i*1.2) for i in I]
    gates = [(rng.uniform(.65,1.35), i*1.2+rng.uniform(-.34,.34)) for i in I]
    lengths = [rng.uniform(3.5,6.5) for i in I]
    forbidden = rng.choice([(i,j) for i in I for j in I if i != j])
    menu = [p for p in it.permutations(I) if p[forbidden[0]] != forbidden[1]]
    shocks = [[rng.uniform(-.065,.065) for _ in I] for t in range(ROUNDS)]
    errors = [(rng.randrange(3), rng.choice([-5.,5.])) for _ in shocks]
    return dict(seed=seed,depots=depots,gates=gates,lengths=lengths,menu=menu,
                shocks=shocks,errors=errors,forbidden=forbidden,
                target=rng.randrange(3), toll=rng.uniform(.12,.43))


def known(w, prev, p):
    """A crossing reserves a shared aisle in both directions for both users."""
    moves = []
    for i,j in enumerate(p):
        x,y = w['gates'][j]
        # x travel plus vertical displacement in the access aisle, both ways.
        approach = 2*(x+abs(y-w['depots'][i][1])*.34)
        crossing = sum((i-k)*(j-l)<0 for k,l in enumerate(p))
        moves.append(dict(travel=approach, detour=approach-2*x,
                          setup=SWITCH*int(prev[i]!=j), queue=crossing*w['toll'],
                          work=w['lengths'][j]))
    return moves


def bill(times):
    return sum(times) + max(times) + FEE*sum(t>11.5 for t in times)


def forecast(w, prev, p, belief):
    return bill([sum(v for k,v in m.items() if k!='detour') + belief[i][j]
                 for i,(j,m) in enumerate(zip(p,known(w,prev,p)))])


def cheapest(w, prev, belief):
    return min(w['menu'], key=lambda p: forecast(w,prev,p,belief))


def encode(w, prev, belief):
    """Solve the four-round open-loop design including order-dependent costs."""
    batches = [tuple(enumerate(p)) for p in w['menu']]
    table = {(a,b):forecast(w,a,b,belief) for a in w['menu'] for b in w['menu']}
    def score(plan):
        seq = [prev]+[tuple(j for i,j in batch) for batch in plan]
        return sum(table[a,b] for a,b in zip(seq,seq[1:]))
    best = design(3,3,[batches]*4,score)
    if best is None:
        raise ValueError("no four-batch code for eligibility menu")
    return [tuple(j for i,j in batch) for batch in best[1]]


def causes(w, t, scenario):
    k = w['target']
    if scenario == 'interaction':
        return 'interaction', [[3.6*int(i==j==k) for j in I] for i in I]
    if scenario == 'clean':
        return 'none', [[0.]*3 for i in I]
    robot = (scenario=='robot-first') == (t<w.get('switch_round',12))
    a = 3.6+.12*sin(.25*t)
    return ('R' if robot else 'T')+str(k), [
        [a*int((i if robot else j)==k) for j in I] for i in I]


def execute(w,t,prev,p,effects):
    assert p in w['menu']
    jobs = []
    for i,(j,m) in enumerate(zip(p,known(w,prev,p))):
        base = m['travel']+m['work']+m['queue']+m['setup']
        noise = w['shocks'][t][j]
        true = base+effects[i][j]+noise
        bad_route, shift = w['errors'][t]
        error = shift if t%6==w.get('error_phase',3) and j==bad_route else 0.
        jobs.append(dict(**m,i=i,j=j,base=base,effect=effects[i][j],noise=noise,
                         elapsed=true,corruption=error,record=true+error,
                         failed=true>11.5,penalty=FEE*int(true>11.5)))
    return jobs


def observe(jobs):
    return [(z['i'],z['j'],z['record']-z['base']) for z in jobs]


def envelopes(window, *, exact=False):
    """Age includes masked rounds. Use the original floats for the study."""
    base, drift = (Fraction(66, 1000), Fraction(3, 100)) if exact else (.066, .03)
    return [base + drift*(len(window)-1-h) for h,b in enumerate(window) for _ in b]


def infer(window):
    rows = [r for batch in window for r in batch]
    fit = decode(3,3,rows,1,envelopes(window))
    status = fit['status']
    label = '?'
    if status=='ok':
        # A separated maximum, with at least a 1 s lower bound on the gap.
        labels = []
        for group, key in [('R','robot_bounds'),('T','route_bounds')]:
            ranges = fit[key]
            for i,(lo,hi) in enumerate(ranges):
                if all(i==j or lo>other+1 for j,(_,other) in enumerate(ranges)):
                    labels.append(group+str(i))
        if len(labels)==1:
            label = labels[0]
    # Median cell estimates provide an ordinary allocator with a cold-start prior.
    pred = [[median([y for a,b,y in rows if a==i and b==j] or [0.])
             for j in I] for i in I]
    if status=='ok':
        rb,tb = fit['robot_bounds'],fit['route_bounds']
        pred = [[sum(rb[i]+tb[j])/2 for j in I] for i in I]
    return dict(label=label,status=status,cut=fit['cut'],bad=fit.get('bad',[])),pred


def run(seed, scenario, policy, *, variant=None, order=None, timing=None):
    if variant not in (None,"unconstrained","blind"):
        raise ValueError("unknown variant")
    if scenario not in ('clean','interaction','robot-first','route-first') or policy not in POLICIES:
        raise ValueError("unknown condition")
    w = workload(seed)
    if timing is not None:
        switch,phase = timing
        if not (0 < switch < ROUNDS and 0 <= phase < 6):
            raise ValueError("invalid timing")
        w.update(switch_round=switch,error_phase=phase)
    rng = random.Random(seed+40000)
    history, masked, trace = [],[],[]
    prev, belief = HOME, [[0.]*3 for i in I]
    blind = belief
    for t in range(ROUNDS):
        truth,effects = causes(w,t,scenario)
        greedy = cheapest(w,prev,belief)
        probe = policy in ('periodic','random','coded') and t%8<4
        if policy=='passive':
            p = HOME
        elif policy=='oracle':
            p = cheapest(w,prev,effects)
        elif not probe:
            p = greedy
        elif policy=='coded':
            if t%8==0:
                if variant=='unconstrained':
                    def score(seq):
                        return sum(forecast(w,a,b,belief) for a,b in zip((prev,)+seq,seq))
                    plan = min(it.product(w['menu'],repeat=4),key=score)
                else:
                    plan = encode(w,prev,belief)
            p = plan[t%8]
        elif policy=='random':
            p = rng.choice(w['menu'])
        else:
            p = w['menu'][(order or range(4))[t%4]]
        jobs = execute(w,t,prev,p,effects)
        def value(q):
            return bill([z['elapsed'] for z in execute(w,t,prev,q,effects)])
        actual = bill([z['elapsed'] for z in jobs])
        immediate = value(greedy)-actual if probe else 0.
        # The same pre-action state and same shocks, varying only available history.
        info = value(cheapest(w,prev,blind))-value(greedy) if policy=='coded' and not probe else 0.
        history.append(observe(jobs))
        masked.append([] if probe else history[-1])
        result,belief = infer(history[-WINDOW:])
        if policy=='oracle':
            result.update(label=truth,status='given')
        if policy=='coded':
            shadow,blind = infer(masked[-WINDOW:])
        else:
            shadow = None
        if variant=='blind':
            result,belief = shadow,blind
        trace.append(dict(t=t,assignment=p,probe=probe,truth=truth,jobs=jobs,
                          cost=actual,diagnosis=result,masked=shadow,
                          duration=max(z['elapsed'] for z in jobs),immediate=immediate,
                          information=info))
        prev = p
    return dict(source='synthetic',layout=w,scenario=scenario,policy=policy,rounds=trace)
