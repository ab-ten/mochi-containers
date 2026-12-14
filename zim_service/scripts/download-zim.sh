#!/bin/bash

set -euo pipefail

# Download a ZIM archive and verify its SHA-256 checksum.
# Existing non-empty archives are preserved.
# Failed downloads never become visible as .zim files.
download_zim()
(
  local dest_dir="$1"
  local url="$2"
  local filename="${url##*/}"
  local dest="${dest_dir}/${filename}"
  local tmp=""
  local expected actual checksum

  if [[ "$url" != https://* || "$filename" != *.zim ]]; then
    echo "ERROR: Invalid ZIM URL: $url" >&2
    exit 1
  fi

  if [[ -f "$dest" && -s "$dest" ]]; then
    echo "Skipping existing ZIM: $dest"
    exit 0
  fi

  echo "Retrieving checksum: ${url}.sha256"

  checksum=$(curl --fail --silent --show-error \
    --location --retry 3 \
    "${url}.sha256")

  read -r expected _ <<< "$checksum"

  if [[ ! "$expected" =~ ^[[:xdigit:]]{64}$ ]]; then
    echo "ERROR: Invalid SHA-256 checksum: $url" >&2
    exit 1
  fi

  tmp=$(mktemp "${dest_dir}/.${filename}.part.XXXXXXXX")

  trap 'rm -f -- "$tmp"' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  echo "Downloading: $url"

  curl --fail --location --retry 3 \
    --progress-bar \
    --output "$tmp" \
    "$url"

  echo "Verifying SHA-256: $filename"

  checksum=$(sha256sum -- "$tmp")
  read -r actual _ <<< "$checksum"

  if [[ "${actual,,}" != "${expected,,}" ]]; then
    echo "ERROR: SHA-256 mismatch: $filename" >&2
    exit 1
  fi

  chmod 0644 "$tmp"
  mv -f -- "$tmp" "$dest"

  echo "Installed: $dest"
)

if (( $# < 2 )); then
  echo "Usage: $0 DEST_DIR ZIM_URL [ZIM_URL ...]" >&2
  exit 1
fi

dest_dir="$1"
shift

if [[ ! -d "$dest_dir" || ! -w "$dest_dir" ]]; then
  echo "ERROR: Directory not writable: $dest_dir" >&2
  exit 1
fi

for url in "$@"; do
  download_zim "$dest_dir" "$url"
done
