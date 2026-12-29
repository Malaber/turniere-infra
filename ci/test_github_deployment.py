import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from deployment_request import validate_images
from receive_deployment import check_host_files, deploy

IMAGES = [f"ghcr.io/malaber/turniere-{component}@sha256:{digit * 64}"
          for component, digit in (("backend", "1"), ("frontend", "2"))]


class DeploymentTests(unittest.TestCase):
    def test_digest_check_rejects_tags_wrong_packages_and_extra_input(self):
        for inputs in ([IMAGES[0].split("@")[0] + ":latest", IMAGES[1]],
                       IMAGES[::-1], IMAGES + ["extra"]):
            with self.subTest(inputs=inputs), self.assertRaises(ValueError):
                validate_images(inputs)

    def test_receiver_changes_only_beta_image_pins(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            beta = root / "turniere-beta"
            beta.mkdir()
            env_file = beta / ".env"
            env_file.write_text("TURNIERE_BACKEND_IMAGE=old\nTURNIERE_FRONTEND_IMAGE=old\nSECRET=test\n")
            production = root / "turniere"
            production.mkdir()
            prod_file = production / ".env"
            prod_file.write_text("production\n")
            with patch("receive_deployment.DOCKER_ROOT", root), \
                 patch("receive_deployment.check_host_files"), \
                 patch("receive_deployment.subprocess.check_output", return_value="database\n"), \
                 patch("receive_deployment.subprocess.run") as docker:
                deploy("beta", IMAGES)
            self.assertEqual(env_file.read_text(),
                             f"TURNIERE_BACKEND_IMAGE={IMAGES[0]}\n"
                             f"TURNIERE_FRONTEND_IMAGE={IMAGES[1]}\nSECRET=test\n")
            self.assertEqual(prod_file.read_text(), "production\n")
            for attempt in docker.call_args_list:
                command = attempt.args[0]
                self.assertEqual(command[command.index("--project-name") + 1], "turniere-beta")
                self.assertEqual(command[-2:], ["backend", "frontend"])

    def test_receiver_rejects_readable_env_and_symlinked_compose(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root / "turniere-beta"
            project.mkdir()
            env = project / ".env"
            env.touch(mode=0o644)
            compose = project / "docker-compose.yml"
            compose.touch()
            real_lstat = Path.lstat

            def as_root(path):
                metadata = real_lstat(path)
                return os.stat_result((metadata.st_mode, metadata.st_ino, metadata.st_dev,
                                       metadata.st_nlink, 0, *metadata[5:]))

            with patch.object(Path, "lstat", as_root):
                with self.assertRaisesRegex(PermissionError, "readable by root only"):
                    check_host_files(project)
                env.chmod(0o600)
                check_host_files(project)
                compose.unlink()
                compose.symlink_to(env)
                with self.assertRaisesRegex(PermissionError, "docker-compose.yml"):
                    check_host_files(project)

    def test_forced_command_rejects_other_ssh_requests(self):
        receiver = Path(__file__).with_name("ssh-receiver.sh").resolve()
        for command in ("", "sh", "deploy production"):
            with self.subTest(command=command):
                result = subprocess.run(["sh", str(receiver), "beta"], capture_output=True,
                                        env={**os.environ, "SSH_ORIGINAL_COMMAND": command})
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stderr, b"")

    def test_ssh_entrypoint_sends_only_beta_pins(self):
        script = Path(__file__).with_name("ssh-deploy.sh").resolve()
        request = Path(__file__).with_name("deployment_request.py").resolve()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            beta = root / "servers/host001.turnie.re/turniere-beta"
            beta.mkdir(parents=True)
            (beta / "config.env").write_text(f"TURNIERE_BACKEND_IMAGE={IMAGES[0]}\n"
                                            f"TURNIERE_FRONTEND_IMAGE={IMAGES[1]}\n")
            (root / "ci").mkdir()
            (root / "ci/deployment_request.py").symlink_to(request)
            ssh = root / "ssh"
            ssh.write_text('#!/bin/sh\nprintf "%s\\n" "$@" >&2\ncat\n')
            ssh.chmod(0o700)
            result = subprocess.run(["bash", str(script), "beta"], cwd=root,
                                    text=True, capture_output=True, check=True,
                                    env={**os.environ, "PATH": f"{root}:{os.environ['PATH']}",
                                         "DEPLOY_HOST": "beta.example.org", "DEPLOY_SSH_KEY": "test-key",
                                         "DEPLOY_KNOWN_HOSTS": "test-host-key"})
            self.assertEqual(result.stdout.splitlines(), IMAGES)
            self.assertIn("turniere-deploy-beta@beta.example.org", result.stderr.splitlines())
            self.assertIn("StrictHostKeyChecking=yes", result.stderr.splitlines())
