#!/usr/bin/env bash
# cm71 SQLite DB 백업.
# 서버가 도는 중에도 안전한 sqlite backup()으로 사본을 만들고, 무결성을 확인한 뒤
# BACKUP_DIR(기본 ~/backups)에 gzip으로 저장한다. KEEP_DAYS(기본 7)일 지난 사본은 지운다.
# 실행: 저장소 루트의 compose.yaml이 있는 서버에서 ./deploy/backup-db.sh
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-$HOME/backups}"
KEEP_DAYS="${KEEP_DAYS:-7}"
NAME="app-$(TZ=Asia/Seoul date +%Y%m%d-%H%M).db"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
cd "$REPO_DIR"

docker compose exec -T backend python -c '
import sqlite3
src = sqlite3.connect("/data/app.db")
dst = sqlite3.connect("/tmp/backup.db")
src.backup(dst)
assert dst.execute("pragma integrity_check").fetchone()[0] == "ok"
dst.close()
'
docker compose cp backend:/tmp/backup.db "$BACKUP_DIR/$NAME"
docker compose exec -T backend rm -f /tmp/backup.db
gzip -f "$BACKUP_DIR/$NAME"
chmod 600 "$BACKUP_DIR/$NAME.gz"
find "$BACKUP_DIR" -name "app-*.db.gz" -mtime +"$KEEP_DAYS" -delete

echo "$(date -Is) ok $NAME.gz $(du -h "$BACKUP_DIR/$NAME.gz" | cut -f1)"
