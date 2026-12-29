# Turnie.re deployments

Beta and production share a VM and Traefik. Each application stack has its own
Compose project, deployment user, config and Vault files, PostgreSQL directory,
ports and image pins. Each command targets exactly one stack.

| Target | Pin command | Apply command | GitLab manual job |
| --- | --- | --- | --- |
| [Beta](https://beta.turnie.re) | `inv beta-pin` | `inv deploy-beta` | `deploy_beta` |
| [Production](https://turnie.re) | `inv production-pin` | `inv deploy-production` | `deploy_production` |
| Onsite Pi | Edit `servers/ergebnisse.fritz.box/turniere/config.env` | `inv deploy-onsite` | Local only |
| Traefik and redirects | Separate Compose files | `inv deploy-shared` | Local only |

The combined `inv deploy` and `inv deploy-hosts` commands have been retired.
Application deploys leave shared routing, other stacks and database promotion
alone. Only run `inv deploy-shared` for shared infrastructure maintenance.
It can interrupt both public sites.

## Setup and validation

Use Python 3.14 and the pinned controller dependencies.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r ci/requirements.txt
inv ci-check
```

`inv ci-check` runs offline pin, isolation and CI tests and syntax checks all
four deployment playbooks plus database promotion. On a Mac with Colima, `inv check-deployments` starts a temporary
VM, runs the playbooks with BusyBox fixtures, verifies unchanged container IDs
and start times on replay, changes each frontend pin and tests stopped-service
recovery. It deletes its own VM on exit. This exercise uses no live secrets.

For local deployment, use SSH access as `dschaedler` with sudo and a Vault
password file at `~/.turniere_ansible_vault_password_file` or set
`TURNIERE_ANSIBLE_VAULT_PASSWORD_FILE` to its path. Hosts need Docker with the
Compose plugin and the external `traefik_traefik` network. On a new VM, bootstrap
with `inv initial-config-root` and set up shared routing first. Initial setup
changes SSH access and uses the full inventory. Review the inventory before use.

## Release one environment

1. Choose two published 40-character commit SHAs from successful GitHub
   `main` jobs. Confirm both GHCR packages are public or grant the target
   Docker user read access. Existing GitLab images stay pinned until explicitly
   replaced. Back up the target database before upgrades with migrations.
2. On a branch, set `BACKEND_SHA` and `FRONTEND_SHA` and run the matching pin
   command. This edits just that target's config. Review the diff, commit and
   merge the pin change. For production, reuse the exact SHAs tested on beta.

   ```sh
   inv beta-pin --backend="$BACKEND_SHA" --frontend="$FRONTEND_SHA"
   git diff -- servers/host001.turnie.re/turniere-beta/config.env
   ```

   For a separate production change, run the following.

   ```sh
   inv production-pin --backend="$BACKEND_SHA" --frontend="$FRONTEND_SHA"
   git diff -- servers/host001.turnie.re/turniere/config.env
   ```

3. Run only the matching manual job on the current GitLab default branch,
   or run the matching apply command locally from the reviewed checkout.
   Local commands use the files on disk. Both remote playbooks verify their own
   website and API health after startup. `--check` previews file and permission
   changes only. It skips assembly, Compose and HTTP checks.

An unchanged deployment keeps running containers in place. Compose pulls missing
images, updates changed services and starts stopped services. The database uses
the existing `./local/database` directory. Rails runs migrations on backend startup.
Revert the affected config commit and reapply to roll back app images. For older
GitLab images the pin commands also accept `--registry=gitlab`. Database recovery
is a separate operation. See [beta testing](BETA_TESTING.md) for score proposals.

## GitLab CI

Merge requests validate only. On the default branch, push and web pipelines
offer two manual jobs with separate environment locks. A stale pipeline fails
before deployment. The legacy upstream trigger no longer updates or deploys
production. Use reviewed pin commits instead. Configure protected **file**
variables `GITLAB_AT_TURNIERE_SSH_PRIVATE_KEY` and
`TURNIERE_ANSIBLE_VAULT_PASSWORD_FILE` for the deployment jobs. Scope each to
the appropriate GitLab environment when using separate credentials.
`TURNIERE_AT_GITLAB_SSH_PRIVATE_KEY` is no longer needed for pushing pins.

## Shared Image Build Pipeline

The shared GitLab image build job in `ci/build_image.yaml` now uses Docker Buildx on
`shell` runners.

Defaults:

- `DOCKER_IMAGE_ENVS` defaults to `production development test`
- `build_image` builds `linux/amd64` only
- `build_image_arm64` builds `linux/arm64` and then publishes multi-arch tags
- each image still defaults to `docker/<env>/Dockerfile`
- branch pipelines run fast amd64 build automatically
- arm64 build is manual and non-blocking on non-default branches
- arm64 build runs automatically on default-branch pushes

Optional variables for repos that use a single multi-stage Dockerfile:

- `DOCKERFILE_PATH`: override the Dockerfile path, for example `Dockerfile`
- `DOCKER_BUILD_TARGETS`: whitespace-separated `env=target` pairs, for example `production=production test=test`

Example:

```yaml
variables:
  DOCKER_IMAGE_ENVS: "production test"
  DOCKERFILE_PATH: "Dockerfile"
  DOCKER_BUILD_TARGETS: "production=production test=test"
```

## GitHub Actions cutover

See [GitHub deployment setup](ci/GITHUB_MIGRATION.md) for automatic beta
deployment from reviewed digest pins and the manual production approval flow.
