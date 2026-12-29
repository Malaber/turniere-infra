"""Host-side forced command. Install with deployment_request.py in a root-owned directory."""
import fcntl
import os
import stat
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

# Python isolated mode excludes the script directory from imports.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from deployment_request import COMPONENTS, PROJECTS, validate_images


DOCKER_ROOT = Path("/srv/docker")


def check_host_files(directory):
    for path in (directory.parent, directory, directory / "docker-compose.yml", directory / ".env"):
        metadata = path.lstat()
        expected_type = stat.S_ISDIR if path in (directory.parent, directory) else stat.S_ISREG
        if not expected_type(metadata.st_mode) or metadata.st_uid != 0 or metadata.st_mode & 0o022:
            raise PermissionError(f"Deployment path must be root-owned and protected: {path}")
        if path.name == ".env" and metadata.st_mode & 0o077:
            raise PermissionError("The deployment environment file must be readable by root only")


def deploy(environment, images):
    images = validate_images(images)
    project = PROJECTS[environment]
    directory = DOCKER_ROOT / project
    check_host_files(directory)
    dotenv = directory / ".env"
    with (directory / ".github-deploy.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        metadata = dotenv.stat()
        lines = dotenv.read_text().splitlines()
        image_settings = {}
        for component, image in zip(COMPONENTS, images):
            prefix = f"TURNIERE_{component.upper()}_IMAGE="
            if sum(line.startswith(prefix) for line in lines) != 1:
                raise ValueError(f"Expected one {component} setting in deployed configuration")
            lines = [prefix + image if line.startswith(prefix) else line for line in lines]
            image_settings[prefix[:-1]] = image

        compose = ["/usr/bin/docker", "compose", "--project-name", project,
                   "--env-file", str(dotenv), "-f", str(directory / "docker-compose.yml")]
        docker_env = {"PATH": "/usr/bin:/bin", "HOME": "/root", **image_settings}
        running = subprocess.check_output(compose + ["ps", "--status", "running", "--services", "database"],
                                          cwd=directory, env=docker_env, text=True)
        if running.strip() != "database":
            raise RuntimeError("The target database must already be running")
        subprocess.run(compose + ["pull", "backend", "frontend"], cwd=directory,
                       env=docker_env, check=True)

        # Keep the attempted pins on disk even if a migration or health check fails.
        with NamedTemporaryFile(mode="w", dir=directory, delete=False) as pending:
            temporary_path = Path(pending.name)
            try:
                pending.write("\n".join(lines) + "\n")
                pending.flush()
                os.fchown(pending.fileno(), metadata.st_uid, metadata.st_gid)
                os.fchmod(pending.fileno(), stat.S_IMODE(metadata.st_mode))
                os.replace(temporary_path, dotenv)
            finally:
                temporary_path.unlink(missing_ok=True)

        subprocess.run(compose + ["up", "-d", "--no-deps", "--wait", "--wait-timeout", "120",
                                  "backend", "frontend"], cwd=directory, env=docker_env, check=True)


if __name__ == "__main__":
    # Bound input before parsing. Digests are the only caller-controlled values.
    deploy(sys.argv[1], sys.stdin.read(512).splitlines())
