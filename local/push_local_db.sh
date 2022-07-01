#!/bin/bash
set -euo pipefail

dump_path="$(mktemp)"

# take dump
echo "taking database dump"
docker compose -f local/docker-compose.yml --project-name turniere exec database pg_dump --clean -U turniere turniere > "$dump_path"

echo "uploading database dump"
scp -P7798 "$dump_path" web01.crapwa.re:

echo "scaling down backend deployment"
ssh -p22 core@turniere01.crapwa.re sudo k3s kubectl -n turniere-backend get pods
ssh -p22 core@turniere01.crapwa.re sudo k3s kubectl -n turniere-backend scale deployment/turniere-backend --replicas=0 --timeout=10m

# restore dump
echo "restoring database dump"
ssh -p7798 web01.crapwa.re psql -U turniere -d turniere -f "$(basename "$dump_path")"

# delete dump
rm "$dump_path"
ssh -p7798 web01.crapwa.re rm "$(basename "$dump_path")"

echo "scaling up backend"
ssh -p22 core@turniere01.crapwa.re sudo k3s kubectl -n turniere-backend scale deployment/turniere-backend --replicas=1
