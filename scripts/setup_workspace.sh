#!/usr/bin/env bash
# Re-installs system tools (PostgreSQL + TeX Live) in the Emergent workspace
# if the container was reset, then starts PostgreSQL. Safe to run many times.
set -e
if ! command -v pdflatex >/dev/null || ! command -v xelatex >/dev/null || [ ! -d /usr/lib/postgresql ]; then
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq postgresql texlive-latex-base \
    texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended lmodern texlive-xetex fonts-freefont-ttf
fi
PG_CTL=$(ls /usr/lib/postgresql/*/bin/pg_ctl | tail -1)
PG_BIN=$(dirname "$PG_CTL")
chmod o+x /root
if [ ! -f /root/pgdata/PG_VERSION ]; then
  mkdir -p /root/pgdata && chown postgres:postgres /root/pgdata && chmod 700 /root/pgdata
  su postgres -c "$PG_BIN/initdb -D /root/pgdata -A trust -U postgres"
fi
chown -R postgres:postgres /root/pgdata
su postgres -c "$PG_CTL -D /root/pgdata status" >/dev/null 2>&1 || \
  su postgres -c "$PG_CTL -D /root/pgdata -l /root/pgdata/server.log -o '-k /tmp -p 5432' -w start"
psql -h localhost -U postgres -tc "SELECT 1 FROM pg_roles WHERE rolname='pawcare'" | grep -q 1 || \
  psql -h localhost -U postgres -c "CREATE USER pawcare WITH PASSWORD 'pawcare_dev_pw';"
for DB in pawcare pawcare_test; do
  psql -h localhost -U postgres -tc "SELECT 1 FROM pg_database WHERE datname='$DB'" | grep -q 1 || \
    psql -h localhost -U postgres -c "CREATE DATABASE $DB OWNER pawcare;"
done
echo "PostgreSQL and pdflatex are ready."
