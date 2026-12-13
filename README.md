# PROT-QA

PROT 팀이 함께 쓰는 **QA 제보 게시판 + 공유 일정**. 새 제보·일정이 올라오면 디스코드로 알림이 간다. (Django, SQLite)

## 화면

디자인은 PROT 로고색(주황빛 빨강 `#E25241`)과 짙은 남색 사이드바를 쓴다. 아래 화면의 제보·일정은 캡처용 예시다.

| QA 목록 | 제보 상세 |
|---|---|
| ![QA 목록](docs/screenshots/issue-list.jpg) | ![제보 상세](docs/screenshots/issue-detail.jpg) |

| 공유 일정 | 프로젝트 설정 (디스코드 알림) |
|---|---|
| ![공유 일정](docs/screenshots/calendar.jpg) | ![프로젝트 설정](docs/screenshots/settings.jpg) |

| 로그인 |
|---|
| ![로그인](docs/screenshots/login.jpg) |

색은 `qa/static/qa/app.css` 맨 위 `:root` 의 변수(`--pri`, `--pri-d`, `--pri-l`, `--accent`)에서 한 번에 바꾼다.
탭 아이콘은 `qa/static/qa/favicon.png`, `favicon-32.png`.

## 로컬에서 띄우기

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser   # 운영 관리자 계정
.venv/bin/python manage.py runserver
```

1. http://127.0.0.1:8000/admin/ 에서 로그인해 **프로젝트(Project)** 를 만들고, **멤버(Member)** 로 나를 `관리자` 로 넣는다.
2. http://127.0.0.1:8000 으로 가서 프로젝트 설정 → 카테고리에서 Android·iOS·Web 같은 분류를 추가한다.

테스트: `.venv/bin/python manage.py test`

## 멤버 추가

운영 관리자만 `/admin/` 에서 한다.
1. **사용자(User)** 를 만든다. 아이디와 임시 비밀번호를 정하고, **이름 칸(first name)** 에 화면에 보일 이름을 적는다.
2. **멤버(Member)** 에서 프로젝트와 역할(관리자/멤버)을 지정한다. 이걸 빼먹으면 로그인은 되어도 프로젝트가 보이지 않는다.
3. 팀원에게 주소·아이디·임시 비밀번호를 알려 준다. 팀원은 화면 왼쪽 아래 "비밀번호 변경"에서 직접 바꾼다.

## 디스코드 알림

디스코드 채널 설정 → 연동 → 웹후크 → 새 웹후크 → URL 복사. 프로젝트 설정 → 알림 탭에 붙여 넣고 "알림 켜기"를 체크한다. 무료다.
웹후크 주소는 비밀번호처럼 다룬다 (아는 사람은 누구나 그 채널에 글을 올릴 수 있다). 레포에 넣지 않는다.

| 일이 생기면 | 알림 |
|---|---|
| 새 제보 / 상태 변경 / 담당 지정 / 댓글 | 제보 링크와 함께 |
| 새 일정 / 일정 취소 | 날짜·유형·장소와 함께 |
| 매일 오전 9시 (기본) | 담당자 없는 접수 + 오래 멈춘 확인 중 요약 (없는 날은 안 보냄) |

---

## 서버에 올리는 순서 (아직 하지 않음)

> 아래는 AWS Lightsail(Ubuntu) 한 대에 올리는 순서다. **아직 실제 서버에서 시험해 보지 않았다.** 처음 올릴 때 막히는 곳이 있으면 고쳐서 이 문서에 반영한다.
> 예시 주소는 `qa.prot.co.kr`, 서버 계정은 `ubuntu` 로 적었다. 다르면 바꿔 읽는다.

### 1. 서버 만들기 (AWS 콘솔, 직접)
1. Lightsail → 인스턴스 만들기 → 리전 **서울**, 플랫폼 Linux, 블루프린트 **OS 전용 → Ubuntu 24.04 LTS**.
2. 요금제는 **월 $7 (1GB, IPv4 포함)** 을 추천. (0.5GB 인 월 $5 도 돌지만 여유가 적다. IPv6 전용 요금제는 접속이 안 되는 사람이 생길 수 있어 피한다.)
3. 만든 뒤 **고정 IP(Static IP)** 를 만들어 인스턴스에 연결한다 (요금제에 포함).
4. 네트워킹 → 방화벽에서 **22(SSH), 80(HTTP), 443(HTTPS)** 이 열려 있는지 확인한다.
5. **자동 스냅샷(백업)** 을 켠다. 이 서버의 데이터는 DB 파일과 업로드 이미지뿐이라 스냅샷 한 번이면 통째로 복구된다.

### 2. 도메인 연결
도메인을 관리하는 곳(DNS)에서 `qa.prot.co.kr` 의 **A 레코드** 를 위 고정 IP로 추가한다. 반영되는 데 몇 분~몇 시간 걸린다.

### 3. 서버 접속과 기본 설치
Lightsail 콘솔의 "SSH 연결"로 접속한 뒤:
```bash
sudo apt update && sudo apt install -y python3-venv nginx git certbot python3-certbot-nginx
```

### 4. 코드 받기
레포가 비공개라서 서버가 읽을 수 있는 **배포 키(Deploy key)** 가 필요하다.
```bash
ssh-keygen -t ed25519 -f ~/.ssh/prot-qa -N ""
cat ~/.ssh/prot-qa.pub        # 출력된 한 줄을 복사
```
GitHub `seungje1217/prot-qa` → Settings → Deploy keys → Add deploy key 에 붙여 넣는다 (쓰기 권한은 끈다). 이어서:
```bash
GIT_SSH_COMMAND="ssh -i ~/.ssh/prot-qa -o IdentitiesOnly=yes" git clone git@github.com:seungje1217/prot-qa.git ~/prot-qa
cd ~/prot-qa && git config core.sshCommand "ssh -i ~/.ssh/prot-qa -o IdentitiesOnly=yes"
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

### 5. 환경변수와 데이터 폴더
DB와 업로드 이미지는 **코드 폴더 밖**에 둔다 (코드를 갱신해도 데이터가 남는다).
```bash
sudo mkdir -p /var/lib/prot-qa/media && sudo chown -R ubuntu:ubuntu /var/lib/prot-qa
python3 -c "import secrets;print(secrets.token_urlsafe(50))"    # 나온 값을 아래 SECRET_KEY 에 쓴다
sudo nano /etc/prot-qa.env
```
`/etc/prot-qa.env` 내용 (따옴표 없이):
```
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=위에서 만든 긴 값
DJANGO_ALLOWED_HOSTS=qa.prot.co.kr
SITE_URL=https://qa.prot.co.kr
DJANGO_DB=/var/lib/prot-qa/db.sqlite3
DJANGO_MEDIA=/var/lib/prot-qa/media
```
```bash
sudo chmod 600 /etc/prot-qa.env && sudo chown ubuntu /etc/prot-qa.env
```

### 6. DB 만들기와 관리자 계정
```bash
cd ~/prot-qa && set -a && . /etc/prot-qa.env && set +a
.venv/bin/python manage.py migrate
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python manage.py createsuperuser
```

### 7. 앱을 항상 켜 두기 (systemd)
`sudo nano /etc/systemd/system/prot-qa.service`
```ini
[Unit]
Description=PROT-QA
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/prot-qa
EnvironmentFile=/etc/prot-qa.env
ExecStart=/home/ubuntu/prot-qa/.venv/bin/gunicorn config.wsgi --bind 127.0.0.1:8001 --workers 2
Restart=always

[Install]
WantedBy=multi-user.target
```
```bash
sudo systemctl daemon-reload && sudo systemctl enable --now prot-qa && systemctl status prot-qa --no-pager
```

### 8. 웹서버 (nginx)
`sudo nano /etc/nginx/sites-available/prot-qa`
```nginx
server {
    listen 80;
    server_name qa.prot.co.kr;
    client_max_body_size 100m;          # 이미지 최대 10장(장당 10MB)

    location /static/ { alias /home/ubuntu/prot-qa/staticfiles/; }
    location /media/  { alias /var/lib/prot-qa/media/; }
    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```
```bash
sudo ln -s /etc/nginx/sites-available/prot-qa /etc/nginx/sites-enabled/ && sudo nginx -t && sudo systemctl reload nginx
```
`/home/ubuntu` 를 nginx가 읽지 못하면 `sudo chmod o+x /home/ubuntu` 를 한다.

### 9. HTTPS (무료 인증서)
```bash
sudo certbot --nginx -d qa.prot.co.kr
```
이메일을 묻는 대로 입력하고 HTTP→HTTPS 자동 이동을 선택한다. 인증서는 자동으로 갱신된다.

### 10. 매일 오전 9시 요약 (cron)
5분마다 명령을 돌린다. 설정한 요일·시각이 되면 하루 한 번만 보낸다.
```bash
crontab -e
```
```
*/5 * * * * cd /home/ubuntu/prot-qa && set -a && . /etc/prot-qa.env && set +a && .venv/bin/python manage.py send_digest
```
서버 시간대와 상관없이 앱은 한국 시간(KST)으로 판단한다.

### 11. 마무리 확인
1. https://qa.prot.co.kr/admin/ 에서 프로젝트·멤버를 만든다 ([멤버 추가](#멤버-추가) 참고).
2. 프로젝트 설정 → 카테고리를 추가한다.
3. **서버용 새 디스코드 웹후크**를 만들어 알림 탭에 넣고 "테스트 알림 보내기"를 눌러 본다. (로컬 시험용으로 쓴 웹후크는 지운다.)
4. 제보 하나, 일정 하나를 올려 디스코드에 알림이 오고, 알림 속 링크가 서버 주소로 열리는지 본다.
5. 팀원 계정을 만들어 주소·아이디·임시 비밀번호를 알려 준다.

### 코드를 고친 뒤 서버에 반영하기
```bash
cd ~/prot-qa && git pull && .venv/bin/pip install -r requirements.txt
set -a && . /etc/prot-qa.env && set +a
.venv/bin/python manage.py migrate && .venv/bin/python manage.py collectstatic --noinput
sudo systemctl restart prot-qa
```

### 알아둘 점
- **백업:** 데이터는 `/var/lib/prot-qa/` (DB 파일 + 업로드 이미지)뿐이다. Lightsail 자동 스냅샷으로 충분하다.
- **업로드 이미지 주소:** `/media/…` 는 로그인 없이도 주소를 정확히 알면 열린다 (팀 내부용 QA 스크린샷 기준으로 단순하게 둔 것). 민감한 화면은 올리지 않는다.
- **동시 사용:** SQLite 는 팀원 10명 안팎이 쓰기에 충분하다. 사용자가 크게 늘면 그때 PostgreSQL 로 옮긴다.
- **월 비용:** 서버 $7 + 스냅샷(디스크 40GB 기준 최대 약 $2). 디스코드·HTTPS 인증서는 무료.
