"""로컬에서 화면을 보려고 프로젝트·카테고리·멤버·샘플 제보를 만든다. 계정: admin / admin1234"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from qa.models import Category, Comment, Event, Issue, Member, Project

User = get_user_model()


class Command(BaseCommand):
    def handle(self, *a, **kw):
        admin, _ = User.objects.get_or_create(username="admin", defaults={"first_name": "관리자", "is_staff": True, "is_superuser": True})
        admin.set_password("admin1234")
        admin.save()
        kim, _ = User.objects.get_or_create(username="kim", defaults={"first_name": "김팀원"})
        kim.set_password("kim12345")
        kim.save()
        p, made = Project.objects.get_or_create(name="PROT", defaults={"description": "PROT QA 프로젝트입니다."})
        for u, role in ((admin, "admin"), (kim, "member")):
            Member.objects.get_or_create(project=p, user=u, defaults={"role": role})
        if not made:
            return
        cats = [Category.objects.create(project=p, name=n, color=c) for n, c in
                (("Android", "#16a34a"), ("iOS", "#db2777"), ("Web", "#2563eb"))]
        i = Issue.objects.create(project=p, author=kim, category=cats[1], priority="high",
                                 title="[iOS 앱][버그] 운동 종료 후 위젯이 바로 바뀌지 않아요",
                                 body="운동을 종료해도 홈 화면 위젯이 '운동 중'으로 남아 있어요.",
                                 repro="1. 운동 시작\n2. 운동 종료\n3. 홈 화면 확인", env="iOS 18 / TestFlight")
        Issue.objects.create(project=p, author=admin, category=cats[2], status="checking", assignee=kim,
                             title="[웹][기능 요청] 관리자 목록에서 회원 검색", body="이름과 전화번호로 검색하고 싶어요.")
        Issue.objects.create(project=p, author=kim, category=cats[0], status="done", assignee=admin,
                             title="[안드로이드] 푸시 알림 눌러도 앱이 안 열려요", body="알림을 눌러도 홈으로만 가요.")
        Comment.objects.create(issue=i, author=admin, body="재현했습니다. 확인해 볼게요.")
        t = timezone.localdate()
        Event.objects.create(project=p, title="알파 배포", kind="배포", color="#0f766e", start_date=t, end_date=t, creator=admin)
        Event.objects.create(project=p, title="QA 데이", kind="테스트", color="#d97706", start_date=t, end_date=t.replace(day=min(t.day + 2, 28)), creator=admin)
