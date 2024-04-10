INVENTORY_FILE = -i ansible/inventory
TURNIERE_ANSIBLE_VAULT_PASSWORD_FILE ?= ~/.turniere_ansible_vault_password_file
ANSIBLE_VAULT_PASSWORD_FILE = $(TURNIERE_ANSIBLE_VAULT_PASSWORD_FILE)

deploy:
	ansible-playbook $(INVENTORY_FILE) ansible/deploy_applications.yml

initial-config.root:
	ansible-playbook -u root $(INVENTORY_FILE) ansible/initial_config.yml

initial-config:
	ansible-playbook $(INVENTORY_FILE) ansible/initial_config.yml

encrypt.%:
	ansible-vault encrypt $*
