#!/usr/bin/env bash
# Deploy the committed HEAD to the mailearn CT (VMID 108) through the Proxmox host.
#   ./deploy/deploy.sh            # refuses if tracked files have uncommitted changes
#   FORCE=1 ./deploy/deploy.sh    # deploy HEAD anyway (uncommitted changes are NOT deployed)
# Never touches the server's .env or data/. Builds the SvelteKit frontend from HEAD if present.
set -euo pipefail
cd "$(dirname "$0")/.."
HOST=${DEPLOY_HOST:-root@proxmox}
RUN=${DEPLOY_RUN:-pct exec 108 --}
DEST=/opt/mailearn

if [ -n "$(git status --porcelain --untracked-files=no)" ] && [ -z "${FORCE:-}" ]; then
  echo "Uncommitted changes in tracked files; commit first (or FORCE=1 to deploy HEAD anyway)." >&2
  exit 1
fi
rev=$(git rev-parse --short HEAD)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
git archive HEAD | tar -x -C "$stage"

if [ -f "$stage/frontend/package.json" ]; then
  echo "building frontend @ $rev"
  (cd "$stage/frontend" && npm ci --silent && npm run build --silent)
  rm -rf "$stage/frontend/node_modules" "$stage/frontend/.svelte-kit"
fi
rm -rf "$stage/research_notes" "$stage/reports" "$stage/tests"
echo "$rev" > "$stage/REVISION"

echo "deploying $rev to $HOST ($RUN)"
tar -C "$stage" -cz . | ssh "$HOST" "$RUN bash -c '
set -euo pipefail
mkdir -p $DEST/data
cd $DEST
# Replace code, keep .env and data/. Empty frontend/build in place rather than deleting it: caddy
# bind-mounts that directory, and a running container keeps serving a deleted one (empty: 404s).
rm -rf mailearn deploy
mkdir -p frontend/build
find frontend/build -mindepth 1 -delete
tar -xz --no-same-owner -C $DEST
install -m 644 deploy/cron.d/mailearn-backup /etc/cron.d/mailearn-backup
mkdir -p frontend/build
[ -f frontend/build/index.html ] || echo \"<p>mailearn frontend not built yet. Unofficial; not affiliated with SEGA.</p>\" > frontend/build/index.html
docker compose up -d --build --remove-orphans
for i in \$(seq 1 30); do
  docker compose exec -T caddy wget -qO- http://localhost/healthz >/dev/null 2>&1 && break
  sleep 1
done
docker compose exec -T caddy wget -qO- http://localhost/healthz && echo
docker compose exec -T caddy wget -qO /dev/null http://localhost/ || { echo \"frontend not served\"; exit 1; }
docker compose ps --format \"{{.Service}}: {{.Status}}\"
echo deployed \$(cat REVISION)
'"
