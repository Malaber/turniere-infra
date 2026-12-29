# Beta testing

Follow the [deployment setup](Readme.md#setup-and-validation) once. Run commands
from the infra checkout. Remote beta runs at https://beta.turnie.re and uses
https://beta.api.turnie.re. Its Compose project is `turniere-beta`.

## Release beta

Wait for the GitHub backend and frontend `main` workflows to publish both images.
Use the full commit SHAs of those builds. Pull requests do not publish.
Check the selected images before changing pins.

```sh
docker buildx imagetools inspect "ghcr.io/malaber/turniere-backend:sha-$BACKEND_SHA"
docker buildx imagetools inspect "ghcr.io/malaber/turniere-frontend:sha-$FRONTEND_SHA"
inv beta-pin --backend="$BACKEND_SHA" --frontend="$FRONTEND_SHA"
git diff -- servers/host001.turnie.re/turniere-beta/config.env
```

Commit and review the beta config change. Back up the beta database before
upgrading. After merge, start GitLab's manual `deploy_beta` job or run
`inv deploy-beta` locally from the same commit. Check the [version page](https://beta.turnie.re/version)
after upgrading. The [release guide](Readme.md#release-one-environment)
covers rollback and separate promotion to production.

## Pair the local leader

Run `inv beta-local-up` in the backend checkout, create a local tournament,
then run `inv beta-local-pair --leader-id=<local-tournament-id>`. This creates
a private follower on beta and pushes a snapshot. See the backend
[beta lab guide](https://github.com/Malaber/turniere-backend/blob/main/docs/beta-local.md).
Keep the local leader running to process score proposals.

## Grant a beta test player membership

Use existing, confirmed test accounts on beta. The proposal API intentionally has
no self-enrollment endpoint and canonical snapshots do not copy account identity.
After pairing and the first successful snapshot, get **follower-local** team IDs
from `https://beta.api.turnie.re/tournaments/<follower-id>` (teams array), then run the following in infra.

```sh
inv beta-add-player --follower-id=<id> --team-id=<follower-team-id> --email=<confirmed-beta-account-email>
```

Repeat for the opponent and optionally another teammate. This task executes only
inside `turniere-beta-backend`, checks the tournament is a configured follower,
checks the team belongs to it and checks account confirmation. Repeating it keeps
one membership. It neither creates accounts nor resets passwords. SSH needs
passwordless sudo for `docker exec`. Do not use real
participant data for this beta exercise.
