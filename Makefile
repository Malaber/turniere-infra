INVENTORY_FILE = -i ansible/inventory

deploy:
	ansible-playbook $(INVENTORY_FILE) ansible/deploy_applications.yml

initial-config.root:
	ansible-playbook -u root $(INVENTORY_FILE) ansible/initial_config.yml

initial-config:
	ansible-playbook $(INVENTORY_FILE) ansible/initial_config.yml
