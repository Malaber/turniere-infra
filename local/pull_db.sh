#!/bin/bash
set -euo pipefail
source "$(realpath "$(dirname "$0")/..")/local/common.sh"

if [ -z "$(docker_compose ps -q database)" ]; then
    echo "database has to be running" 1>&2
    exit 1
fi

dump_path="$(mktemp)"

ssh_web01 pg_dump --clean -U turniere turniere > "$dump_path"

docker_compose stop backend
docker_compose cp "$dump_path" database:/tmp/dump.sql 
docker_compose exec database psql -U turniere -d turniere -f /tmp/dump.sql
docker_compose exec database rm /tmp/dump.sql
docker_compose start backend

rm "$dump_path"
