from invoke import task

INVENTORY_FILE = "ansible/inventory"
VAULT_PASSWORD_FILE = "~/.turniere_ansible_vault_password_file"


def ansible_playbook(c, user, playbook, extra=""):
    c.run(
        f"ansible-playbook -i {INVENTORY_FILE} "
        f"--vault-password-file {VAULT_PASSWORD_FILE} "
        f"-u {user} {playbook} {extra}"
    )


@task
def deploy(c):
    ansible_playbook(c, "dschaedler", "ansible/deploy_applications.yml")


@task
def deploy_hosts(c, hosts):
    ansible_playbook(
        c,
        "dschaedler",
        "ansible/deploy_applications.yml",
        f'--limit "{hosts}"',
    )


@task(name="initial-config-root")
def initial_config_root(c):
    ansible_playbook(c, "root", "ansible/initial_config.yml")


@task(name="initial-config")
def initial_config(c):
    ansible_playbook(c, "dschaedler", "ansible/initial_config.yml")


@task(name="dumptruck")
@task(name="dump-local-postgres-and-push-to-remote")
def dump_local_postgres_and_push_to_remote(c):
    ansible_playbook(
        c,
        "dschaedler",
        "ansible/dump_local_postgres_and_push_to_remote.yml",
    )


@task
def encrypt(c, file):
    c.run(
        f"ANSIBLE_VAULT_PASSWORD_FILE={VAULT_PASSWORD_FILE} "
        f"ansible-vault encrypt {file}"
    )


@task(name="tunnel-to-db")
def tunnel_to_db(c):
    c.run("ssh -L 5432:localhost:5432 dschaedler@ergebnisse.fritz.box")
