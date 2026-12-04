#!/bin/sh
# tests/https-dirredir/acceptance.sh -- GLON-HTTPS-DIRREDIR-1: CivetWeb's
# directory redirect in the shared Glon HTTPS layer (make https-dirredir-test).
#
# A directory URI without a trailing slash must be redirected with a relative
# Location ("./<segment>/" + "?query"): no host, nothing taken from Host,
# Forwarded or X-Forwarded-Host, the query string preserved, the segment
# percent-encoded as CivetWeb encodes paths.  Checked on the vendored CivetWeb
# with glon_http.c's options (dirredir_server.c), directly and through a TLS
# reverse proxy with a path prefix (proxy.py), in the plain, Glon Languages
# hand-off and digest-auth modes.  A control build of the pristine CivetWeb
# (before the change) must show the defect (https://mydomain.com:PORT/...),
# so the checks are known to detect it.
set -u
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d "${TMPDIR:-/tmp}/glon-dirredir.XXXXXX")
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "  ok: $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL: $1"; }
PRISTINE=${DIRREDIR_PRISTINE:-aaf2bf88}

tests/https-g1/make-cert.sh
CERT=tests/https-g1/.cert/server.pem
LIBS="-lssl -lcrypto -lpthread -ldl -lm"
CWFLAGS="-std=c17 -O2 -w -pthread -DOPENSSL_API_3_0 -DNO_CGI -DNO_CACHING -DNO_SSL_DL -Ithird_party/civetweb ${OPENSSL_CFLAGS:-}"

# the fixed CivetWeb (the tree's) and the pristine one (the control)
echo "== build"
cc $CWFLAGS -c third_party/civetweb/civetweb.c -o "$tmp/civetweb-fixed.o" || { echo "cannot build civetweb"; exit 1; }
cc -std=c17 -O0 -g -Ithird_party/civetweb -o "$tmp/server-fixed" tests/https-dirredir/dirredir_server.c "$tmp/civetweb-fixed.o" $LIBS || exit 1
if git show "$PRISTINE:third_party/civetweb/civetweb.c" > "$tmp/civetweb-pristine.c" 2>/dev/null; then
    cc $CWFLAGS -c "$tmp/civetweb-pristine.c" -o "$tmp/civetweb-pristine.o" \
      && cc -std=c17 -O0 -g -Ithird_party/civetweb -o "$tmp/server-pristine" tests/https-dirredir/dirredir_server.c "$tmp/civetweb-pristine.o" $LIBS \
      || echo "  (control build failed)"
fi

# the document root
D=$tmp/root
mkdir -p "$D/student" "$D/a/b" "$D/café" "$D/x:y"
echo student-index > "$D/student/index.html"
echo ab-index > "$D/a/b/index.html"
echo cafe-index > "$D/café/index.html"
echo xy-index > "$D/x:y/index.html"
echo root-index > "$D/index.html"
# a digest password file for the auth mode: realm = authentication_domain
python3 -c 'import hashlib,sys; print("tester:mydomain.com:" + hashlib.md5(b"tester:mydomain.com:secret").hexdigest())' > "$tmp/htdigest"

freeport() { python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])'; }
start() {  # start BIN MODE [AUTHFILE]: sets PORT, SPID; waits for "ready"
    PORT=$(freeport)
    "$1" "$CERT" "$PORT" "$D" "$2" ${3:-} > "$tmp/server.out" 2> "$tmp/server.err" &
    SPID=$!
    i=0; while [ $i -lt 100 ] && ! grep -q '^ready$' "$tmp/server.out" 2>/dev/null; do sleep 0.1; i=$((i + 1)); done
    grep -q '^ready$' "$tmp/server.out" || { bad "server ($2) did not start: $(cat "$tmp/server.err")"; return 1; }
}
stop() { kill "$SPID" 2>/dev/null; wait "$SPID" 2>/dev/null; }
# head URL [curl args]: status and Location of one request
head_req() {
    u=$1; shift
    curl -k -s -o "$tmp/body" -D "$tmp/hdr" --max-time 10 "$@" "$u"
    # the last response (digest authentication makes two requests)
    STATUS=$(sed -n 's/^HTTP\/[0-9.]* \([0-9]*\).*/\1/p' "$tmp/hdr" | tail -1)
    LOC=$(tr -d '\r' < "$tmp/hdr" | awk '/^HTTP\// { loc = "" } tolower($0) ~ /^location: / { loc = substr($0, 11) } END { print loc }')
}
resolve() { python3 -c 'import sys,urllib.parse; print(urllib.parse.urljoin(sys.argv[1], sys.argv[2]))' "$1" "$2"; }
nohost() { case $1 in *://*|//*|*mydomain*|*evil*|*attacker*|*public.example*) return 1 ;; esac; return 0; }

expect_redirect() {  # expect_redirect LABEL PATH WANT-LOCATION WANT-RESOLVED [curl args]
    lab=$1; p=$2; want=$3; wres=$4; shift 4
    head_req "https://127.0.0.1:$PORT$p" "$@"
    res=$(resolve "https://127.0.0.1:$PORT$p" "$LOC")
    if [ "$STATUS" = 301 ] && [ "$LOC" = "$want" ] && nohost "$LOC" && [ "$res" = "https://127.0.0.1:$PORT$wres" ]; then
        ok "$lab: 301 Location: $LOC (resolves to $wres)"
    else bad "$lab: status $STATUS, Location '$LOC' (want '$want'), resolves to $res"; fi
}

for mode in plain handoff; do
    echo "== $mode mode (fixed CivetWeb)"
    start "$tmp/server-fixed" $mode || continue
    grep -q '^authentication_domain=mydomain.com$' "$tmp/server.out" && grep -q '^enable_auth_domain_check=yes$' "$tmp/server.out" \
      && ok "$mode: authentication_domain and enable_auth_domain_check keep their defaults (mydomain.com, yes)" || bad "$mode: auth-domain options changed: $(cat "$tmp/server.out")"
    expect_redirect "$mode direct" /student ./student/ /student/
    expect_redirect "$mode query" '/student?utm_source=chatgpt.com&a=b%20c&e=%26' './student/?utm_source=chatgpt.com&a=b%20c&e=%26' '/student/?utm_source=chatgpt.com&a=b%20c&e=%26'
    expect_redirect "$mode nested" /a/b ./b/ /a/b/
    expect_redirect "$mode percent-encoded" /caf%C3%A9 ./caf%c3%a9/ /caf%c3%a9/
    expect_redirect "$mode colon in segment" /x:y ./x%3ay/ /x%3ay/
    expect_redirect "$mode hostile Host" '/student?q=1' './student/?q=1' '/student/?q=1' -H 'Host: evil.example'
    expect_redirect "$mode hostile forwarded headers" '/student?q=1' './student/?q=1' '/student/?q=1' \
        -H 'X-Forwarded-Host: attacker.example' -H 'Forwarded: host=attacker.example;proto=http' -H 'X-Forwarded-Proto: http'
    # the existing authentication-domain check on absolute-form targets: only
    # authentication_domain with the listener's port is accepted
    head_req "https://127.0.0.1:$PORT/student" --request-target 'https://evil.example/student'
    [ -z "$STATUS" ] && [ -z "$LOC" ] && ok "$mode absolute-form target naming another host: refused (no response), as before" \
      || bad "$mode absolute-form evil host: status '$STATUS', Location '$LOC'"
    expect_redirect "$mode absolute-form target naming the auth domain" /student ./student/ /student/ --request-target "https://mydomain.com:$PORT/student"
    head_req "https://127.0.0.1:$PORT/student/"
    [ "$STATUS" = 200 ] && grep -q student-index "$tmp/body" && [ -z "$LOC" ] && ok "$mode: /student/ (trailing slash) is served, 200, no redirect" || bad "$mode trailing slash: $STATUS '$LOC'"
    head_req "https://127.0.0.1:$PORT/student/index.html"
    [ "$STATUS" = 200 ] && ok "$mode: a file is served as before (200)" || bad "$mode file: $STATUS"
    if [ $mode = handoff ]; then
        head_req "https://127.0.0.1:$PORT/status"
        [ "$STATUS" = 200 ] && grep -q '^app$' "$tmp/body" && ok "handoff: a path that is not a file stays with the application (200 app)" || bad "handoff app path: $STATUS"
    fi
    if [ $mode = plain ]; then
        echo "== reverse proxy with a path prefix (proxy.py -> plain server)"
        Q=$(freeport)
        python3 tests/https-dirredir/proxy.py "$CERT" "$Q" "$PORT" /app > "$tmp/proxy.out" 2>&1 &
        PPID_=$!
        i=0; while [ $i -lt 100 ] && ! grep -q ready "$tmp/proxy.out" 2>/dev/null; do sleep 0.1; i=$((i + 1)); done
        head_req "https://127.0.0.1:$Q/app/student?utm_source=x"
        [ "$STATUS" = 301 ] && [ "$LOC" = './student/?utm_source=x' ] && nohost "$LOC" \
          && ok "proxied: 301 Location $LOC (no backend or forwarded host)" || bad "proxied redirect: $STATUS '$LOC'"
        final=$(curl -k -s -L --max-time 10 -o "$tmp/pbody" -w '%{http_code} %{url_effective}' "https://127.0.0.1:$Q/app/student?utm_source=x")
        [ "$final" = "200 https://127.0.0.1:$Q/app/student/?utm_source=x" ] && grep -q student-index "$tmp/pbody" \
          && ok "proxied, followed: $final (the prefix /app and the query kept)" || bad "proxied follow: $final"
        kill $PPID_ 2>/dev/null; wait $PPID_ 2>/dev/null
    fi
    stop
done

echo "== auth mode: digest authentication with authentication_domain as the realm"
if start "$tmp/server-fixed" auth "$tmp/htdigest"; then
    head_req "https://127.0.0.1:$PORT/student"
    www=$(tr -d '\r' < "$tmp/hdr" | sed -n 's/^[Ww][Ww][Ww]-[Aa]uthenticate: //p')
    [ "$STATUS" = 401 ] && echo "$www" | grep -q 'realm="mydomain.com"' && [ -z "$LOC" ] \
      && ok "auth: unauthenticated request is 401 with realm \"mydomain.com\" (auth domain unchanged), no redirect" || bad "auth 401: $STATUS '$www' '$LOC'"
    expect_redirect "auth: authenticated directory request" '/student?k=v' './student/?k=v' '/student/?k=v' --digest -u tester:secret
    head_req "https://127.0.0.1:$PORT/student/" --digest -u tester:wrong
    [ "$STATUS" = 401 ] && ok "auth: wrong password still 401" || bad "auth wrong password: $STATUS"
    stop
fi

echo "== control: the pristine CivetWeb ($PRISTINE) shows the defect"
if [ -x "$tmp/server-pristine" ] && start "$tmp/server-pristine" plain; then
    head_req "https://127.0.0.1:$PORT/student?utm_source=chatgpt.com" -H 'Host: canto.example'
    [ "$STATUS" = 301 ] && [ "$LOC" = "https://mydomain.com:$PORT/student/?utm_source=chatgpt.com" ] \
      && ok "control: pristine CivetWeb redirects to $LOC (the advisory's defect, Host ignored): the checks detect it" \
      || bad "control: pristine gave $STATUS '$LOC'"
    head_req "https://127.0.0.1:$PORT/student" --request-target 'https://evil.example/student'
    [ -z "$STATUS" ] && ok "control: pristine refuses an absolute-form target naming another host too (unchanged check)" || bad "control absolute-form: '$STATUS'"
    stop
else bad "control: no pristine build"; fi

echo "GLON_HTTPS_DIRREDIR $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]
