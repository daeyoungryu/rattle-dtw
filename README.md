# rattle-dtw

Compare two nonempty lists or tuples of up to 4,096 unsigned 32-bit samples each. Each step uses the absolute difference of two scalar samples. The path starts at the first pair and ends at the last pair. Horizontal, vertical and diagonal moves have unit weight.

Only the exact distance is returned. No alignment path, cost matrix, custom metric or window is provided. The original dtw.dtw also constructs matrices and a path; the specialized Python control returns only the distance with one row of state. The benchmark uses lengths n and n+1.

## Quick start

~~~python
from rattle_dtw import distance

assert distance([1, 2, 2, 4], [1, 2, 4]) == 0
assert distance([0], [1, 2]) == 3
~~~

## Install

Use Python 3.10+ on Linux x86-64 with AVX2. Source builds require the [pinned unofficial rattleup release](https://github.com/mikamika06/rattleup/releases/tag/rattle-3237c1496) on PATH. Verify SHA-256 of the Linux archive before extracting it:
`71fce15c5c67b74e81a5236d9e5d1a3018adb6ad7244cd82bafa6cd810b3d78f`.
Keep the bundled compiler, library and notices together. In a virtual environment, run:

~~~sh
python -m pip install .
~~~

The wheel packages its own worker and toolchain notices. Each nonempty call starts a process. Use trusted local inputs. Small jobs may be faster in Python.

## Scope of verification

The two postconditions prove the local unsigned gap in both orderings. They do not prove the optimal path recurrence. The build uses `rattle-run --proved --release`. The rest of the algorithm, I/O and Python adapter are tested, not formally proved. This is a mixed Rust-dialect and Rattle-dialect implementation.

## Reproduce

The reference is [dtw 1.4.0](https://pypi.org/project/dtw/1.4.0/). This is an independent implementation of the documented subset, not a replacement for the entire upstream package. No upstream implementation or dataset is bundled.

From a clean checkout with Python 3.12 and rustc 1.90.0 on PATH, run:

~~~sh
python -m pip install '.[test]'
python -I test_api.py
python -I test_api.py --bench
~~~

The benchmark generates deterministic inputs before timing. Every call is checked against the upstream result. Both compiled paths include conversion, process launch, I/O and output construction. The Rust control uses the same kernel with dialect declarations and proof annotations removed. The test command prints raw nanosecond samples. Shared host timings vary.

## Measurements

Wall time in milliseconds on one shared Linux x86_64 host. Python 3.12.16, rustc 1.90.0 (1159e78c4 2025-09-14), Rattle 3237c1496. Each time is the median of 16 calls. The last columns show the minimum speedup and time saved across four blocks, using the faster of the two Python medians in each block.

| n | Upstream | Specialized Python | Rust | Rattle | Min speedup | Min saved (ms) |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 0.1676 | 0.0234 | 1.8853 | 1.0690 | 0.0087x | -2.475 |
| 512 | 543.5258 | 76.1078 | 4.9304 | 3.7602 | 14.5602x | 62.354 |

The large-input target is at least 2x speedup and 10 ms saved in every block. Startup dominates small inputs. Differences between the two compiled builds on this host do not establish a general speed advantage for either language.
