set -euo pipefail
PORT=59455; NEW=20261216-srs9-pilot-12
for i in 1 2 3; do
smoke_ok=1
[ "$smoke_ok" = "1" ] && { curl -sk --max-time 10 "https://127.0.0.1:$PORT/version.js" | grep -q "$NEW" || { smoke_ok=0; echo "version.js failed"; }; }
[ "$smoke_ok" = "1" ] && { curl -sk --max-time 10 -H "X-Glon-Teacher: 1" "https://127.0.0.1:$PORT/api/teacher/classes" | grep -q "yue-for-mandarin-01" || { smoke_ok=0; echo "classes failed"; }; }
[ "$smoke_ok" = "1" ] && { curl -sk --max-time 10 "https://127.0.0.1:$PORT/courses/mandarin/student/curriculum.json" | grep -q "yue-for-mandarin-01" || { smoke_ok=0; echo "curriculum failed"; }; }
[ "$smoke_ok" = "1" ] && { curl -sk --max-time 10 "https://127.0.0.1:$PORT/courses/mandarin/audio/manifest.json" | grep -q "nar-zh-" || { smoke_ok=0; echo "manifest failed"; }; }
[ "$smoke_ok" = "1" ] && { curl -sk --max-time 10 "https://127.0.0.1:$PORT/student/tutorial.html" | grep -q "$NEW" || { smoke_ok=0; echo "en tutorial failed"; }; }
echo "run $i smoke_ok=$smoke_ok"
done
echo "--- same checks without pipefail:"
set +o pipefail; ok=1
curl -sk --max-time 10 "https://127.0.0.1:$PORT/courses/mandarin/audio/manifest.json" | grep -q "nar-zh-" || ok=0
curl -sk --max-time 10 "https://127.0.0.1:$PORT/courses/mandarin/student/curriculum.json" | grep -q "yue-for-mandarin-01" || ok=0
echo "without pipefail ok=$ok"
