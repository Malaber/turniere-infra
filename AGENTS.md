# turniere-infra Agent Notes

Ansible + Docker Compose deployment layer for the full Turniere stack.
Manages independent beta, production and onsite deployments.

## Hosts

```ini
[hetzner]
host001.turnie.re          # internet-facing VM; runs Traefik + public HTTPS

[onsite]
ergebnisse.fritz.box       # LAN Raspberry Pi; authoritative event-time host
```

The group `all` covers both hosts.

## Deployments

See [Readme.md](Readme.md) and [BETA_TESTING.md](BETA_TESTING.md). Use one
explicit target at a time. Pin commits and deployments are separate operations.

- `inv beta-pin` and `inv deploy-beta` target only the remote `turniere-beta` project.
- `inv production-pin` and `inv deploy-production` target only remote `turniere`.
- `inv deploy-onsite` targets the Pi. It has a separate config file.
- `inv deploy-shared` maintains shared routing and can interrupt both remote stacks.
- `inv ci-check` runs offline checks. `inv check-deployments` uses disposable Colima.

Each project has its own backend, frontend and database. Preserve existing
Compose project names, local database directories, API URLs and listen ports.
Use full image references in each host's `config.env` and keep Vault-protected
`secret.env` files out of logs. Mission Control replaces the former match service.

## Database Promotion (onsite → remote)

`ansible/dump_local_postgres_and_push_to_remote.yml` runs two tasks:

1. `dump_postgres.yml` on onsite: `pg_dump` into `db_dump/`
2. `push_postgres_dump.yml` on hetzner: rsync the dump, restore into remote Postgres

Use this before a tournament goes live or when you want remote viewers to start
with up-to-date data rather than an empty database.
