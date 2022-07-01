DC := docker compose -f local/docker-compose.yml --project-name turniere --project-directory .

runserver: generate-compose
	$(DC) pull
	$(DC) up

generate-compose:
	local/generate_docker_compose.sh local/docker-compose.yml.tmpl > local/docker-compose.yml

down:
	$(DC) down --remove-orphans

shell: shell-backend
shell-backend:
	$(DC) exec backend ash

shell-frontend:
	$(DC) exec frontend ash

rails-shell:
	$(DC) exec backend bin/rails console

push-db:
	./local/push_local_db.sh
