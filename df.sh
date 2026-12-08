#!/usr/bin/env bash
# Usage: ./df.sh build | start [fort] | stop | log | run <dfhack command>
set -euo pipefail
cd "$(dirname "$0")"
NAME=${DF_NAME:-df-agent}  # set DF_NAME to run a second game side by side
case "${1:-}" in
  build) docker build -t df-agent docker ;;
  start) # seccomp=unconfined: DFHack needs a system call Docker blocks by default.
    fort=()
    if [ -n "${2:-}" ]; then
      [ -f "saves/$2/world.sav" ] || { echo "no fort in saves/$2" >&2; exit 1; }
      fort=(-v "$PWD/saves/$2:/fort:ro")
    fi
    docker run -d --name "$NAME" "${fort[@]}" --network none --cpus "${DF_CPUS:-8}" --cpu-shares 512 --memory 6g \
      --security-opt seccomp=unconfined -v "$PWD/scripts:/opt/df/agent:ro" \
      -v "$PWD/blueprints:/opt/df/dfhack-config/blueprints/agent:ro" df-agent ;;
  stop) docker rm -f "$NAME" ;;
  log) docker exec "$NAME" sh -c 'tail -n 30 /opt/df/stdout.log /opt/df/stderr.log /opt/df/df-console.log' ;;
  run) shift; docker exec "$NAME" /opt/df/dfhack-run "$@" ;;
  *) sed -n 2p "$0"; exit 1 ;;
esac
