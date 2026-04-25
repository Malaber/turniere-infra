from invoke import task
import os

INVENTORY_FILE = "ansible/inventory"
VAULT_PASSWORD_FILE = os.environ.get(
    "TURNIERE_ANSIBLE_VAULT_PASSWORD_FILE",
    "~/.turniere_ansible_vault_password_file",
)

DEFAULT_USER = "dschaedler"
ROOT_USER = "root"

DEPLOY_PLAYBOOK = "ansible/deploy_applications.yml"
INITIAL_CONFIG_PLAYBOOK = "ansible/initial_config.yml"
DUMP_POSTGRES_PLAYBOOK = "ansible/dump_local_postgres_and_push_to_remote.yml"

DB_HOST = "ergebnisse.fritz.box"
DB_PORT = 5432


def ansible_playbook(c, playbook, user=DEFAULT_USER, extra=""):
    c.run(
        f"ansible-playbook -i {INVENTORY_FILE} "
        f"--vault-password-file {VAULT_PASSWORD_FILE} "
        f"-u {user} {playbook} {extra}".strip()
    )


@task
def deploy(c):
    ansible_playbook(c, DEPLOY_PLAYBOOK)


@task
def deploy_hosts(c, hosts):
    ansible_playbook(c, DEPLOY_PLAYBOOK, extra=f'--limit "{hosts}"')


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
