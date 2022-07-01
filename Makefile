DC=docker-compose -f local/docker-compose.yml --project-name turniere --project-directory .

runserver:
	$(DC) pull
	$(DC) up

down:
	$(DC) down --remove-orphans
