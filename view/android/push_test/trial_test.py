"""push_trial.py without a network: what it sends, what it hides, how it judges."""
import contextlib, io, json, sys, tempfile, time, unittest, urllib.error
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import push_trial as T


class Trial(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name); self.f = self.d / 'trial.json'; self.asked = []

    def go(self, *a, fail=None):
        def answer(r, timeout, context):
            if fail: raise fail
            self.asked.append(r); return io.BytesIO(json.dumps({'id': 'x', 'time': int(r.get_header('At') or time.time())}).encode())
        out = io.StringIO()
        with mock.patch('urllib.request.urlopen', answer), contextlib.redirect_stdout(out):
            try: code = T.main([str(x) for x in a])
            except SystemExit as e: code = e.code
        return code, out.getvalue()

    def judge(self, *lines):
        (self.d / 'log').write_text('\n'.join(lines)); return self.go('judge', self.f, self.d / 'log')

    def test_new_send_and_secrets(self):
        code, said = self.go('new', self.f); self.assertFalse(code); address = json.loads(self.f.read_text())['address']
        self.assertRegex(address, '^https://ntfy.sh/glon-trial-[a-z2-9]{20}$'); self.assertIn(address, said)
        self.assertIn('not replaced', self.go('new', self.f)[0]); self.assertIn('secret', self.go('new', Path(__file__).parent / 'x.json')[0]); self.assertFalse((Path(__file__).parent / 'x.json').exists())
        code, said = self.go('send', self.f, '--after', '0,60'); self.assertFalse(code); self.assertNotIn(address, said); self.assertEqual([r.get_header('At') is None for r in self.asked], [True, False])
        self.go('send', self.f, '--twice'); self.assertEqual(len(self.asked), 4); self.assertEqual(self.asked[2].get_header('Tags'), self.asked[3].get_header('Tags')); self.assertNotEqual(self.asked[1].get_header('Tags'), self.asked[2].get_header('Tags'))
        self.assertEqual([s['number'] for s in json.loads(self.f.read_text())['sent']], [1, 2, 3, 3])
        code, _ = self.go('send', self.f, fail=urllib.error.URLError(address)); self.assertEqual(code, 'message 4 was not accepted: URLError')
        for bad in ('-1', '5000', ','.join('1' * 31)): self.assertIn('1 to 30', self.go('send', self.f, f'--after={bad}')[0])

    def test_judges(self):
        t = int(time.time()) - 40000; L = lambda h, b, what, c='-': f'{t + int(h * 3600)} {b} {c} {what}'
        self.f.write_text(json.dumps({'address': 'https://x/y', 'sent': [{'number': 1, 'time': t}, {'number': 2, 'time': t + 3600}, {'number': 3, 'time': t + 7200}, {'number': 3, 'time': t + 7201}, {'number': 4, 'time': int(time.time()) + 900}]}))
        good = [L(0, 90, 'opened'), L(0, 90, f'message {t} 4'), L(1, 89, f'message {t + 3600} 9'), L(2, 88, f'message {t + 7200} 2'), L(2, 88, 'repeat'), L(8, 87, 'look 30')]
        code, said = self.judge(*good); self.assertEqual(code, 0, said)
        for want in ('message 1: after 4 s', 'message 4: not due yet', 'lost 0, shown twice 0, later than 5 minutes 0', 'repeats held back 1', 'battery: 3 % in 8.0 hours', 'longest time without any line in the log: 360 minutes'): self.assertIn(want, said)
        self.assertEqual(self.judge(*good[3:], '', *good[:4])[1], said)                                    # pages in any order, overlapping
        code, said = self.judge(*good[:2], *good[3:]); self.assertEqual(code, 1); self.assertIn('message 2: LOST', said)
        code, said = self.judge(*good, L(2, 88, f'message {t + 7201} 2')); self.assertEqual(code, 1); self.assertIn('message 3: after 2 s, shown 2 times', said)
        code, said = self.judge(*good[:2], L(1.2, 89, f'message {t + 3600} 720'), *good[3:]); self.assertEqual(code, 0); self.assertIn('later than 5 minutes 1', said)
        self.assertEqual(self.judge(*[x.replace('message', 'message-hidden') for x in good])[0], 1); self.assertIn('no line', self.judge('nonsense')[0])
        self.assertNotIn('battery', self.judge(*[x.replace(' - ', ' c ') for x in good])[1])


if __name__ == '__main__': unittest.main()
