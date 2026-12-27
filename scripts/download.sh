#!/bin/bash
# Fetch YouNiverse (CC BY 4.0, zenodo.org/records/4650046) in resumable parts and verify checksums.
set -euo pipefail
cd "$(dirname "$0")/../data/raw"; mkdir -p parts
B=https://zenodo.org/records/4650046/files; S=200000000
part() { # file index size
  local a=$(( $2 * S )) e=$(( ($2 + 1) * S - 1 )); (( e >= $3 )) && e=$(( $3 - 1 ))
  local p; p=parts/$1.$(printf %04d "$2"); local n=$(( e - a + 1 ))
  for t in 1 2 3 4 5 6; do
    [ "$(stat -f%z "$p" 2>/dev/null || stat -c%s "$p" 2>/dev/null || echo 0)" = "$n" ] && return 0
    curl -sfL --max-time 900 -r "$a-$e" -o "$p" "$B/$1?download=1" || sleep $((t * 5))
  done; echo "part $1 $2 failed" >&2; return 1; }
export -f part; export B S
get() { # file md5
  if [ -f "$1" ]; then echo "$1 present"; return; fi
  local z; z=$(curl -sfIL "$B/$1?download=1" | tr -d '\r' | awk 'tolower($1)=="content-length:"{n=$2} END{print n}')
  seq 0 $(( (z - 1) / S )) | xargs -P 6 -I{} bash -c "part $1 {} $z"
  cat parts/"$1".* > "$1.tmp"
  local m; m=$( (md5 -q "$1.tmp" 2>/dev/null || md5sum "$1.tmp") | cut -d' ' -f1)
  [ "$m" = "$2" ] || { echo "$1 checksum mismatch: $m" >&2; exit 1; }
  mv "$1.tmp" "$1"; rm -f parts/"$1".*; echo "$1 verified"; }
get df_channels_en.tsv.gz aa4d90892aeaae40089b5825c87607c8
get df_timeseries_en.tsv.gz 689cf552e2a2c906ab7e41c01b2a8627
get yt_metadata_en.jsonl.gz 0514b2ee52ffaa2c9c27c539038feb60
echo ALL DONE
