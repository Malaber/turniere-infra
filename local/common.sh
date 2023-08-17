#!/bin/bash
set -euo pipefail

ssh_turniere01() {
    ssh -p22 core@turniere01.crapwa.re "$@"
}

kubectl_turniere01() {
    ssh_turniere01 "sudo k3s kubectl $*"
}

ssh_web01() {
    ssh -p7798 web01.crapwa.re "$@"
}

docker_compose() {
    docker compose -f local/docker-compose.yml --project-name turniere "$@"
}
