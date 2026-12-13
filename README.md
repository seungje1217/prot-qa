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
