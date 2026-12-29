from invoke import task
import os
import shlex
import sys

INVENTORY_FILE = "ansible/inventory"
VAULT_PASSWORD_FILE = os.environ.get(
    "TURNIERE_ANSIBLE_VAULT_PASSWORD_FILE",
    "~/.turniere_ansible_vault_password_file",
)

DEFAULT_USER = "dschaedler"
ROOT_USER = "root"

INITIAL_CONFIG_PLAYBOOK = "ansible/initial_config.yml"
DUMP_POSTGRES_PLAYBOOK = "ansible/dump_local_postgres_and_push_to_remote.yml"

DB_HOST = "ergebnisse.fritz.box"
DB_PORT = 5432


def ansible_playbook(c, playbook, user=DEFAULT_USER, extra=""):
    c.run(
        f"ansible-playbook -i {INVENTORY_FILE} "
        f"--vault-password-file {shlex.quote(os.path.expanduser(VAULT_PASSWORD_FILE))} "
        f"-u {user} {playbook} {extra}".strip()
    )


@task
def deploy_beta(c, check=False):
    """Apply the remote beta stack only."""
    ansible_playbook(c, "ansible/deploy_beta.yml", extra="--check" if check else "")


@task
def deploy_production(c, check=False):
    """Apply the remote production stack only."""
    ansible_playbook(c, "ansible/deploy_production.yml", extra="--check" if check else "")


@task
def deploy_onsite(c, check=False):
    """Apply the onsite stack only."""
    ansible_playbook(c, "ansible/deploy_onsite.yml", extra="--check" if check else "")


@task
def deploy_shared(c, check=False):
    """Maintain the shared reverse proxy and redirect separately from both apps."""
    ansible_playbook(c, "ansible/deploy_shared.yml", extra="--check" if check else "")


@task
def beta_pin(c, backend, frontend, registry="ghcr"):
    """Set reviewed beta image pins without deploying."""
    from ci.pins import pin_images
    pin_images("beta", backend, frontend, registry)


@task
def production_pin(c, backend, frontend, registry="ghcr"):
    """Set reviewed remote production image pins without deploying."""
    from ci.pins import pin_images
    pin_images("production", backend, frontend, registry)


@task
def check_deployments(c):
    """Replay both stacks with synthetic services in a disposable local Colima VM."""
    c.run(f"{shlex.quote(sys.executable)} ci/replay_deployments.py")


@task
def ci_check(c):
    """Run offline validation without host access or Vault credentials."""
    c.run(f"{shlex.quote(sys.executable)} -m unittest discover -s ci -p 'test_*.py'")
    for path in ("ansible/deploy_beta.yml", "ansible/deploy_production.yml",
                 "ansible/deploy_onsite.yml", "ansible/deploy_shared.yml", DUMP_POSTGRES_PLAYBOOK):
        c.run(f"ansible-playbook -i {INVENTORY_FILE} {path} --syntax-check")


@task(name="initial-config-root")
def initial_config_root(c):
    ansible_playbook(c, INITIAL_CONFIG_PLAYBOOK, user=ROOT_USER)


@task(name="initial-config")
def initial_config(c):
    ansible_playbook(c, INITIAL_CONFIG_PLAYBOOK)


@task(name="dumptruck")
@task(name="dump-local-postgres-and-push-to-remote")
def dump_local_postgres_and_push_to_remote(c):
    ansible_playbook(c, DUMP_POSTGRES_PLAYBOOK)


@task
def encrypt(c, file):
    c.run(
        f"ANSIBLE_VAULT_PASSWORD_FILE={VAULT_PASSWORD_FILE} "
        f"ansible-vault encrypt {file}"
    )


@task(name="tunnel-to-db")
def tunnel_to_db(c):
    c.run(f"ssh -L {DB_PORT}:localhost:{DB_PORT} {DEFAULT_USER}@{DB_HOST}")


@task(name="beta-add-player")
def beta_add_player(c, follower_id, team_id, email):
    """Assign an existing confirmed beta account to a team on a read-only follower."""
    import json
    import subprocess
    ids = [int(follower_id), int(team_id)]
    if any(value < 1 for value in ids):
        raise ValueError("Tournament and team IDs must be positive")
    data = {"tournament_id": ids[0], "team_id": ids[1], "email": email.strip().lower()}
    ruby = (
        "require 'json'; a = JSON.parse(STDIN.read); "
        "Tournament.transaction do; t = Tournament.lock.find(a.fetch('tournament_id')); "
        "raise 'Not a configured follower' unless t.sync_accepts_push?; "
        "team = t.teams.find(a.fetch('team_id')); "
        "user = User.where('LOWER(email) = ?', a.fetch('email')).first!; "
        "raise 'Account must be confirmed' unless user.confirmed?; "
        "TeamPlayer.find_or_create_by!(team: team, player: user); "
        "puts 'Beta membership ready'; end"
    )
    subprocess.run([
        "ssh", "dschaedler@host001.turnie.re",
        "sudo -n docker exec -i turniere-beta-backend bundle exec rails runner " + shlex.quote(ruby),
    ], input=json.dumps(data), text=True, check=True)
