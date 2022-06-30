#!/bin/bash
set -euo pipefail

dump_path="$(mktemp -d ".")"

# take dump

# restore dump
scp "$dump_path" web01.crapwa.re:
ssh web01.crapwa.re pg_restore -U turniere -d turniere "$(basename "$dump_path")"

# delete dump
rm "$dump_path"
