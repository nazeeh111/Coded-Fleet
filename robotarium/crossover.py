"""Standalone Robotarium experiment. Submit only after official simulator checks."""
import numpy as np

MODE = 'baseline'  # baseline, robot_hold, route_hold. Change one factor per run.
LANES = np.array([-.48, 0., .48])
HOME = -.30
GOAL = [-.06, .06, .18]
START = np.array([[HOME]*3, LANES, [0.]*3], dtype=float)
HOLD = 45
LIMIT = 420


def trial(arena, barrier, mode):
    if mode not in ('baseline','robot_hold','route_hold'):
        raise ValueError(mode)
    ids = np.arange(3)
    for batch in range(6):
        route = [(i+batch)%3 for i in range(3)]
        imposed = [HOLD if (mode=='robot_hold' and i==0) or
                   (mode=='route_hold' and route[i]==0) else 0 for i in range(3)]
        returning = [False]*3
        done = [-1]*3
        for tick in range(LIMIT+1):
            poses = arena.get_poses()
            command = np.zeros((2,3))
            abort = (not np.isfinite(poses).all() or
                     np.max(np.abs(poses[1]-LANES))>.15 or
                     np.max(np.abs(poses[0]))>.60)
            if not abort:
                for i,j in enumerate(route):
                    if done[i]>=0 or tick<imposed[i]:
                        continue
                    x,y,theta = poses[:,i]
                    if not returning[i] and x >= GOAL[j]-.012:
                        returning[i] = True
                    if returning[i] and x <= HOME+.012:
                        done[i] = tick
                        continue
                    direction = -1 if returning[i] else 1
                    # Reverse along the same lane, correcting lateral error.
                    angle = np.arctan2(direction*(LANES[i]-y), .14)
                    err = np.arctan2(np.sin(angle-theta),np.cos(angle-theta))
                    command[:,i] = [.10*direction*max(0.,np.cos(err)),np.clip(3*err,-1.4,1.4)]
            stop = abort or tick==LIMIT or min(done)>=0
            safe = np.zeros((2,3)) if stop else barrier(command,poses)
            if not np.isfinite(safe).all():
                abort = stop = True
                safe = np.zeros((2,3))
            arena.set_velocities(ids,safe)
            arena.step()
            if stop:
                for i,j in enumerate(route):
                    print('CF',mode,batch,i,j,done[i],min(tick,imposed[i]),tick+1,int(abort))
                if abort or min(done)<0:
                    return False
                break
    return True


if __name__ == '__main__':
    import rps.robotarium as robotarium
    from rps.utilities.barrier_certificates import create_uni_barrier_certificate_with_boundary
    robot = robotarium.Robotarium(number_of_robots=3,initial_conditions=START.copy(),
                                  show_figure=False,sim_in_real_time=False)
    certificate = create_uni_barrier_certificate_with_boundary(safety_radius=.17)
    trial(robot,certificate,MODE)
    robot.debug()
