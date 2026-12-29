"""The landmark helper of the Glon face measurement window (app.glon).

    python helper.py PHOTOS --model face_landmarker.task [--work work]

Lists the photographs of a folder, and answers the window's requests: finds the
landmarks (detect.py) and writes an upright copy to show.  It talks through
files in work/, opens no network connection, and stops with Ctrl-C.
"""
import argparse, os, time
from PIL import Image, ImageOps
import detect

HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = ('.png', '.jpg', '.jpeg')
SHOWN = 1600  # the longest side of the copy that is shown


def put(path, text):
    with open(path + '.new', 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    os.replace(path + '.new', path)


def photos(folder):
    return sorted(n for n in os.listdir(folder) if n.lower().endswith(KINDS) and '\n' not in n)


def answer(finder, folder, work, n, name):
    # only names from the list: a request cannot point outside the folder
    if name not in photos(folder):
        return 'error no such photograph\n'
    try:
        img = ImageOps.exif_transpose(Image.open(os.path.join(folder, name))).convert('RGB')
    except (OSError, ValueError, Image.DecompressionBombError):
        return 'error cannot read the photograph\n'
    got = finder.mesh(img)
    if got is None or got[1] < .5:
        return 'error no face found\n'
    small = img.copy()
    small.thumbnail((SHOWN, SHOWN))
    shown = f'shown-{n % 2}.png'  # two in turn: the host keeps a picture by its name
    small.save(os.path.join(work, shown), compress_level=1)
    return f'shown {shown}\n' + detect.marks(img, *got, name)


def main():
    a = argparse.ArgumentParser(description='Answer the face measurement window.')
    a.add_argument('photos'); a.add_argument('--model'); a.add_argument('--work', default=os.path.join(HERE, 'work'))
    a = a.parse_args()
    os.makedirs(a.work, exist_ok=True)
    finder = detect.Detector(a.model)
    path = lambda n: os.path.join(a.work, n)
    seen = None
    print('ready', flush=True)
    while True:
        now = photos(a.photos)
        if now != seen:
            put(path('index.txt'), ''.join(n + '\n' for n in now)); seen = now
        try:
            with open(path('request.txt'), encoding='utf-8') as f:
                n, name = f.readline().rstrip('\n').split(' ', 1)
            os.remove(path('request.txt'))
            put(path('answer.txt'), f'answer {int(n)}\n' + answer(finder, a.photos, a.work, int(n), name))
            with open(path('opened.txt'), 'a', encoding='utf-8') as f:  # when: compare_hand.py times the marking
                f.write(f'{time.time():.1f} {name}\n')
        except (FileNotFoundError, PermissionError):
            pass  # none, or still being written
        except ValueError:
            os.remove(path('request.txt'))
        time.sleep(.05)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
