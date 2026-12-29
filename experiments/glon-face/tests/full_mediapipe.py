"""MediaPipe's own answers for the 100 test faces, to hold detect.py against, and each
face's pose.   python tests/full_mediapipe.py FACES MODEL OUT.npz   (needs mediapipe)"""
import sys
import numpy as np, mediapipe as mp
from mediapipe.tasks import python as P
from mediapipe.tasks.python import vision as V
faces, model, to = sys.argv[1:]
L = V.FaceLandmarker.create_from_options(V.FaceLandmarkerOptions(
    base_options=P.BaseOptions(model_asset_path=model), output_facial_transformation_matrixes=True))
out, mat = np.full((100, 478, 3), np.nan), np.full((100, 4, 4), np.nan)
for k in range(100):
    r = L.detect(mp.Image.create_from_file(f'{faces}/{k:06d}.png'))
    if r.face_landmarks:
        out[k] = [(p.x * 512, p.y * 512, p.z * 512) for p in r.face_landmarks[0]]
        mat[k] = r.facial_transformation_matrixes[0]
np.savez(to, m=out, mat=mat)
