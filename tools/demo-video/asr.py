import sys
from faster_whisper import WhisperModel
m = WhisperModel(sys.argv[1], device="cpu", compute_type="int8", download_root=sys.argv[2])
for f in sys.argv[3:]:
    segs, info = m.transcribe(f, language="en", beam_size=5, word_timestamps=False)
    print(f.split("/")[-1], "|", " ".join(s.text.strip() for s in segs))
