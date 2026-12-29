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
   he can dispatch and then explicitly approve in two steps. If a separate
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

Provision the beta Compose stack on a separate host before giving GitHub a beta
key. The current public beta endpoint shares the production VM. Review and
schedule the beta-only routing and data cutover with Daniel. Both stacks need
their pre-provisioned Compose project, database, routing and service configuration.
Verify `beta.api.turnie.re` and `beta.turnie.re` route to the isolated endpoint.
The project names are `turniere-beta` on beta and `turniere` on production.

On each host install `deployment_request.py` and `receive_deployment.py` in
a root-owned, non-writable-by-deploy-user directory such as
`/usr/local/lib/turniere-deploy`. Use a separate `turniere-deploy` SSH account
on each host without Docker group membership. Put the dedicated key in that
account's authorized keys with `restrict,command="..."`. Bind the forced command
to exactly one host-local environment. For example, on beta:

```text
restrict,command="/usr/bin/sudo -n /usr/bin/python3 -I /usr/local/lib/turniere-deploy/receive_deployment.py beta" ssh-ed25519 <beta public key>
```

Grant passwordless sudo for only the exact command and fixed argument shown. The
production host uses its own key and `production` argument. Keep the Compose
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
