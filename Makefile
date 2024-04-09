deploy:
	ansible-playbook --ask-become-pass -i ansible/inventory ansible/deploy.yml
