#!/usr/bin/env bash
set -euo pipefail

# Zero-dependency user-local installer for crispdesk (~/.local/bin/crispdesk)
REPO="${CRISPDESK_REPO:-haonan-ai/crispdesk}"
REF="${CRISPDESK_REF:-main}"
INSTALL_DIR="${HOME}/.local/share/crispdesk-app"
BIN_DIR="${HOME}/.local/bin"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 (>= 3.10) is required." >&2
  exit 1
fi

python3 -c 'import sys; assert sys.version_info >= (3, 10)' 2>/dev/null || {
  echo "Error: Python 3.10 or newer is required." >&2
  exit 1
}

mkdir -p "${INSTALL_DIR}" "${BIN_DIR}"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

if command -v git >/dev/null 2>&1; then
  git clone --depth 1 --branch "${REF}" "https://github.com/${REPO}.git" "${TMP_DIR}/crispdesk"
else
  curl -fsSL "https://github.com/${REPO}/archive/refs/heads/${REF}.tar.gz" | tar -xz -C "${TMP_DIR}"
  mv "${TMP_DIR}"/crispdesk-* "${TMP_DIR}/crispdesk"
fi

rm -rf "${INSTALL_DIR}/src"
cp -r "${TMP_DIR}/crispdesk/src" "${INSTALL_DIR}/src"

cat > "${BIN_DIR}/crispdesk" <<EOF
#!/usr/bin/env python3
import sys
sys.path.insert(0, "${INSTALL_DIR}/src")
from crispdesk.cli import main
raise SystemExit(main())
EOF
chmod +x "${BIN_DIR}/crispdesk"

echo "Installed crispdesk to ${BIN_DIR}/crispdesk"
if [[ ":${PATH}:" != *":${BIN_DIR}:"* ]]; then
  echo "Note: Add ${BIN_DIR} to your PATH, e.g.:"
  echo "  export PATH=\"\${HOME}/.local/bin:\${PATH}\""
fi
echo "Run: crispdesk doctor"
