import sys, json, soundfile as sf
from kokoro_onnx import Kokoro
W, voice, speed, outdir, script = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4], sys.argv[5]
k = Kokoro(f"{W}/models/kokoro-v1.0.onnx", f"{W}/models/voices-v1.0.bin")
FIX = {"tˌeɪʃənˈiːz": "tˌaɪʃɑːnˈiːz", "tˈeɪʃənˈiːz": "tˌaɪʃɑːnˈiːz",   # Taishanese: "tie-shahn-eez"
       "sˈeɪɪp": "sˈeɪ jˈɪp"}                                          # Seyip: "say-yip" (GL-LANG-SEYIP-04)
for item in json.load(open(script)):
    ph = k.tokenizer.phonemize(item["text"], "en-us")
    for a, b in FIX.items(): ph = ph.replace(a, b)
    samples, sr = k.create(ph, voice=voice, speed=speed, lang="en-us", is_phonemes=True)
    sf.write(f"{outdir}/{item['id']}.wav", samples, sr)
    print(item["id"], round(len(samples)/sr,2), "s |", ph[:80])
