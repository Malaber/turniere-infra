"""Run real playbooks with synthetic services inside a fresh, isolated Colima VM."""
from pathlib import Path
import re
import secrets
import shlex
import shutil
import subprocess
import tempfile

import yaml


ROOT = Path(__file__).resolve().parents[1]
STACKS = {"beta": "turniere-beta", "production": "turniere"}
IMAGE = "busybox:1.37.0"


def prepare(root, name, stack, remote):
    # Keep the real Compose project names, networks, ports and volume paths.
    # Only the disposable VM can see them. Never copy or decrypt a real secret.
    dest = root / "servers/host001.turnie.re" / stack
    dest.mkdir(parents=True)
    env = (ROOT / dest.relative_to(root) / "config.env").read_text()
    for component in ("backend", "frontend"):
        tag = f"localhost:5000/{component}:{name}"
        remote("docker", "tag", IMAGE, tag)
        key = f"TURNIERE_{component.upper()}_IMAGE"
        env = re.sub(rf"^{key}=.*$", f"{key}={tag}", env, flags=re.MULTILINE)
    (dest / "config.env").write_text(env)
    (dest / "secret.env").write_text(
        "RAILS_MASTER_KEY=fixture\nPOSTGRES_PASSWORD=fixture\nMAILGUN_API_KEY=fixture\n"
    )

    path = Path("services/docker") / stack / "docker-compose.yml"
    compose = yaml.safe_load((ROOT / path).read_text())
    services = compose["services"]
    services["database"].update(image=IMAGE, command=["sleep", "1d"])
    for component, port in (("backend", 3000), ("frontend", 80)):
        services[component]["command"] = [
            "sh", "-c", "mkdir -p /tmp/web; echo healthy >/tmp/web/healthz; "
            f"echo ok >/tmp/web/index.html; exec httpd -f -p {port} -h /tmp/web",
        ]
    (root / path).parent.mkdir(parents=True)
    (root / path).write_text(yaml.safe_dump(compose))

    path = root / f"ansible/deploy_{name}.yml"
    play, = yaml.safe_load(path.read_text())
    check, = play["post_tasks"]
    port = 4000 if name == "beta" else 3000
    check["delegate_to"] = "{{ inventory_hostname }}"
    check["loop"] = [f"http://127.0.0.1:{port}/healthz", f"http://127.0.0.1:{port+1}/"]
    path.write_text(yaml.safe_dump([play]))
    return dest / "config.env"


def replay(root, profile):
    vm = f"lima-colima-{profile}"
    config = Path.home() / ".colima/_lima" / f"colima-{profile}" / "ssh.config"
    if not re.search(r"^\s*Hostname\s+127\.0\.0\.1$", config.read_text(), re.M | re.I):
        raise RuntimeError("Expected loopback-only VM SSH configuration")

    def remote(*args):
        return subprocess.check_output(
            ["ssh", "-F", str(config), vm, shlex.join(args)], text=True, timeout=120
        ).strip()

    if remote("docker", "info", "--format", "{{.Name}}") != f"colima-{profile}":
        raise RuntimeError("Wrong Docker daemon")
    remote("docker", "pull", IMAGE)
    remote("docker", "network", "create", "traefik_traefik")
    shutil.copytree(ROOT / "ansible", root / "ansible")
    (root / "hosts").write_text(
        f"[hetzner]\nhost001.turnie.re ansible_host={vm} ansible_python_interpreter=/usr/bin/python3\n"
    )
    pins = {name: prepare(root, name, stack, remote) for name, stack in STACKS.items()}

    def apply(name, *, changed):
        result = subprocess.run(
            ["ansible-playbook", "-i", "hosts", "--ssh-common-args", f"-F {shlex.quote(str(config))}",
             f"ansible/deploy_{name}.yml"],
            cwd=root, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300
        )
        if result.returncode:
            print(result.stdout)
            result.check_returncode()
        recap = result.stdout.strip().splitlines()[-1]
        print(name, recap, flush=True)
        if "failed=0" not in recap or ("changed=0" in recap) == changed:
            raise AssertionError(f"Unexpected play recap: {recap}")

    def states():
        names = [f"{s}-{c}" for s in STACKS.values() for c in ("backend", "frontend", "database")]
        output = remote("docker", "inspect", "--format",
                        "{{.Name}} {{.Id}} {{.State.StartedAt}} {{.State.Running}}", *names)
        return dict(line.lstrip("/").split(" ", 1) for line in output.splitlines())

    for name in STACKS:
        apply(name, changed=True)
    before = states()
    for name, stack in STACKS.items():
        remote("sudo", "touch", f"/srv/docker/{stack}/unmanaged.env")
        apply(name, changed=False)
        remote("sudo", "test", "-e", f"/srv/docker/{stack}/unmanaged.env")
        if states() != before:
            raise AssertionError("Reapplying the same deployment restarted a service")

        tag = f"localhost:5000/frontend:{name}-next"
        remote("docker", "tag", IMAGE, tag)
        path = pins[name]
        path.write_text(re.sub(r"^TURNIERE_FRONTEND_IMAGE=.*$", f"TURNIERE_FRONTEND_IMAGE={tag}",
                               path.read_text(), flags=re.MULTILINE))
        apply(name, changed=True)
        current = states()
        if {c for c in before if current[c] != before[c]} != {f"{stack}-frontend"}:
            raise AssertionError("Expected only the selected frontend to change")
        apply(name, changed=False)
        if states() != current:
            raise AssertionError("Reapplying new pins restarted a service")
        before = current

    remote("docker", "stop", "turniere-beta-frontend")
    apply("beta", changed=True)
    after = states()
    if not after["turniere-beta-frontend"].endswith(" true") or any(
        before[c] != after[c] for c in before if c != "turniere-beta-frontend"
    ):
        raise AssertionError("Expected only the stopped service to recover")


if __name__ == "__main__":
    profile = "turniere-test-" + secrets.token_hex(6)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["colima", "start", profile, "--activate=false", "--ssh-config=false",
                        "--mount", "none", "--port-forwarder", "none", "--disk", "4"],
                       check=True, timeout=600)
        try:
            replay(Path(tmp), profile)
        finally:
            subprocess.run(["colima", "delete", profile, "--data", "--force"], check=True, timeout=120)
