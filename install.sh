#!/usr/bin/env bash
set -euo pipefail

THEME_NAME="fallout-pipboy"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST_DIR="/usr/share/plymouth/themes/${THEME_NAME}"

SET_DEFAULT=false
SRC_DIR=""

for arg in "$@"; do
  case "$arg" in
    --set-default)
      SET_DEFAULT=true
      ;;
    --help|-h)
      echo "Usage: sudo $0 [THEME_DIR] [--set-default]"
      echo "  THEME_DIR     Path to built fallout-pipboy directory (default: ./build/fallout-pipboy or ./fallout-pipboy)"
      echo "  --set-default Activate theme and rebuild initramfs via plymouth-set-default-theme -R"
      exit 0
      ;;
    *)
      SRC_DIR="$arg"
      ;;
  esac
done

if [[ -z "${SRC_DIR}" ]]; then
  if [[ -f "${SCRIPT_DIR}/build/${THEME_NAME}/${THEME_NAME}.plymouth" ]]; then
    SRC_DIR="${SCRIPT_DIR}/build/${THEME_NAME}"
  elif [[ -f "${SCRIPT_DIR}/${THEME_NAME}/${THEME_NAME}.plymouth" ]]; then
    SRC_DIR="${SCRIPT_DIR}/${THEME_NAME}"
  else
    echo "Built theme not found. Either extract a release tarball or run: python3 scripts/build.py" >&2
    exit 1
  fi
fi

if [[ ! -f "${SRC_DIR}/${THEME_NAME}.plymouth" ]]; then
  echo "Invalid theme directory (missing ${THEME_NAME}.plymouth): ${SRC_DIR}" >&2
  exit 1
fi

if [[ "${EUID}" -ne 0 ]]; then
  echo "Please run with sudo: sudo $0 $*" >&2
  exit 1
fi

echo "Installing ${THEME_NAME} from ${SRC_DIR} to ${DEST_DIR}..."
rm -rf "${DEST_DIR}"
cp -r "${SRC_DIR}" "${DEST_DIR}"
chmod -R a+rX "${DEST_DIR}"

if [[ "${SET_DEFAULT}" == true ]]; then
  if command -v plymouth-set-default-theme >/dev/null 2>&1; then
    echo "Setting ${THEME_NAME} as default Plymouth theme and rebuilding initramfs..."
    plymouth-set-default-theme -R "${THEME_NAME}"
  else
    echo "plymouth-set-default-theme not found."
    echo "Set 'Theme=${THEME_NAME}' in /etc/plymouth/plymouthd.conf and rebuild your initramfs manually."
  fi
else
  echo "Installed! To activate and rebuild initramfs, run:"
  echo "  sudo plymouth-set-default-theme -R ${THEME_NAME}"
fi
