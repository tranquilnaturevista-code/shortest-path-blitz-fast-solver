[![make.fun](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)
[![rank](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/tranquilnaturevista-code/shortest-path-blitz-fast-solver/rank.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)
[![reward](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/tranquilnaturevista-code/shortest-path-blitz-fast-solver/reward.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)

# Shortest Path Blitz — Fast Solver

Entry for the make.fun bounty
["Shortest Path Blitz: Fastest Solver Wins"](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)
($2, closes 2026-12-12 23:00 UTC).

`main.py` (Python 3.13, standard library only) reads the single case
file `/input/<id>.in` — first line `N M Q`, then `M` lines `u v w`
(a directed edge `u -> v` of weight `w`), then `Q` lines `s t` — and
writes `Q` lines to `/output/<id>.out`: the exact minimum distance
from `s` to `t` as a decimal integer, or `-1` when `t` is unreachable.
Bounds: `N <= 25,000`, `M <= 60,000`, `Q <= 50,000`,
`0 <= w <= 10^12`. Self-loops, parallel edges, zero-weight cycles and
repeated queries are handled; `s == t` answers `0`, and distances are
exact Python integers even past 2^53.

## Approach

- Queries are grouped by source and repeated `(s, t)` pairs merged,
  so each different source is searched once, stopping as soon as all
  of its targets are settled.
- Dijkstra in a packed integer key space: node ids fit in 15 bits, so
  an edge is stored as `(w << 15) | v` and a heap entry / distance as
  `(d << 15) | v`. Relaxing an edge is a single addition and heap
  comparisons are plain int comparisons — faster than tuple entries.
- When every weight is at most 64, Dial's bucket Dijkstra (circular
  bucket array) replaces the heap for the many-ties small-weight
  graphs.
- With many different sources, one distance array is reused across
  searches behind a per-search stamp array instead of allocating a
  fresh list of `N` entries per source.
- Fast parsing (`bytes.split()` + `map(int, ...)` with stride
  slices), one-pass adjacency build, and a direct answer when
  `M == 0`. Stdin/stdout are not used.

Verified against the kit's public examples (including the practice
case) and against a Bellman–Ford reference on hundreds of random
small graphs covering zero weights, self-loops, parallel edges,
unreachable targets and answers past 2^53.

## Run

```sh
python3 main.py
cat /output/*.out
```

## License

MIT — see [LICENSE](LICENSE).
