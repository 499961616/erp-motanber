FROM mysql:8.4

COPY sql/*.sql /docker-entrypoint-initdb.d/
