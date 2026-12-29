#!/bin/sh
set -eu

[ "${SSH_ORIGINAL_COMMAND:-}" = deploy ] || exit 1
case "${1:-}" in
    beta|production) ;;
    *) exit 1 ;;
esac
exec /usr/bin/sudo -n /usr/bin/python3 -I /usr/local/lib/turniere-deploy/receive_deployment.py "$1"
