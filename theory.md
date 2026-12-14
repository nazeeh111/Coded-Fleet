# Identifiability and the price of evidence

Use a loopless bipartite multigraph on all target robots and routes, one edge per retained timing, including parallel records. Subtract independently known service, geometry, switching and queue terms. Write the remaining measurement as y_e = x_i - x_j + error, with robot potential a and route potential -b. Fix robot 0 to zero by shifting all potentials. A bad record means a nonzero alteration. Missing records are absent edges.

**Theorem.** All anchored potentials and all alterations of support at most s are uniquely recoverable for every such input iff the smallest nontrivial edge cut has size at least 2s+1.

**Proof.** A nonzero anchored potential difference is nonconstant. Threshold strictly between two attained values. Every edge across this cut has a different prediction, giving Hamming separation at least the minimum cut. An indicator of a minimum side, shifted to anchor zero, attains equality, including separation zero for a disconnected graph. Two radius-s Hamming balls are disjoint above 2s by the triangle inequality. Otherwise split the differing coordinates into two parts of size at most s, using opposite worlds' predictions on the two parts to construct one transcript consistent with both. Once the potentials are fixed the alteration is the residual. This is uniform recovery. Particular data may need fewer edges.

**Decoder.** Delete each size-s set. Keep edges satisfying |x_i-x_j-y_e| <= r_e. The upper and lower inequalities are arcs j to i of weight y_e+r_e and i to j of weight -y_e+r_e. Negative cycles are impossible for feasible data. Conversely shortest distances from the anchor satisfy the constraints by the triangle inequality. Connectivity after s deletions ensures finite distances. Reverse distances with negative sign give simultaneous lower endpoints. Taking extrema over feasible deletions gives sharp coordinate ranges since any smaller deletion extends to size s. Intersect feasible deletions to find necessarily corrupted records under these bounds. If an index is avoided by some feasible set, that record could be clean. With no tolerances the first fit suffices by the theorem. An empty feasible family rejects the joint assumptions. Use exact rational inputs for equality.

**Drift.** Suppose for all good edges the measurement noise is bounded by eta, offset error by q and potential changes per dispatch by L_i. At round t use r_e=eta+q+(L_i+L_j)(t-t_e). This is a relaxation of trajectory feasibility. If the threshold holds, any two feasible current vectors differ on each anchored coordinate by at most 2(V-1) max r_e. Delete the union of the two exception sets, sum discrepancies along a remaining simple path from the anchor. The same argument for any pair bounds contrast uncertainty. No guarantee across jumps. No finite gross-error threshold is inferred merely from a nonzero residual in noise.

**Delay or cost.** Pair robot k and its usual route k. In A only that robot has delay h(u), in B only that route has it. All assignments internal to this pair or its complement agree, even in the presence of identical action-dependent congestion. For h constant, no internal-only policy can distinguish them. For a drift example let h(u)=min(Lu,H) after an identical zero past, in integer rounds u>=1, H>2 eta, L>0. Both satisfy per-coordinate L-Lipschitz drift. Require worst-case binary identification by d with at most s arbitrary records in the post-onset horizon, adversarial bounded noise eta and timing records as the only feedback. Before h>2 eta even crossing records can return midpoints. Afterwards, on successive crossing records alternate the A and B noiseless answers. Through 2s such records both budgets suffice. This coupling also works for adaptive actions on the shared transcript, with offset determined by shared actions. If at most c crossing records fit a round, d must be at least floor(2 eta/L)+ceil((2s+1)/c). A cap of zero makes diagnosis impossible. A charge of at least p per crossing implies a worst-case diagnostic charge of at least p(2s+1). This concerns deterministic or pathwise guaranteed rules with no other side channel, and is a conditional toll bound, not service regret. For perfect matchings the pair is crossed by zero or two edges at once.

## Flow certificates and prior work

The graph condition and path-voting method have a direct precedent in clock synchronization. See Theorems 3 and 4 and Algorithm 3 of [Jiang, Tan and Easwaran](https://arxiv.org/abs/2006.15832). Robot and route vertices with the route sign reversed give the same difference model. Repeated jobs are parallel edges.

For each non-anchor vertex, send unit-capacity integral flow from the anchor, keeping one capacity per physical record. The smallest source-to-target cut over all targets is the global minimum cut since any nontrivial cut separates the anchor from some target. A flow of value at least 2s+1 decomposes into as many edge-disjoint paths after cycles are removed. Negate a timing when traversing from robot to route and add it in the reverse direction. The sum telescopes to the target potential on clean paths. At most s paths to each target contain a corruption. The median of 2s+1 path sums recovers every target exactly. Reuse of edges for *different* targets is harmless. More than s residual discrepancies after decoding exclude every candidate under the assumed budget. See [paths.py](paths.py).

## Sharp block length under fixed eligibility

**Theorem.** Let a nonempty menu of repeatable perfect matchings of three robots and three routes be fixed for the whole block. With no earlier records, the minimum number of rounds for uniform correction is as follows.

| Menu | Minimum rounds |
|---|---:|
| No two disjoint matchings | Impossible |
| Three pairwise disjoint matchings and s ≥ 1 | 2s+1 |
| All other feasible cases | 2s+2 |

**Proof.** Two distinct permutations of three elements are edge-disjoint exactly when their relative permutation is a three-cycle, hence exactly when they have the same parity. With no disjoint pair there are at most two permutations, sharing at least one assignment. That robot and route are isolated from the remainder. If a disjoint pair exists, their union is a six-cycle. Repeating it s+1 times gives cut 2s+2. A single matching never suffices.

Every vertex has degree H in H rounds, so H ≥ 2s+1. For a vertex set with r robots and t routes the cut is H(r+t) minus twice the internal multiplicity. When r differs from t its size is at least H|r−t|. A nontrivial balanced set, up to complement, is one robot and one route. If that pair occurs q times the cut is 2(H−q). Thus at H=2s+1, each multiplicity is at most s. This requires every robot to use all three routes. Three disjoint matchings repeated s, s and 1 times attain this limit when s ≥ 1. Without such a triple, at least one even permutation and one odd permutation are missing. They share an edge, and they are the only two permutations containing it. Full coverage is impossible. The empty menu is also infeasible.

[The constructor](horizon.py) and [tests](test_horizon.py) check all 64 menus by searching multisets of matchings at the preceding horizon for s from 0 through 3. In the one-forbidden-edge simulation, a disjoint pair always remains and a triple is impossible. Horizon minimization differs from pricing. At the chosen horizon, [codec.design](codec.py) enumerates eligible orders, including repeats, with the caller's transition and congestion charges.

## An attainable bound for a specified pair of worlds

For a known pair of robot and route alternatives with the same known drift profile h, call a crossing informative when h exceeds 2 eta. Assume the full finite menu sequence is fixed and known in advance. Each transition has a known deterministic nonnegative charge that depends only on the round, prior matching and new matching, common to both worlds. The equality below need not hold for unknown future menus. The minimum worst-case charge through a guaranteed decision by a deadline equals the cheapest eligible prefix with at least 2s+1 informative crossing records. Treat impossibility as infinite cost.

The common-transcript argument above forces every pathwise-correct policy to buy such a prefix. For the terminal batch the adversary need only realize one consistent world, since the full batch and charge have already been selected. Conversely, an open-loop minimizing prefix gives one vote per informative crossing by comparing its corrected time with h/2 and accounting for the crossing direction. At least s+1 votes are correct. A dynamic program keeps the least charge at each round, previous matching and count below the threshold. For each transition it adds the charge and new votes. Once the threshold is met it records the complete batch as a possible termination. Future choices depend only on this state, so induction proves optimality. This exact charge theorem covers known action costs. The simulation's full bill also depends on hidden effects, noise and missed deadlines.

Run `python3 crossover_bound.py` for a two-robot example with eta=1/5, slope 1/10, cap 1, s=1 and two simultaneous crossings per swap. The earliest decision is round 6. Even two crossings in round 5 can share a transcript. A swap costs 3 units for detours and joint congestion, and a change of matching costs 2. Two consecutive swaps after four home rounds attain the minimum charge of 8 by round 6.


## Which times are possible?

Consider one feasible deletion set and write `d[u][v]` for the shortest-path bound on `x_v − x_u`. The possible values of `x_i − x_j` form the closed interval

```text
[−d[i][j], d[j][i]].
```

To attain the upper endpoint, use the vector of distances from j and subtract its value at the anchor from every coordinate. The triangle inequality satisfies all retained difference constraints. Distances from i attain the lower endpoint. Convex combinations respect every retained inequality and attain all intermediate values. Compare the [shortest-path formulation of difference constraints](https://courses.csail.mit.edu/6.854/16/Notes/n12-duality.html) and the [simple temporal problem](https://ijcai.org/proceedings/2013/0356.pdf).

Every feasible solution using fewer than s deletions remains feasible after extending its discarded set to s. The full projection is therefore the **union** of the intervals from all feasible size-s deletion sets. Merge overlapping or touching closed intervals and keep disjoint components separate. Use `(i,0)` for robot effects, `(0,j)` for route effects and `(i,j)` for a record prediction, where j indexes a route vertex after the robot vertices.

Comparing each record projection to its own closed tolerance band gives the three classifications in the [worked example](README.md#which-readings-could-be-wrong). Counting how often an edge appears in deletion sets would be misleading. A feasible set can discard a reading that still fits every allowable solution.

For V vertices and E records the optional explanation reads V+E intervals from the same all-pairs matrix per feasible deletion. It adds no shortest-path solves. If K is the largest number of accumulated disjoint components on one axis, sorted insertion costs up to O(K) per interval and storage is O((V+E)K) beyond the closure matrix. The number of deletion sets still grows as the binomial coefficient E choose s. This is a small-window method. Use [integer or rational values](https://docs.python.org/3/library/fractions.html) to preserve equality at a boundary.
