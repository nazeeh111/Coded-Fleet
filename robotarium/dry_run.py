"""Offline controller contract test. No RPS dependency, no hardware connection."""
import contextlib
import numpy as np
from crossover import START, trial


class Unicycle:
    def __init__(self):
        self.poses = START.copy()
        self.ready = False
        self.steps = 0
        self.clearance = 10.

    def get_poses(self):
        assert not self.ready
        self.ready = True
        return self.poses.copy()

    def set_velocities(self, ids, u):
        assert self.ready and list(ids)==[0,1,2] and u.shape==(2,3)
        assert np.max(abs(u[0]))<=.101 and np.max(abs(u[1]))<=1.401
        self.u = u

    def step(self):
        assert self.ready
        self.ready = False
        x,y,a = self.poses
        v,w = self.u
        x += .033*v*np.cos(a)
        y += .033*v*np.sin(a)
        a += .033*w
        self.steps += 1
        self.clearance = min(self.clearance,min(np.diff(y)))
        assert self.clearance>.3 and max(abs(x)) < .61


if __name__=='__main__':
    for mode in ('baseline','robot_hold','route_hold'):
        arena = Unicycle()
        with open('robotarium/local_'+mode+'.log','w') as f, contextlib.redirect_stdout(f):
            assert trial(arena,lambda u,x:u,mode)
        print('local kinematics only',mode,arena.steps,arena.clearance)
    with open('work/abort.log','w') as f, contextlib.redirect_stdout(f):
        arena = Unicycle()
        assert not trial(arena,lambda u,x:u*0,'baseline')
        assert not arena.u.any()
