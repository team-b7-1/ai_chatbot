# 백엔드 서버 배포 (오라클 VM)

백엔드는 오라클 VM에서 Docker Compose로 돌고, Cloudflare Tunnel이 `https://cm71-api.unbrdn.me`를 VM 안의 `backend:8000`에 연결한다. VM은 바깥에 SSH(22)만 열고, 그것도 관리자 IP만 허용한다.

| 항목 | 값 |
|---|---|
| VM | `cm71-backend`, `VM.Standard.E2.1.Micro` (x86, 메모리 1GB), Ubuntu 24.04 Minimal |
| 코드 위치 | `/home/ubuntu/cm71` (`main` 브랜치. 12/20부터. 그 전에는 `develop`) |
| 설정 | `/home/ubuntu/cm71/.env` (권한 600, 저장소에 올리지 않음) |
| DB | Docker 볼륨 `cm71_backend-data`의 `app.db` |
| 백업 | `/home/ubuntu/backups`, 매일 04:00(KST), 7일 보관 |

## 변경 반영 (main 머지 후)

서버는 `main`을 받는다. `develop`에만 머지된 변경은 `main`에 반영한 뒤에 배포한다.

```bash
ssh ubuntu@<VM IP> 'cd ~/cm71 && git pull -q && docker compose --profile tunnel up --build -d'
```

## VM을 새로 만들 때

1. swap 2GB (메모리 1GB라 필요)
   ```bash
   sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
   echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
   echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-swappiness.conf && sudo sysctl --system
   ```
2. Docker, git
   ```bash
   sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 git
   sudo usermod -aG docker ubuntu   # 다시 접속해야 적용
   ```
3. 코드와 `.env`
   ```bash
   git clone -b main https://github.com/team-b7-1/ai_chatbot.git ~/cm71
   cp ~/cm71/.env.example ~/cm71/.env && chmod 600 ~/cm71/.env
   ```
   `.env`에 `JWT_SECRET_KEY`(`openssl rand -hex 32`), `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `AI_PROVIDER`와 키, `TUNNEL_TOKEN`(Cloudflare 대시보드 Networking > Tunnels > `cm71-api`)을 채운다. 키는 채팅이나 저장소에 붙이지 않는다.
4. 실행
   ```bash
   cd ~/cm71 && docker compose --profile tunnel up --build -d
   curl http://127.0.0.1:8000/api/health
   ```
5. 매일 백업
   ```bash
   sudo cp ~/cm71/deploy/cm71-backup.service ~/cm71/deploy/cm71-backup.timer /etc/systemd/system/
   sudo systemctl daemon-reload && sudo systemctl enable --now cm71-backup.timer
   sudo systemctl start cm71-backup.service && tail -1 ~/backups/backup.log
   ```

## DB 다루기

### 브라우저로 보기 (sqlite-web, 읽기 전용)

평소에는 꺼 두고 볼 때만 켠다. 메모리 약 30MB (상한 128MB). 서버 밖에서는 열리지 않아 SSH 터널로 본다.

```bash
# 1. VM에서 켜기
ssh ubuntu@<VM IP> 'cd ~/cm71 && docker compose --profile dbtool up -d --build dbtool'
# 2. 내 컴퓨터에서 터널 (이 창은 열어 둔다) 후 http://localhost:18080
#    내 컴퓨터 쪽 포트는 18080. 8080은 로컬 개발 도구가 자주 써서 겹친다
ssh -N -L 18080:127.0.0.1:8080 ubuntu@<VM IP>
# 3. 다 보면 끄기
ssh ubuntu@<VM IP> 'cd ~/cm71 && docker compose --profile dbtool stop dbtool'
```

볼륨을 읽기 전용으로 붙여서 화면에서 데이터를 바꿀 수 없다. 사람이 몰리는 시간(시연 등)에는 켜지 않는다.

### 그 밖의 방법

- 조회만: `docker compose exec -T backend python -c "import sqlite3; ..."` (`/data/app.db`)
- 내 컴퓨터로 사본 받기: `~/backups`의 최신 `app-*.db.gz`를 `scp`로 내려받아 `gunzip`
- 복원: `docker compose stop backend` 후 사본을 볼륨의 `app.db`에 덮어쓰고 `docker compose start backend`
- `docker compose down -v`는 볼륨까지 지워 DB가 사라진다. `-v`를 붙이지 않는다.
