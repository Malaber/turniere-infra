#!/bin/bash
set -euo pipefail
source "$(realpath "$(dirname "$0")/..")/local/common.sh"

dump_path="$(mktemp)"

# take dump
echo "taking database dump"
docker_compose exec database pg_dump --clean -U turniere turniere > "$dump_path"

echo "uploading database dump"
scp -P7798 "$dump_path" web01.crapwa.re:

echo "scaling down backend deployment"
kubectl_turniere01 -n turniere-backend get pods
kubectl_turniere01 -n turniere-backend scale deployment/turniere-backend --replicas=0 --timeout=10m

# restore dump
echo "restoring database dump"
ssh_web01 psql -U turniere -d turniere -f "$(basename "$dump_path")"

# delete dump
rm "$dump_path"
ssh_web01 rm "$(basename "$dump_path")"

echo "scaling up backend"
kubectl_turniere01 -n turniere-backend scale deployment/turniere-backend --replicas=1
