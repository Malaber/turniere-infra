# turniere-infra Agent Notes

Ansible + Docker Compose deployment layer for the full Turniere stack.
Manages two environments: onsite Raspberry Pi and remote Hetzner VM.

## Hosts

```ini
[hetzner]
host001.turnie.re          # internet-facing VM; runs Traefik + public HTTPS

[onsite]
ergebnisse.fritz.box       # LAN Raspberry Pi; authoritative event-time host
```

The group `all` covers both hosts.

## Key Files

```
ansible/
  inventory                                   # host groups (see above)
  deploy_applications.yml                     # main deploy playbook
  dump_local_postgres_and_push_to_remote.yml  # DB promotion playbook
  initial_config.yml                          # one-time host setup
  tasks/
    build_turniere.yml              # builds Docker images on the onsite host
    deploy_turniere.yml             # copies env + compose, does docker compose up
    deploy_traefik.yml              # Traefik on hetzner only
    deploy_turniere-beta.yml        # beta stack on hetzner only
    deploy_redirect.yml             # HTTP→HTTPS redirect on hetzner only
    dump_postgres.yml               # pg_dump locally
    push_postgres_dump.yml          # rsync dump to remote, restore there
    ...

services/docker/turniere/
  docker-compose.yml          # canonical compose definition for all four services
```

## Main Deploy Playbook

`ansible/deploy_applications.yml` runs three plays in order:

1. **onsite only** – `build_turniere.yml`: builds Docker images from the three
   app repo checkouts on the Raspberry Pi itself.
2. **all hosts** – `deploy_turniere.yml`: copies env files and the compose file,
   then runs `docker compose up --force-recreate -d`.
3. **hetzner only** – deploys beta stack, Traefik, and redirect service.

## Compose Services

`services/docker/turniere/docker-compose.yml` defines four services:

| service | image | port | network |
|---|---|---|---|
| `backend` | `turniere-backend` production image | `$LOCAL_BACKEND_PORT:3000` | `infra`, `match`, `traefik_traefik` |
| `frontend` | `turniere-frontend` production image | `$LOCAL_FRONTEND_PORT:80` | `traefik_traefik` |
| `database` | `postgres:16-alpine` | `127.0.0.1:5432:5432` | `infra` |
| `match` | `turniere-match` production image | `$LOCAL_MATCH_PORT:7070` | `match` |

The `match` service communicates with `backend` via the `match` bridge network
using the service name `backend` (→ `http://backend:3000`).

Traefik labels on `backend` and `frontend` expose:
- `api.turnie.re` → backend (HTTPS, Let's Encrypt)
- `turnie.re` → frontend (HTTPS, Let's Encrypt)

The `match_config.yaml` for the match container is volume-mounted per host
from the deploy task; it is **not** committed to this repo (it contains creds).

## Environment Variables Required Per Host

Set via host-specific `.env` files that the deploy task copies into place:

| var | used by |
|---|---|
| `TURNIERE_BACKEND_CONTAINER_VERSION` | compose `backend` image tag |
| `TURNIERE_FRONTEND_CONTAINER_VERSION` | compose `frontend` image tag |
| `TURNIERE_MATCH_CONTAINER_VERSION` | compose `match` image tag |
| `RAILS_MASTER_KEY` | backend Rails credentials |
| `POSTGRES_PASSWORD` | backend + database |
| `MAILGUN_API_KEY` / `MAILGUN_DOMAIN` | backend mailer |
| `TURNIERE_API_URL` | frontend (points to backend) |
| `LOCAL_BACKEND_PORT` / `LOCAL_FRONTEND_PORT` / `LOCAL_MATCH_PORT` | host-port bindings |

## Database Promotion (onsite → remote)

`ansible/dump_local_postgres_and_push_to_remote.yml` runs two tasks:

1. `dump_postgres.yml` on onsite: `pg_dump` into `db_dump/`
2. `push_postgres_dump.yml` on hetzner: rsync the dump, restore into remote Postgres

Use this before a tournament goes live or when you want remote viewers to start
with up-to-date data rather than an empty database.

## Makefile

`Makefile` documents the most common operator commands:

```sh
make deploy          # ansible-playbook deploy_applications.yml
make push-db         # ansible-playbook dump_local_postgres_and_push_to_remote.yml
```

Check the Makefile for the exact ansible-playbook invocations (inventory path,
vault password, etc.) before running commands manually.

## What Matters During a Rewrite

- Images are built **on the onsite host** from source checkouts, not pulled from
  a registry. This is intentional due to Raspberry Pi architecture (ARM).
- The `match` service has no Traefik label; it is only accessible on the host
  port and via the `match` Docker network (not exposed to the internet).
- The `traefik_traefik` network is **external** and must already exist on the
  hetzner host before deploying the turniere stack.
- Per-host env files and `match_config.yaml` are the only mechanism for
  environment differentiation; there is no Ansible Vault-encrypted variable
  file in this repo currently.
