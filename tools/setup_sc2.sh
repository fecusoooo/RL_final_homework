#!/usr/bin/env bash
# Official SC2 4.10 installation for authorized educational AI/ML use only.
# Re-running reuses the verified archive and installed runtime. No game is created.
set -Eeuo pipefail
ROOT=${SC2_PROJECT_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)}
if [[ ! -d "$ROOT/env" || ! -f "$ROOT/tools/setup_sc2.sh" ]]; then
  echo 'Cannot locate project root; invoke /usr/bin/bash tools/setup_sc2.sh or set SC2_PROJECT_ROOT.' >&2
  exit 1
fi
RUNTIME="$ROOT/work/runtime/StarCraftII"
ARCHIVE="$ROOT/work/downloads/sc2-4.10.zip"
RESULTS="$ROOT/results/stage1"
mkdir -p "$RUNTIME" "$(dirname "$ARCHIVE")" "$RESULTS"
LOG="$RESULTS/sc2-install-$(date -u +%Y%m%dT%H%M%SZ).log"
exec > >(tee -a "$LOG") 2>&1
PS4='+ ${BASH_SOURCE}:${LINENO}: '
set -x
trap 'status=$?; echo "SC2_INSTALL_EXIT_STATUS=$status"; exit "$status"' EXIT
URL=https://blzdistsc2-a.akamaihd.net/Linux/SC2.4.10.zip
LICENSE=https://blzdistsc2-a.akamaihd.net/AI_AND_MACHINE_LEARNING_LICENSE.html
EXPECTED_BYTES=4115224017
export SC2PATH="$RUNTIME"
date -u --iso-8601=seconds
uname -a
curl --version
unzip -v
python3 --version
curl --fail --location --silent --show-error --retry 3 "$LICENSE" -o "$RESULTS/sc2-AI_AND_MACHINE_LEARNING_LICENSE.html"
curl --fail --location --silent --show-error --retry 3 https://raw.githubusercontent.com/Blizzard/s2client-proto/master/README.md -o "$RESULTS/sc2-official-README.txt"
curl --fail --location --silent --show-error --retry 3 https://raw.githubusercontent.com/Blizzard/s2client-proto/master/docs/linux.md -o "$RESULTS/sc2-official-linux.txt"
# The public password is the license-acceptance phrase documented by Blizzard.
if [[ ! -f "$ARCHIVE" ]]; then
  curl --fail --location --silent --show-error --retry 5 --retry-delay 5 \
    --connect-timeout 30 --speed-limit 1024 --speed-time 120 \
    --continue-at - --dump-header "$RESULTS/sc2-download-headers.txt" \
    "$URL" --output "$ARCHIVE.part"
  [[ $(stat -c %s "$ARCHIVE.part") -eq $EXPECTED_BYTES ]]
  mv "$ARCHIVE.part" "$ARCHIVE"
fi
[[ $(stat -c %s "$ARCHIVE") -eq $EXPECTED_BYTES ]]
ZIP_SHA=$(sha256sum "$ARCHIVE" | cut -d ' ' -f 1)
printf '%s  %s\n' "$ZIP_SHA" "$ARCHIVE" | tee "$RESULTS/sc2-archive.sha256"
# Blizzard publishes no SHA256 alongside this archive. Local SHA256 identifies
# the HTTPS-downloaded artifact; ZIP CRC testing checks all decompressed members.
if [[ ! -f "$RESULTS/sc2-archive-verified.sha256" ]] || ! grep -qx "$ZIP_SHA" "$RESULTS/sc2-archive-verified.sha256"; then
  unzip -t -P iagreetotheeula "$ARCHIVE" | tee "$RESULTS/sc2-archive-integrity.log"
  printf '%s\n' "$ZIP_SHA" > "$RESULTS/sc2-archive-verified.sha256"
fi
if [[ ! -f "$RUNTIME/.official-4.10-installed" ]]; then
  STAGING="$RUNTIME/.official-extract"
  mkdir -p "$STAGING"
  if [[ ! -f "$STAGING/.extracted" ]]; then
    unzip -n -P iagreetotheeula "$ARCHIVE" -d "$STAGING"
    touch "$STAGING/.extracted"
  fi
  [[ -d "$STAGING/StarCraftII" ]]
  shopt -s dotglob nullglob
  for entry in "$STAGING/StarCraftII"/*; do
    target="$RUNTIME/$(basename "$entry")"
    if [[ -e "$target" ]]; then
      echo "Refusing to overwrite preexisting runtime member: $target" >&2
      exit 1
    fi
    mv "$entry" "$RUNTIME/"
  done
  rmdir "$STAGING/StarCraftII"
  rm "$STAGING/.extracted"
  rmdir "$STAGING"
  printf '%s\n' "$ZIP_SHA" > "$RUNTIME/.official-4.10-installed"
fi
BINARY="$RUNTIME/Versions/Base75689/SC2_x64"
[[ -x "$BINARY" && -d "$RUNTIME/SC2Data" ]]
ldd "$BINARY" | tee "$RESULTS/sc2-ldd.log"
if grep -q 'not found' "$RESULTS/sc2-ldd.log"; then
  echo 'Missing dynamic dependencies; no system packages were changed.' >&2
  exit 1
fi
sha256sum "$BINARY" | tee "$RESULTS/sc2-binary.sha256"
# Exactly one bounded startup probe per invocation, using only the API's HTTP
# websocket upgrade. This neither loads a map nor sends create_game/join_game.
python3 - "$ROOT" "$ZIP_SHA" "$LOG" <<'PY'
import base64
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time

root = Path(sys.argv[1])
runtime = root / 'work/runtime/StarCraftII'
binary = runtime / 'Versions/Base75689/SC2_x64'
results = root / 'results/stage1'
probe_log = results / 'sc2-startup.log'
probe_result = results / 'sc2-startup-result.json'
temp_dir = runtime / 'Temp'
temp_dir.mkdir(exist_ok=True)
with socket.socket() as reservation:
    reservation.bind(('127.0.0.1', 0))
    port = reservation.getsockname()[1]
command = [str(binary), '-listen', '127.0.0.1', '-port', str(port),
           '-displayMode', '0', '-dataDir', str(runtime), '-tempDir', str(temp_dir)]
print('STARTUP_COMMAND=' + json.dumps(command), flush=True)
started = time.monotonic()
result = {'command': command, 'timeout_seconds': 45, 'game_created': False,
          'map_loaded': False, 'success': False}
with probe_log.open('wb') as output:
    process = subprocess.Popen(command, cwd=binary.parent, stdout=output,
                               stderr=subprocess.STDOUT, start_new_session=True)
    try:
        deadline = started + 45
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f'SC2 exited before websocket handshake: {process.returncode}')
            try:
                with socket.create_connection(('127.0.0.1', port), timeout=1) as connection:
                    key = base64.b64encode(os.urandom(16)).decode('ascii')
                    request = (f'GET /sc2api HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n'
                               'Upgrade: websocket\r\nConnection: Upgrade\r\n'
                               f'Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n')
                    connection.sendall(request.encode('ascii'))
                    response = b''
                    while b'\r\n\r\n' not in response:
                        part = connection.recv(4096)
                        if not part:
                            raise RuntimeError('SC2 closed the websocket handshake early')
                        response += part
                    text = response.decode('latin-1')
                    expected = base64.b64encode(hashlib.sha1(
                        (key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode('ascii')
                    ).digest()).decode('ascii')
                    if ' 101 ' not in text.splitlines()[0] or expected not in text:
                        raise RuntimeError('Unexpected websocket handshake: ' + text)
                    result.update(success=True, websocket_response=text,
                                  elapsed_seconds=round(time.monotonic() - started, 3))
                    break
            except (ConnectionRefusedError, TimeoutError, socket.timeout):
                time.sleep(0.2)
        else:
            raise TimeoutError('No websocket handshake within 45 seconds')
    except Exception as error:
        result['error'] = str(error)
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
        result['process_returncode_after_cleanup'] = process.returncode
        result['cleanup'] = 'Process terminated after bounded handshake; no game requested.'
probe_result.write_text(json.dumps(result, indent=2) + '\n')
print(probe_log.read_text(errors='replace'), flush=True)
print(json.dumps(result, indent=2), flush=True)
manifest = {
    'schema_version': 1,
    'installed_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'purpose': 'Educational, noncommercial AI/reinforcement-learning coursework',
    'source_repository': 'https://github.com/Blizzard/s2client-proto',
    'source_url': 'https://blzdistsc2-a.akamaihd.net/Linux/SC2.4.10.zip',
    'linux_instructions_url': 'https://github.com/Blizzard/s2client-proto/blob/master/docs/linux.md',
    'license_url': 'https://blzdistsc2-a.akamaihd.net/AI_AND_MACHINE_LEARNING_LICENSE.html',
    'license_local_copy': str(results / 'sc2-AI_AND_MACHINE_LEARNING_LICENSE.html'),
    'license_acceptance': 'Installation authorized for educational noncommercial AI/ML; official published password used.',
    'version': '4.10.0',
    'build': 75689,
    'SC2PATH': str(runtime),
    'binary': str(binary),
    'binary_sha256': hashlib.sha256(binary.read_bytes()).hexdigest(),
    'archive': str(root / 'work/downloads/sc2-4.10.zip'),
    'archive_bytes': (root / 'work/downloads/sc2-4.10.zip').stat().st_size,
    'archive_sha256': sys.argv[2],
    'integrity': {'method': 'HTTPS official source, exact content length, full ZIP CRC test, local SHA256',
                  'publisher_sha256_available': False,
                  'archive_test_log': str(results / 'sc2-archive-integrity.log')},
    'dependencies': {'ldd_log': str(results / 'sc2-ldd.log'),
                     'extra_library_paths': [], 'system_packages_changed': False},
    'startup_probe': result,
    'startup_log': str(probe_log),
    'installation_log': sys.argv[3],
    'scope': 'No map packs, no gameplay, no training, no paid services, no GPU rendering requested.'
}
(root / 'env/sc2-runtime.json').write_text(json.dumps(manifest, indent=2) + '\n')
if not result['success']:
    raise SystemExit(1)
PY
printf 'SC2PATH=%s\n' "$SC2PATH"
