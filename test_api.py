"""Differential tests and repeatable end-to-end timings."""
import rattle_dtw as api
from random import Random
import dtw

SIZES = (8, 512)
native = api.distance


def inputs(n):
    r = Random(404)
    return [r.randrange(65536) for _ in range(n)], [r.randrange(65536) for _ in range(n+1)]


def reference(a, b):
    return int(dtw.dtw(a, b, dist=lambda x, y: abs(x-y))[0])


def specialized(a, b):
    prev = [0] + [float('inf')] * len(b)
    for x in a:
        row = [float('inf')]
        for i, y in enumerate(b):
            row.append(abs(x-y) + min(prev[i], prev[i+1], row[-1]))
        prev = row
    return prev[-1]


def checks():
    for a, b in [([0], [2**32-1]), ([5, 5], [2]), ([0, 1, 2], [0, 2]),
                 ([8], [0, 1]), ([7, 2], [7, 2]), *(inputs(n) for n in range(1, 24))]:
        assert native(a, b) == native(b, a) == reference(a, b) == specialized(a, b)
    for x in ([], [True], [-1], [1.0], [2**32], [0] * 4097):
        try:
            native(x, [1])
        except ValueError:
            continue
        raise AssertionError('bad series accepted')


import hashlib
import json
from pathlib import Path
import platform
import re
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter_ns


def rust_runner(directory):
    src = Path(__file__).with_name('main.rt').read_text()
    rs = Path(directory) / 'main.rs'
    exe = Path(directory) / 'worker'
    rs.write_text('\n'.join(line for line in src.splitlines()
                            if not re.match(r'\s*(#!\[dialect\(|#\[total\]|ensures \{)', line)) + '\n')
    subprocess.run(['rustc', '--edition=2021', '-C', 'opt-level=3',
                    '-C', 'target-feature=+avx2', str(rs), '-o', str(exe)], check=True)

    def invoke(payload):
        run = subprocess.run([str(exe)], input=payload, capture_output=True, timeout=60)
        if run.returncode == 2:
            raise ValueError('Invalid request')
        run.check_returncode()
        return run.stdout
    return invoke


def exercise(timed):
    if not __debug__:
        raise RuntimeError('Run without -O to keep assertions enabled')
    normal = api._execute
    report = {'python': platform.python_version(), 'platform': platform.system(),
              'machine': platform.machine(), 'rustc': subprocess.check_output(
                  ['rustc', '--version'], text=True).strip(), 'cases': []}
    with tempfile.TemporaryDirectory() as tmp:
        rust = rust_runner(tmp)
        try:
            for engine in (rust, normal):
                api._execute = engine
                checks()
                for b in (b'', b'\xff', b'\xff'*13):
                    try:
                        engine(b)
                    except ValueError:
                        continue
                    raise AssertionError('corrupt request accepted')
            for n in SIZES:
                data = inputs(n)
                want = reference(*data)
                calls = {'upstream': reference, 'python': specialized,
                         'rust': native, 'rattle': native}

                def run(key):
                    api._execute = rust if key == 'rust' else normal
                    fn = calls[key]
                    start = perf_counter_ns()
                    got = fn(*data)
                    elapsed = perf_counter_ns() - start
                    assert got == want, (n, key)
                    return elapsed

                for key in calls:
                    run(key)
                if not timed:
                    continue
                samples = {k: [] for k in calls}
                # Two rounds, two independent four-sample blocks per round.
                sequences = ('0132', '1203', '2310', '3021')
                for order in (sequences, sequences[::-1], sequences[::-1], sequences):
                    for sequence in order:
                        for i in sequence:
                            key = tuple(calls)[int(i)]
                            samples[key].append(run(key))
                med = {k: round(median(s)/1e6, 4) for k, s in samples.items()}
                baseline, worker = [], []
                for block in range(0, 16, 4):
                    t = {k: median(v[block:block+4]) for k, v in samples.items()}
                    baseline.append(min(t['python'], t['upstream']))
                    worker.append(t['rattle'])
                ratio = min(x/y for x, y in zip(baseline, worker))
                saved = min(x-y for x, y in zip(baseline, worker))
                report['cases'].append({
                    'size': n, 'ns': samples, 'medians_ms': med,
                    'output_sha256': hashlib.sha256(repr(want).encode()).hexdigest(),
                    'block_min_ratio': ratio, 'block_min_saved_ms': saved/1e6,
                    'pass': ratio >= 2 and saved >= 10_000_000})
        finally:
            api._execute = normal
    if timed:
        print(json.dumps(report))
    else:
        print('Both workers matched the reference and passed the edge cases.')


if __name__ == '__main__':
    exercise('--bench' in sys.argv)
