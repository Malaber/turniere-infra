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
- `DOCKER_IMAGE_PLATFORMS` defaults to `linux/amd64,linux/arm64`
- each image still defaults to `docker/<env>/Dockerfile`
- image envs build in parallel as separate CI matrix jobs for `production`,
  `development`, and `test`; jobs for envs not listed in `DOCKER_IMAGE_ENVS`
  exit immediately

Optional variables for repos that use a single multi-stage Dockerfile:

- `DOCKERFILE_PATH`: override the Dockerfile path, for example `Dockerfile`
- `DOCKER_BUILD_TARGETS`: whitespace-separated `env=target` pairs, for example `production=production test=test`

Example:

```yaml
variables:
  DOCKER_IMAGE_ENVS: "production test"
  DOCKER_IMAGE_PLATFORMS: "linux/amd64,linux/arm64"
  DOCKERFILE_PATH: "Dockerfile"
  DOCKER_BUILD_TARGETS: "production=production test=test"
```
