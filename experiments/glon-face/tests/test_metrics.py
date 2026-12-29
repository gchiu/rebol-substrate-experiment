"""metrics.glon against reference.py.   python tests/test_metrics.py EVAL_TEST ROOT APP
Random faces, turned heads-over-heels, mirrored, tiny, huge and degenerate ones."""
import subprocess, sys
import numpy as np
import reference as ref

FACE = np.array([[-45, 0], [-17, 1], [17, 1], [45, 0], [0, 0], [-17, 45], [17, 45], [0, 50],
                 [0, 65], [-25, 72], [25, 72], [0, 115], [-70, 20], [70, 20]], float)
UNIT = [100] * 4 + [100] * 2 + [100] * 4 + [1000] * 3


def cases():
    r = np.random.default_rng(1)
    for k in range(400):
        p = FACE + r.normal(0, r.choice([0, 1, 4]), FACE.shape)
        a = r.uniform(-np.pi, np.pi) if k % 2 else r.normal(0, .2)
        c, s = np.cos(a), np.sin(a)
        yield p @ [[c, s], [-s, c]] * r.choice([.3, 1, 2, 10, 40]) + r.uniform(-300, 3000, 2)


def ask(cmd, marks):
    show = ' '.join(f's/+ s/+ s/from-int list/at t/v {i} " "' for i in range(13)) + ' ""'
    text = ''.join(f"run t/v: fm/measure list/from reduce [ {' '.join(map(str, m))} ]\ntext {show}\n" for m in marks)
    out = subprocess.run(cmd, input=text, capture_output=True, text=True).stdout
    return np.array([[int(x) for x in l.split()] for l in out.splitlines()])


if __name__ == '__main__':
    marks = [np.rint(p * 10).astype(int).ravel() for p in cases()]
    got = ask(sys.argv[1:4] + ['200', '100'], marks)
    want = np.array([ref.measure(m.reshape(14, 2) / 10) for m in marks]) * UNIT
    e = np.abs(got - want)
    e[:, 4:6] = np.minimum(e[:, 4:6], 36000 - e[:, 4:6])
    print(len(marks), 'faces; largest difference, in the last digit Glon keeps:')
    for n, x in zip(ref.NAMES, e.max(0)):
        print(f'  {n:10} {x:.2f}')
    bad = (e > 1.01).any(1).sum()
    print('faces more than 1 apart:', bad)
    sys.exit(bool(bad))
