TMP := $(shell mktemp)
DC := docker compose -f $(TMP) --project-name turniere --project-directory .
$(shell local/generate_docker_compose.sh > $(TMP))

runserver:
	$(DC) pull
	$(DC) up

down:
	$(DC) down --remove-orphans

shell: shell-backend
shell-backend:
	$(DC) exec backend ash

shell-frontend:
	$(DC) exec frontend ash

rails-shell:
	$(DC) exec backend bin/rails console
