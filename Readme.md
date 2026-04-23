# Turnie.re Infrastructure as Code

## Preparing a server
1. Create a new server with Debian 12
2. Setup the server:
```bash
make initial-config.root
```
This will lock out root, therefore future runs should be done using `make initial-config`.

3. Deploy project files:
```bash
make deploy-applications
```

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
