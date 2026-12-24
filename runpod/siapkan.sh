#!/usr/bin/env bash
# Prepares a fresh Pod (or repairs one). Safe to run again: finished parts are skipped.
#   bash runpod/siapkan.sh
# Replaces `docker compose build` of the recipe: three separate Python environments and the pinned models.
# The container disk is empty after every stop, so finished environments are packed on the network volume.
set -Eeuo pipefail
trap 'echo "GAGAL di siapkan.sh baris $LINENO: $BASH_COMMAND" >&2' ERR
SINI=$(cd "$(dirname "$0")" && pwd); REPO=$(dirname "$SINI")
V=${VOLUME_DIR:-/workspace}
UV_VERSI=0.12.15 UV_SHA256=f97935763c04be3e692460a7aaeaaab8fc3b78fcf8b389da820b38ae7423a638 PY_VERSI=3.12.14
export DEBIAN_FRONTEND=noninteractive UV_PYTHON_INSTALL_DIR=/opt/env/python UV_CACHE_DIR=/tmp/uv UV_LINK_MODE=hardlink
pin(){ python3 -c "import json,sys; print(json.load(open('$REPO/config/pin.json'))[sys.argv[1]][sys.argv[2]])" "$1" "$2"; }
catat(){ echo "$(date -u +%FT%TZ) $*"; }
mkdir -p "$V"/{env,inputs,shared/hf,state,catatan} "$V"/model/{hf,voxcpm/home,voxcpm/hf,quality/home,quality/torch,quality/hf} /opt/env

if ! command -v espeak-ng >/dev/null || ! command -v zstd >/dev/null || ! command -v ffmpeg >/dev/null || ! command -v gcc >/dev/null || ! command -v git >/dev/null; then
  catat "paket sistem"
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends git ca-certificates curl libsndfile1 espeak-ng ffmpeg build-essential zstd rsync python3 >/dev/null
fi
if ! uv --version 2>/dev/null | grep -q "$UV_VERSI"; then
  catat "uv $UV_VERSI"
  mkdir -p /tmp/uv-unduhan
  curl -fsSL --retry 5 --retry-all-errors -o /tmp/uv-unduhan/uv.tgz "https://github.com/astral-sh/uv/releases/download/$UV_VERSI/uv-x86_64-unknown-linux-gnu.tar.gz"
  echo "$UV_SHA256  /tmp/uv-unduhan/uv.tgz" | sha256sum -c --quiet -
  tar -xzf /tmp/uv-unduhan/uv.tgz -C /usr/local/bin --strip-components=1
  hash -r
fi

ambil(){   # folder, repo, commit
  if [ "$(git -C "$1" rev-parse HEAD 2>/dev/null || true)" != "$3" ]; then
    [ ! -e "$1" ] || { [ -d "$1/.git" ] && rm -rf "$1"; }
    git init -q "$1"; git -C "$1" fetch -q --depth 1 "$2" "$3"; git -C "$1" checkout -q FETCH_HEAD
  fi
}
ambil /opt/recipe "$(pin resep repo)" "$(pin resep commit)"
ambil /opt/tiny-voca "$(pin mesin repo)" "$(pin mesin commit)"

tautkan(){ if [ -L "$2" ] || [ ! -e "$2" ]; then ln -sfn "$1" "$2"; else echo "$2 bukan tautan" >&2; exit 1; fi; }
tautkan "$V/model/hf" /opt/hf
tautkan "$V/model/voxcpm" /opt/voxcpm
tautkan "$V/model/quality" /opt/quality
tautkan "$V/inputs" /inputs
python3 "$REPO/scripts/bangun.py"
cp "$REPO/frontend/dist/frontend_id.py" "$V/inputs/frontend_id.py.baru" && mv "$V/inputs/frontend_id.py.baru" "$V/inputs/frontend_id.py"
for k in "$REPO"/config/*/korpus.jsonl; do [ ! -e "$k" ] || cp "$k" "$V/inputs/korpus-$(basename "$(dirname "$k")").jsonl"; done

lingkungan(){   # name, torch index
  local n=$1 kunci arsip
  kunci=$( (cat "$SINI/env/$n".lock; [ ! -f "$SINI/env/$n-nodeps.lock" ] || cat "$SINI/env/$n-nodeps.lock"; echo "$PY_VERSI $(pin mesin commit)") | sha256sum | cut -c1-12)
  arsip="$V/env/$n-$kunci.tar.zst"
  [ "$(cat "/opt/env/$n/.kunci" 2>/dev/null || true)" != "$kunci" ] || return 0
  rm -rf "/opt/env/$n"
  if [ -f "$arsip" ]; then
    catat "membuka $n"; tar -I 'zstd -T0' -xf "$arsip" -C /opt/env
  else
    catat "membangun $n"
    uv venv -q --python "$PY_VERSI" "/opt/env/$n"
    uv pip install -q --python "/opt/env/$n/bin/python" --require-hashes --index-strategy unsafe-best-match \
      --extra-index-url "https://download.pytorch.org/whl/$2" -r "$SINI/env/$n.lock"
    if [ -f "$SINI/env/$n-nodeps.lock" ]; then
      uv pip install -q --python "/opt/env/$n/bin/python" --require-hashes --no-deps -r "$SINI/env/$n-nodeps.lock"
    fi
    [ "$n" != engine ] || uv pip install -q --python "/opt/env/$n/bin/python" --no-deps -e /opt/tiny-voca
    echo "$kunci" > "/opt/env/$n/.kunci"
    uv pip freeze -q --python "/opt/env/$n/bin/python" > "$V/catatan/paket-$n.txt"
    tar -I 'zstd -T0 -3' -cf "$arsip.tmp" -C /opt/env "$n" && mv "$arsip.tmp" "$arsip"
  fi
  catat "$n siap"
}
uv python install -q "$PY_VERSI"          # before the three parallel jobs, which would otherwise race for it
lingkungan engine cu128 & a=$!; lingkungan teacher cu128 & b=$!; lingkungan quality cpu & c=$!
wait $a; wait $b; wait $c

model(){ catat "model $1"; "$2"; touch "$V/model/.$1"; catat "model $1 siap"; }
unduh(){ HF_HUB_OFFLINE=0 HF_HOME=$1 /opt/env/engine/bin/python - "${@:2}" <<'P'
import sys
from huggingface_hub import snapshot_download
repo, revisi, tujuan, pola = sys.argv[1:5]
snapshot_download(repo, revision=revisi, local_dir=tujuan or None, allow_patterns=pola.split(",") if pola else None)
P
}
rujukan(){ mkdir -p "$1/hub/models--${2/\//--}/refs"; echo -n "$3" > "$1/hub/models--${2/\//--}/refs/main"; }   # the Dockerfile's refs/main fix
m_penyelaras(){ unduh /opt/hf "$(pin penyelaras model)" "$(pin penyelaras revision)" "" ""; rujukan /opt/hf "$(pin penyelaras model)" "$(pin penyelaras revision)"
  unduh /opt/hf "$(pin vocos model)" "$(pin vocos revision)" "" ""; rujukan /opt/hf "$(pin vocos model)" "$(pin vocos revision)"; }
m_guru(){ unduh /opt/voxcpm/hf "$(pin guru model)" "$(pin guru revision)" /opt/voxcpm/VoxCPM2 ""; rm -rf /opt/voxcpm/VoxCPM2/.cache; }
m_whisper(){ unduh "$V/shared/hf" "$(pin whisper model)" "$(pin whisper revision)" "" "*.json,*.txt,model.safetensors"; }
m_mutu(){ local e=(env HOME=/opt/quality/home TORCH_HOME=/opt/quality/torch HF_HOME=/opt/quality/hf NUMBA_CACHE_DIR=/tmp/numba /opt/env/quality/bin/python -c)
  "${e[@]}" "import torch; from torchmetrics.functional.audio.dnsmos import deep_noise_suppression_mean_opinion_score as d; d(torch.zeros(16000), 16000, False)"
  "${e[@]}" "import torch; torch.hub.load('tarepan/SpeechMOS:v1.2.0', 'utmos22_strong', trust_repo=True)" >/dev/null
  find /opt/quality/ -type f \( -name '*.onnx' -o -name '*.pt*' \) -exec sha256sum {} + > "$V/catatan/model-quality.sha256"; }
tunggu=()
for m in penyelaras guru whisper mutu; do [ -e "$V/model/.$m" ] || { model $m m_$m & tunggu+=($!); }; done
for t in "${tunggu[@]:-}"; do [ -z "$t" ] || wait "$t"; done
# The two large models are loaded from the Pod's disk. On the volume a loader reads them in small pieces, minutes instead of seconds.
lokal(){ [ -e "/root/model/$2" ] || { mkdir -p /root/model; rm -rf "/root/model/$2.tmp"; cp -a "$1" "/root/model/$2.tmp"; mv "/root/model/$2.tmp" "/root/model/$2"; }; }
lokal /opt/voxcpm/VoxCPM2 VoxCPM2 & a=$!; lokal "$V/shared/hf" whisper & b=$!
wait $a; wait $b

{ echo "waktu $(date -u +%FT%TZ)"; nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null || echo "tanpa GPU"
  espeak-ng --version; ffmpeg -version | head -1; uv --version; echo "vCPU ${RUNPOD_CPU_COUNT:-$(nproc)}"; df -h /dev/shm | tail -1; } > "$V/catatan/mesin.txt" 2>&1
catat "Pod siap"
