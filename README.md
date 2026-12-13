# PROT-QA

PROT 팀이 함께 쓰는 QA 제보 게시판 + 공유 일정. (Django, SQLite)

## 로컬에서 띄우기

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser   # 운영 관리자 계정
.venv/bin/python manage.py runserver
```

http://127.0.0.1:8000/admin/ 에서 프로젝트(Project)를 만들고, 멤버(Member)로 나를 관리자로 넣은 뒤 http://127.0.0.1:8000 에서 쓴다.

## 멤버 추가

운영 관리자만 `/admin/` 에서 한다. 사용자(User)를 만들고 → Member 에서 프로젝트와 역할(관리자/멤버)을 지정한다.
이름 칸(first name)에 쓴 값이 화면에 보이는 이름이다.

## 디스코드 알림

디스코드 채널 설정 → 연동 → 웹후크로 주소를 만든 뒤, 프로젝트 설정 → 알림 탭에 붙여 넣는다. 무료다.
매일 리마인드 요약은 서버에서 `python manage.py send_digest` 를 5분마다 돌려야 한다 (cron).

## 서버에 올릴 때 (아직 하지 않음)

환경변수 `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `SITE_URL` 을 정하고,
gunicorn + nginx 로 띄우며 `/static/`(`collectstatic`)과 `/media/` 를 nginx 가 내보낸다. 자세한 건 `.env.example`.

## 테스트

```bash
.venv/bin/python manage.py test
```
