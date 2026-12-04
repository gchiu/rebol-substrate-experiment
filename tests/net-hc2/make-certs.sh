#!/bin/sh
# tests/net-hc2/make-certs.sh DIR -- GPK-2 HC2: a scratch PKI for the HTTPS
# client tests.  Nothing here is trusted outside the tests: the client is
# given ca.pem with --net-ca-file.
#   ca.pem / ca.key           the test CA (trusted by the client)
#   other-ca.pem / .key       a second CA (never trusted)
#   good.pem                  localhost + 127.0.0.1, signed by the test CA
#   wrong-host.pem            other.example only, signed by the test CA
#   self.pem                  localhost, self-signed
#   expired.pem               localhost, signed by the test CA, expired in 2020
#   untrusted.pem             localhost, signed by the other CA
# Each server .pem holds the certificate followed by its key.
set -eu
D=$1
mkdir -p "$D"
cd "$D"
q() { "$@" > /dev/null 2>&1; }

ca() {  # ca NAME SUBJECT
    q openssl req -x509 -newkey rsa:2048 -nodes -keyout "$1.key" -out "$1.pem" \
        -days 30 -subj "/CN=$2" -addext "basicConstraints=critical,CA:TRUE" \
        -addext "keyUsage=critical,keyCertSign,cRLSign"
}
ca ca "Glon HC2 test CA"
ca other-ca "Glon HC2 other CA"

leaf() {  # leaf NAME CA SAN [ca-args...]
    name=$1 issuer=$2 san=$3; shift 3
    q openssl req -newkey rsa:2048 -nodes -keyout "$name.key" -out "$name.csr" -subj "/CN=hc2-$name"
    printf 'subjectAltName=%s\nbasicConstraints=CA:FALSE\nextendedKeyUsage=serverAuth\n' "$san" > "$name.ext"
    q openssl x509 -req -in "$name.csr" -CA "$issuer.pem" -CAkey "$issuer.key" -CAcreateserial \
        -out "$name.crt" -days 30 -extfile "$name.ext" "$@"
    cat "$name.crt" "$name.key" > "$name.pem"
}
leaf good ca "DNS:localhost,IP:127.0.0.1"
leaf wrong-host ca "DNS:other.example"
leaf untrusted other-ca "DNS:localhost,IP:127.0.0.1"

# self-signed localhost
q openssl req -x509 -newkey rsa:2048 -nodes -keyout self.key -out self.crt -days 30 \
    -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
cat self.crt self.key > self.pem

# expired: openssl ca accepts explicit start and end dates
mkdir -p ca-db
: > ca-db/index.txt
echo 1000 > ca-db/serial
cat > ca-db/ca.cnf <<EOF
[ ca ]
default_ca = test
[ test ]
database = $PWD/ca-db/index.txt
serial = $PWD/ca-db/serial
new_certs_dir = $PWD/ca-db
default_md = sha256
policy = any
copy_extensions = none
[ any ]
commonName = supplied
[ ext ]
subjectAltName = DNS:localhost,IP:127.0.0.1
basicConstraints = CA:FALSE
extendedKeyUsage = serverAuth
EOF
q openssl req -newkey rsa:2048 -nodes -keyout expired.key -out expired.csr -subj "/CN=hc2-expired"
q openssl ca -batch -config ca-db/ca.cnf -cert ca.pem -keyfile ca.key -in expired.csr \
    -out expired.crt -startdate 20200101000000Z -enddate 20200201000000Z -extensions ext -notext
cat expired.crt expired.key > expired.pem

for f in good wrong-host self expired untrusted; do test -s "$f.pem"; done
echo "certificates in $D"
