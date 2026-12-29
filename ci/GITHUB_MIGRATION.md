# GitHub deployment cutover

GitHub Actions runs CI on pull requests and on `main`. A merged change to the beta
`config.env` runs **Deploy beta** automatically after activation. To promote,
open a PR for the production `config.env` using the beta-tested digests. After
review and merge, dispatch **Deploy production** from `main`. Daniel approves
the resulting GitHub environment deployment separately.

Both workflows check out the event commit by SHA. The two
`TURNIERE_*_IMAGE` settings must use
`ghcr.io/malaber/turniere-<component>@sha256:<manifest digest>`. Use the index
digest recorded by the trusted publisher for the tested release. Existing
GitLab tag pins will fail validation until reviewed digest pins replace them.
Backend and frontend publishing can continue independently. Image publication
becomes a beta deployment when its reviewed digest pins land in infra; the
publisher needs no infra deployment token.

## GitHub setup

1. Sanitize the GitLab history before import. A previous import was blocked for
   a historical deploy token, and a Rails encryption key was tracked in
   `local/master.key`. Rotate exposed credentials at the source. Keep a mapping
   of rewritten commit IDs and rescan all transferred refs. Preserve original
   history in GitLab. Verify the default deployment branch is `main`.
2. Require PR review and the CI check on `main`. Create environments named
   `beta` and `production` with deployment branches restricted to `main`.
   Set Malaber as the required reviewer for production and disable administrator
   bypass. If Daniel is the sole operator, leave prevention of self-review off so
   he can dispatch and then explicitly approve in two steps. The workflow
   verifies the live reviewer, branch and bypass settings before SSH. If a separate
   operator can dispatch, enable prevention of self-review.
3. Before adding production credentials, verify a manual dispatch stops at
   **Review deployments**. Use an enabled repository flag and leave credentials
   unset for this test. If GitHub cannot enforce the reviewer, leave the
   production flag and secrets unset and use the existing reviewed local
   `inv deploy-production` entry point after Daniel approves.
4. Use new, distinct environment secrets `BETA_DEPLOY_SSH_KEY` and
   `PRODUCTION_DEPLOY_SSH_KEY`, plus `BETA_DEPLOY_KNOWN_HOSTS` and
   `PRODUCTION_DEPLOY_KNOWN_HOSTS` with host keys verified out of band.
   Set repository variables `BETA_DEPLOY_HOST` and `PRODUCTION_DEPLOY_HOST`.
   Keep the `BETA_DEPLOY_ENABLED` and `PRODUCTION_DEPLOY_ENABLED` repository
   variables unset until the corresponding setup is reviewed and tested.

## Host setup

Use a pre-provisioned Compose project, database, routing and service
configuration for each environment. The project names are `turniere-beta`
and `turniere`. Verify that `beta.api.turnie.re` and `beta.turnie.re` route to
the intended beta stack.

### Shared-host option

The existing host uses a shared Docker daemon and attaches both apps to the
Traefik bridge. A forced command limits the automation account, but the
deployed containers still inherit that network access. The current host
layout needs a reviewed isolation change before beta automation can run:

- Protect deployment directories and control files under root ownership,
  including parent directories. Make both stacks' rendered environment files
  root-only. Keep stack data writable only through the permissions needed by
  its service. Update and test Ansible ownership and manual reconciliation
  alongside this host change so a later run preserves these controls.
- Use a beta-only app/database network and a dedicated ingress path. A reviewed
  option is static beta upstreams through a beta-only reverse proxy boundary,
  removing beta app containers from the shared Traefik bridge. The trusted
  ingress component may reach the beta endpoints, while beta workloads must
  have no route to production containers, production data ports, host
  management or the Docker socket. Keep production and beta service credentials
  independent.
- Apply workload limits for CPU, memory, process count and log/disk growth.
  Prohibit privileged mode, host namespaces, Docker socket mounts, and access
  to production storage. Restrict outbound traffic to the app dependencies
  beta actually needs. Verify from the beta containers that production and
  management endpoints are unreachable and that beta routes still work.
- Keep each receiver pinned to its project and use independent, forced-command
  SSH identities. Verify shell, forwarding, cross-project and unapproved
  arguments cannot reach deployment or Docker. Verify beta failure and resource
  pressure leave production healthy before enabling the beta flag.

This option retains shared kernel, Docker daemon, ingress and host capacity.
Use separate VMs where production must also be isolated from those failure modes.
A separate beta VM needs Docker Compose, a private beta database volume,
sufficient capacity for the current beta workloads, access to the approved
registry, SSH for the dedicated receiver, and an ingress path for both beta
domains. Review routing and database migration before moving beta.

On each host install `deployment_request.py`, `receive_deployment.py` and
`ssh-receiver.sh` in
a root-owned, non-writable-by-deploy-user directory such as
`/usr/local/lib/turniere-deploy`. Use separate `turniere-deploy-beta` and `turniere-deploy-production` SSH
accounts without Docker group membership, including when both are on one host.
Disable password authentication for these accounts and use a root-managed
authorized keys file with only the dedicated key and `restrict,command="..."`. Bind the forced command
to exactly one host-local environment. For example, on beta:

```text
restrict,command="/usr/local/lib/turniere-deploy/ssh-receiver.sh beta" ssh-ed25519 <beta public key>
```

Grant passwordless sudo for only
`/usr/bin/python3 -I /usr/local/lib/turniere-deploy/receive_deployment.py beta`
for the beta account, and the corresponding exact `production` command for
the production account. The
production receiver uses its own key and `production` argument. Keep the Compose
file, service environment, registry access and Docker daemon under trusted
host administration. If GHCR requires authentication, install a host-local
read-only credential. GitHub only sends the two image digests over SSH.

Take the environment's normal database backup before first activation. The
receiver pulls and reconciles the backend and frontend only. The existing
database must be running. Compose and routing changes still use the applicable
reviewed operations playbook. The receiver persists attempted pins in the
Compose `.env`; use the infra commit matching those pins for manual
reconciliation. If a rollout fails after applying pins, inspect the app and
migration state before approving a rollback to a previous digest pair.

## Switching publishers and deployment

Compare active GitLab schedules, downstream triggers and runners against the
candidate GitHub workflows. GitLab's legacy default-branch downstream pipeline
updates pins and deploys to Hetzner, while the independent-deployments branch
has manual target-specific jobs. Leave the live GitLab configuration in place
until Daniel reviews the cutover. At cutover, pause the legacy deployment jobs
and upstream downstream triggers before enabling GitHub deployment. Keep GitLab
image storage accessible for existing deployments and rollback. Activate beta
first with a reviewed beta pin change, verify the site and API, then test the
production approval gate with production credentials still unset. A live
production release needs its own review, dispatch and approval.
