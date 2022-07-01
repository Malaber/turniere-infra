#!/bin/bash
set -euo pipefail

# generate docker compose file for running with the same versions as remote
if ! command -v yq >/dev/null; then
    echo "yq missing"
    exit 1
fi

backend_tag=$(yq -r '.turniere.backend.tag' applications/values.yaml)
frontend_tag=$(yq -r '.turniere.frontend.tag' applications/values.yaml)
if [ -z "$backend_tag" ] || [ -z "$frontend_tag" ]; then
    echo "couldn't find backend or frontend tag"
    exit 1
fi

backend_image='registry.gitlab.com/turniere/turniere-frontend/production/commits'
frontend_image='registry.gitlab.com/turniere/turniere-frontend/frontend/commits'

yq -y ".services.backend.image = \"${backend_image}:${backend_tag}\" | .services.frontend.image = \"${frontend_image}:${frontend_tag}\"" scripts/docker-compose.yml
