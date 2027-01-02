#!/usr/bin/env python3
"""GL-ANDROID-PUSH: a trial of push on a real phone, with made-up messages.

    python push_trial.py new FILE [--server https://ntfy.sh]    makes a secret topic; shows the address to type on the phone
    python push_trial.py send FILE [--after 0,60,120] [--twice]  minutes from now; the server itself waits, this computer may sleep
    python push_trial.py judge FILE LOG                          LOG: the text copied from Glon Push Test, all pages in one file

FILE holds the address and what was sent. Keep it out of Git and out of conversations; new refuses a place inside a repository.
send really sends, through the server named. Nothing but "Trial message N" and the time is in a message.
"""
import argparse, json, os, re, secrets, ssl, sys, time, urllib.request
from pathlib import Path


def new(a):
    f = Path(a.file).resolve()
    if f.exists():
        sys.exit('that file exists; it is not replaced')
    if any((p / '.git').exists() for p in f.parents):
        sys.exit('not inside a Git repository: the address is a secret')
    if not re.fullmatch(r'https://[^/\s?#@]+', a.server):
        sys.exit('the server must be https://NAME')
    topic = 'glon-trial-' + ''.join(secrets.choice('abcdefghjkmnpqrstuvwxyz23456789') for _ in range(20))     # easy to type
    with open(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as o:
        json.dump({'address': f'{a.server}/{topic}', 'sent': []}, o)
    print(f'Type this address on the phone (Glon Push Test, Address). The key stays empty.\n\n    {a.server}/{topic}\n')


def send(a, context=None):
    f = Path(a.file)
    d = json.loads(f.read_text())
    minutes = [int(m) for m in a.after.split(',')]
    if not 1 <= len(minutes) <= 30 or not all(0 <= m <= 4300 for m in minutes):
        sys.exit('1 to 30 messages, at most 4,300 minutes from now')
    now = int(time.time())
    for m in minutes:
        number = 1 + len({s['number'] for s in d['sent']})
        mark = 'glon-' + secrets.token_hex(8)
        for _ in range(2 if a.twice else 1):
            head = {'Title': f'Trial message {number}', 'Tags': mark, 'Priority': '4', 'User-Agent': 'glon-push-trial'}
            if m:
                head['At'] = str(now + 60 * m)
            r = urllib.request.Request(d['address'], f'Simulated. Nothing is wrong. Number {number}.'.encode(), head)
            try:
                with urllib.request.urlopen(r, timeout=20, context=context) as x:
                    answer = json.loads(x.read(20000))
            except (OSError, ValueError) as e:
                sys.exit(f'message {number} was not accepted: {getattr(e, "code", type(e).__name__)}')        # never the address
            d['sent'].append({'number': number, 'time': answer['time']})
            f.write_text(json.dumps(d))
        print(f'message {number}: accepted, due {time.strftime("%H:%M", time.localtime(answer["time"]))}' + (', sent twice' if a.twice else ''))


def read_log(text):
    """[(time, battery, charging, what, detail)], pages in any order, lines that are there twice counted once"""
    rows = {}
    for page in re.split(r'\n\s*\n', text.replace('\r', '')):
        here = {}
        for line in page.splitlines():
            m = re.fullmatch(r'(\d{10}) (\d{1,3}) ([c-]) ([a-z-]+)(?: (.*))?', line.strip())
            if m:
                here[line.strip()] = here.get(line.strip(), 0) + 1
        for k, n in here.items():
            rows[k] = max(n, rows.get(k, 0))
    out = []
    for k, n in rows.items():
        t, b, c, what, detail = re.fullmatch(r'(\d{10}) (\d{1,3}) ([c-]) ([a-z-]+)(?: (.*))?', k).groups()
        out += [(int(t), int(b), c == 'c', what, detail or '')] * n
    return sorted(out)


def judge(a, now=None):
    now = now or time.time()
    d, log = json.loads(Path(a.file).read_text()), read_log(Path(a.log).read_text(encoding='utf-8-sig'))
    if not log:
        sys.exit('no line of the log was understood')
    got = {}                                                # the service's time -> the delays with which it was shown
    for t, _, _, what, detail in log:
        if what in ('message', 'message-hidden'):
            at, late = detail.split()
            got.setdefault(int(at), []).append((int(late), what))
    lost = twice = slow = hidden = 0
    for n in sorted({s['number'] for s in d['sent']}):
        times = {s['time'] for s in d['sent'] if s['number'] == n}
        shown = [x for t in times for x in got.get(t, [])]
        if not shown and min(times) > now - 60:
            print(f'message {n}: not due yet')
            continue
        lost += not shown
        twice += len(shown) > 1
        slow += bool(shown) and min(shown)[0] > 300
        hidden += any(w == 'message-hidden' for _, w in shown)
        print(f'message {n}: ' + (f'after {min(shown)[0]} s' + (f', shown {len(shown)} times' if len(shown) > 1 else '') if shown else 'LOST'))
    count = lambda w: sum(x[3] == w for x in log)
    print(f'\nlost {lost}, shown twice {twice}, later than 5 minutes {slow}, not allowed to be shown {hidden}')
    print(f'connected {count("opened")} times, connection lost {count("lost")} times, repeats held back {count("repeat")}, starts refused {count("refused")}')
    spans, start = [], None                                 # battery: stretches without the charger
    for x in log + [(now, 0, True, '', '')]:
        if not x[2]:
            start = start or x
            end = x
        elif start:
            spans.append((end[0] - start[0], start[1] - end[1]))
            start = None
    for s, b in spans:
        if s >= 3600:
            print(f'battery: {b} % in {s / 3600:.1f} hours without the charger (the whole phone, not this application alone)')
    quiet = [(b[0] - a_[0], a_[0]) for a_, b in zip(log, log[1:])]
    if quiet:
        s, t = max(quiet)
        print(f'longest time without any line in the log: {s // 60} minutes, from {time.strftime("%H:%M", time.localtime(t))}; 15 to 30 is normal')
    return 1 if lost or twice or hidden else 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='do', required=True)
    n = s.add_parser('new'); n.add_argument('file'); n.add_argument('--server', default='https://ntfy.sh')
    n = s.add_parser('send'); n.add_argument('file'); n.add_argument('--after', default='0'); n.add_argument('--twice', action='store_true')
    n = s.add_parser('judge'); n.add_argument('file'); n.add_argument('log')
    a = p.parse_args(argv)
    return {'new': new, 'send': send, 'judge': judge}[a.do](a)


if __name__ == '__main__':
    sys.exit(main())
