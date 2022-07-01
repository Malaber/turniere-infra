DC=docker-compose -f local/docker-compose.yml --project-name turniere --project-directory .

runserver:
	$(DC) pull
	$(DC) up

down:
	$(DC) down --remove-orphans

shell: shell-backend
shell-backend:
	$(DC) exec backend ash

shell-frontend:
	$(DC) exec frontend bin/rails console

rails-shell:
	$(DC) exec backend bin/rails console
