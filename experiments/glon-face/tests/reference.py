"""The same measurements in floating point, written apart from metrics.glon, to test it."""
import numpy as np
NAMES = ['inner', 'outer', 'fis-r', 'fis-l', 'slant-r', 'slant-l', 'nose-w', 'nose-h', 'philtrum', 'mouth', 'face-h/w', 'asym', 'nose-off']
R, L = [0, 1, 5, 9, 12], [3, 2, 6, 10, 13]


def measure(p):
    """p: 14 x 2, pixels.  Lengths in pixels, angles in degrees, the rest plain ratios."""
    p = np.asarray(p, float)
    d = lambda i, j: np.hypot(*(p[i] - p[j]))
    u = (p[L] - p[R]).sum(0); u /= np.hypot(*u)
    v = np.array([-u[1], u[0]])                       # down the face
    o = (p[L] + p[R]).mean(0) / 2
    q = np.stack([(p - o) @ u, (p - o) @ v], 1)       # in the face's own axes
    mirrored = q[L] * [-1, 1]
    slant = lambda i, e, s: np.degrees(np.arctan2(q[i, 1] - q[e, 1], s * (q[e, 0] - q[i, 0])))
    w = d(0, 3)
    return np.array([d(1, 2), w, d(0, 1), d(2, 3), slant(1, 0, -1), slant(2, 3, 1), d(5, 6), d(4, 7), d(7, 8),
                     d(9, 10), d(4, 11) / d(12, 13), np.hypot(*(mirrored - q[R]).T).mean() / w, q[7, 0] / w])
