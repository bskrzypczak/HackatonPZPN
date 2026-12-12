"""Run the solver on every public test and check with the jury validator.
usage: python run_tests.py [pattern] [--limit S]"""
import json, subprocess, sys, time, glob, os, tempfile
PK = '/home/claude/pkg/Challange1/pzpn2026'
sys.path.insert(0, PK)
pat = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else ''
lim = sys.argv[sys.argv.index('--limit') + 1] if '--limit' in sys.argv else None
idx = json.load(open(f'{PK}/tests/index.json'))
for t in idx:
    if pat and pat not in t['test']:
        continue
    out = tempfile.mktemp(suffix='.json')
    cmd = [sys.executable, '/home/claude/solver/solve.py', '--input', f"{PK}/tests/{t['input']}", '--output', out]
    if lim: cmd += ['--time-limit', lim]
    t0 = time.time()
    try:
        subprocess.run(cmd, timeout=float(lim or 20) + 5, capture_output=True)
    except subprocess.TimeoutExpired:
        pass
    dt = time.time() - t0
    r = subprocess.run([sys.executable, '-m', 'validator', '--input', f"{PK}/tests/{t['input']}", '--output', out,
                        '--expected', f"{PK}/tests/{t['expected']}", '--json'], capture_output=True, text=True, cwd=PK)
    try:
        rep = json.loads(r.stdout)
        cond = {k: v['score'] for k, v in rep['conditions'].items()}
        print(f"{t['test']:8} {rep['verdict']:5} {dt:5.1f}s br={rep['breaks']} ch={rep['changed_matches']} {cond} {rep['summary'][:70]}")
        if rep['verdict'] != 'PASS':
            for e in rep['errors'][:4]: print('     ', e)
    except Exception as e:
        print(t['test'], 'ERR', r.stdout[:200], r.stderr[:200])
