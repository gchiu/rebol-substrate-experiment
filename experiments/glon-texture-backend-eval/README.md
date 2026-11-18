# GCS texture-backend evaluation

Investigation branch for comparing Farbrausch OpenKTG and W3TEXLIB with the
existing GCS-5 custom texture graphs. See `REPORT.md`.

No production texture backend is included. GCS-5 remains on its own branch at
`476163f`.

## Reproduce OpenKTG probe

```sh
git clone https://github.com/farbrausch/fr_public.git /tmp/fr_public
cmake -S /tmp/fr_public/ktg -B /tmp/ktg-build -DCMAKE_BUILD_TYPE=Release
cmake --build /tmp/ktg-build -j2

# native image probe
g++ -O2 -std=c++11 -I /tmp/fr_public/ktg probe/ktg_images.cpp \
  /tmp/ktg-build/libOpenKTG.a -lm -o /tmp/ktg_images
mkdir -p evidence && (cd . && /tmp/ktg_images)

# C ABI probe
g++ -O2 -std=c++11 -I /tmp/fr_public/ktg -c probe/ktg_c_adapter.cpp -o /tmp/ktg_c_adapter.o
gcc -O2 -c probe/probe_main.c -o /tmp/probe_main.o
g++ /tmp/ktg_c_adapter.o /tmp/probe_main.o /tmp/ktg-build/libOpenKTG.a -lm -o /tmp/probe_c
/tmp/probe_c
```
