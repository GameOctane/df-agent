#!/usr/bin/env bash
# Usage: ./df.sh build | start | stop | log | run <dfhack command>
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-}" in
  build) docker build -t df-agent docker ;;
  start) # seccomp=unconfined: DFHack needs a system call Docker blocks by default.
    docker run -d --name df-agent --network none --cpus 4 --memory 6g \
      --security-opt seccomp=unconfined -v "$PWD/scripts:/opt/df/agent:ro" \
      -v "$PWD/blueprints:/opt/df/dfhack-config/blueprints/agent:ro" df-agent ;;
  stop) docker rm -f df-agent ;;
  log) docker exec df-agent sh -c 'tail -n 30 /opt/df/stdout.log /opt/df/stderr.log /opt/df/df-console.log' ;;
  run) shift; docker exec df-agent /opt/df/dfhack-run "$@" ;;
  *) sed -n 2p "$0"; exit 1 ;;
esac
