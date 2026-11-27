#!/usr/bin/env bash
# Private certificate authority for mutual TLS (mTLS) between edge nodes and the site.
#
#   scripts/mtls.sh site [host ...]   CA (once) + the site's server certificate (localhost and 127.0.0.1 always)
#   scripts/mtls.sh node <node-id>    a client certificate for one edge node (CN = node id)
#
# Files go to data/pki/ (git-ignored, keys 600). Copy ca.crt plus the node's .crt and .key to the edge
# machine; keep ca.key on the site only. Certificates last 825 days.
set -euo pipefail
cd "$(dirname "$0")/.."
PKI=${PKI_DIR:-data/pki}
mkdir -p "$PKI" && chmod 700 "$PKI"

ca() {
  [[ -f $PKI/ca.key ]] && return
  openssl req -x509 -newkey rsa:3072 -nodes -days 825 -subj "/CN=AeroVision 3D private CA" \
    -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" \
    -keyout "$PKI/ca.key" -out "$PKI/ca.crt" 2>/dev/null
  chmod 600 "$PKI/ca.key"
  echo "Created $PKI/ca.crt"
}

issue() {  # name, subject CN, extensions
  local name=$1 cn=$2 ext=$3
  openssl req -newkey rsa:2048 -nodes -subj "/CN=$cn" -keyout "$PKI/$name.key" -out "$PKI/$name.csr" 2>/dev/null
  openssl x509 -req -in "$PKI/$name.csr" -CA "$PKI/ca.crt" -CAkey "$PKI/ca.key" -CAcreateserial \
    -days 825 -sha256 -extfile <(printf '%s\n' "$ext") -out "$PKI/$name.crt" 2>/dev/null
  rm -f "$PKI/$name.csr"
  chmod 600 "$PKI/$name.key"
  echo "Created $PKI/$name.crt and $PKI/$name.key"
}

case "${1:-}" in
  site)
    shift
    ca
    san="DNS:localhost,IP:127.0.0.1"
    for h in "$@"; do
      if [[ $h =~ ^[0-9.]+$ ]]; then san="$san,IP:$h"; else san="$san,DNS:$h"; fi
    done
    issue site "${1:-localhost}" "subjectAltName=$san
extendedKeyUsage=serverAuth
keyUsage=critical,digitalSignature,keyEncipherment"
    ;;
  node)
    [[ -n ${2:-} && $2 =~ ^[A-Za-z0-9._-]{1,64}$ ]] || { echo "usage: $0 node <node-id> (letters, digits, . _ -)"; exit 2; }
    [[ -f $PKI/ca.key ]] || { echo "Run '$0 site' first: it creates the CA."; exit 2; }
    issue "node-$2" "$2" "extendedKeyUsage=clientAuth
keyUsage=critical,digitalSignature,keyEncipherment"
    ;;
  *)
    echo "usage: $0 site [host ...] | node <node-id>"; exit 2 ;;
esac
