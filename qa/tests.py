from datetime import date, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone

from .models import Category, Issue, Member, Project

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


class Smoke(TestCase):
    def setUp(self):
        U = get_user_model()
        self.me = U.objects.create_user("a", password="pw123456", first_name="에이")
        self.out = U.objects.create_user("b", password="pw123456")
        self.p = Project.objects.create(name="P")
        Member.objects.create(project=self.p, user=self.me, role="admin")
        self.cat = Category.objects.create(project=self.p, name="Web")
        self.client.force_login(self.me)

    def test_flow(self):
        pid = self.p.pk
        r = self.client.post(f"/projects/{pid}/issues/new/", {"deadline": "2026-12-31",
            "category": self.cat.pk, "title": "제목", "body": "내용", "priority": "high",
            "images": SimpleUploadedFile("a.png", PNG, "image/png")})
        i = Issue.objects.get()
        self.assertEqual((i.number, i.attachments.count()), (1, 1))
        for url in (f"/", f"/projects/{pid}/", f"/projects/{pid}/?s=todo&q=제", f"/issues/{i.pk}/", f"/issues/{i.pk}/edit/",
                    f"/projects/{pid}/calendar/", f"/projects/{pid}/calendar/?view=list&month=2026-12", f"/projects/{pid}/calendar/new/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        for t in ("members", "categories", "notifications", "general"):
            self.assertEqual(self.client.get(f"/projects/{pid}/settings/?tab={t}").status_code, 200, t)
        self.client.post(f"/issues/{i.pk}/action/", {"action": "claim"})
        self.client.post(f"/issues/{i.pk}/comment/", {"body": "댓글"})
        i.refresh_from_db()
        self.assertEqual((i.status, i.assignee, i.comments.count()), ("checking", self.me, 1))
        self.client.post(f"/projects/{pid}/calendar/new/", {"title": "배포", "start_date": "2026-12-20", "all_day": "on", "color": "#0f766e"})
        self.assertEqual(self.p.events.get().end_date, date(2026, 12, 20))

    def test_rules(self):
        # 멤버가 아니면 404, 이미지가 아닌 파일은 거부, 디스코드 주소가 아니면 저장 안 함
        self.client.force_login(self.out)
        self.assertEqual(self.client.get(f"/projects/{self.p.pk}/").status_code, 404)
        self.client.force_login(self.me)
        self.client.post(f"/projects/{self.p.pk}/issues/new/", {"deadline": "2026-12-31",
            "category": self.cat.pk, "title": "t", "body": "b", "priority": "low",
            "images": SimpleUploadedFile("a.png", b"not an image", "image/png")})
        self.assertEqual(Issue.objects.get().attachments.count(), 0)
        self.client.post(f"/projects/{self.p.pk}/settings/?tab=notifications", {"do": "notify_save", "webhook_url": "http://127.0.0.1/x"})
        self.assertEqual(self.p.notify.webhook_url, "")

    def test_media_needs_login(self):
        self.client.logout()
        self.assertEqual(self.client.get("/media/issues/a.png").status_code, 302)

    def test_discord(self):
        url = "https://discord.com/api/webhooks/123/abc-DEF"
        self.client.post(f"/projects/{self.p.pk}/settings/?tab=notifications", {"do": "notify_save", "webhook_url": url, "enabled": "on"})
        with mock.patch("qa.notify.post") as post:
            self.client.post(f"/projects/{self.p.pk}/issues/new/", {"deadline": "2026-12-31", "category": self.cat.pk, "title": "t", "body": "b", "priority": "low"})
        self.assertEqual(post.call_args[0][0], url)
        self.assertEqual(self.p.notifications.get().state, "sent")
        with mock.patch("qa.notify.post") as post:
            self.client.post(f"/projects/{self.p.pk}/calendar/new/", {"title": "배포", "start_date": "2026-12-20", "all_day": "on"})
            e = self.p.events.get()
            self.client.post(f"/projects/{self.p.pk}/calendar/{e.pk}/cancel/")
        self.assertEqual(post.call_count, 2)  # 새 일정 + 취소
        self.assertIn("배포", post.call_args_list[0][0][1]["embeds"][0]["title"])


class More(TestCase):
    def setUp(self):
        U = get_user_model()
        self.me = U.objects.create_user("a", password="pw123456", first_name="에이")
        self.p = Project.objects.create(name="P")
        Member.objects.create(project=self.p, user=self.me, role="admin")
        self.cat = Category.objects.create(project=self.p, name="Web")
        self.i = Issue.objects.create(project=self.p, author=self.me, category=self.cat, title="t", body="b")
        self.client.force_login(self.me)

    def test_actions_and_settings(self):
        a = f"/issues/{self.i.pk}/action/"
        self.client.post(a, {"action": "status", "status": "hold", "reason": "사유"})
        self.i.refresh_from_db()
        self.assertEqual((self.i.status, self.i.comments.count()), ("hold", 1))
        self.client.post(a, {"action": "assign", "assignee": self.me.pk})
        self.client.post(a, {"action": "status", "status": "done"})
        self.i.refresh_from_db()
        self.assertEqual((self.i.assignee, self.i.status), (self.me, "done"))
        s = f"/projects/{self.p.pk}/settings/"
        self.client.post(s, {"do": "cat_add", "name": "iOS", "color": "#db2777"})
        self.client.post(s, {"do": "cat_del", "id": self.cat.pk})
        self.assertEqual(list(self.p.categories.filter(active=True).values_list("name", flat=True)), ["iOS"])
        self.i.refresh_from_db()
        self.assertEqual(self.i.category, self.cat)  # 지워도 기존 제보 카테고리는 남는다
        self.client.post(f"/projects/{self.p.pk}/calendar/new/", {"title": "x", "start_date": "2026-12-20", "end_date": "2026-12-22", "all_day": "on"})
        e = self.p.events.get()
        self.client.post(f"/projects/{self.p.pk}/calendar/{e.pk}/cancel/")
        e.refresh_from_db()
        self.assertTrue(e.cancelled)
        self.client.post(a, {"action": "delete"})
        self.assertEqual(Issue.objects.count(), 0)

    def test_digest(self):
        from django.core.management import call_command
        from .models import NotifyConfig
        NotifyConfig.objects.create(project=self.p, webhook_url="https://discord.com/api/webhooks/1/a", enabled=True,
                                    digest_enabled=True, digest_days="0,1,2,3,4,5,6", digest_hour=0)
        with mock.patch("qa.notify.post") as post:
            call_command("send_digest")
            call_command("send_digest")  # 같은 날 두 번째는 보내지 않는다
        self.assertEqual(post.call_count, 1)


class Parts(TestCase):
    def setUp(self):
        self.me = get_user_model().objects.create_user("a", password="pw123456", first_name="에이")
        self.p = Project.objects.create(name="P")
        Member.objects.create(project=self.p, user=self.me, role="admin")
        self.common = Category.objects.create(project=self.p, name="공통")
        self.dev = Category.objects.create(project=self.p, name="Android", part="dev")
        self.design = Category.objects.create(project=self.p, name="로고", part="design")
        self.client.force_login(self.me)

    def post(self, part, cat, body="내용"):
        return self.client.post(f"/projects/{self.p.pk}/issues/new/", {"deadline": "2026-12-31",
            "part": part, "category": cat.pk, "title": "t", "body": body, "priority": "low", "purpose": "목적"})

    def test_part_rules(self):
        self.post("design", self.design)
        self.post("plan", self.common)
        self.post("design", self.dev)    # 개발 전용 카테고리는 디자인 제보에 못 쓴다
        self.post("etc", self.common)    # 없는 파트
        self.post("dev", self.design)    # 개발 제보는 카테고리가 꼭 필요하다
        self.client.post(f"/projects/{self.p.pk}/issues/new/", {"deadline": "2026-12-31", "part": "plan", "title": "t", "body": "b", "priority": "low", "purpose": "목적"})  # 기획은 카테고리 없이도 된다
        self.assertEqual(sorted(Issue.objects.values_list("part", flat=True)), ["design", "plan", "plan"])

    def test_list_filter(self):
        self.post("design", self.design)
        self.post("plan", self.common)
        url = f"/projects/{self.p.pk}/"
        self.assertEqual(len(self.client.get(url).context["page"]), 2)
        self.assertEqual([i.part for i in self.client.get(url + "?part=design").context["page"]], ["design"])
        self.assertEqual(self.client.get(url + "?part=design").context["part_tabs"][2], ("design", "디자인", 1))
        self.assertEqual(self.client.get(url + "issues/new/?part=plan").context["form"]["part"], "plan")

    def test_deadline_and_purpose(self):
        new = f"/projects/{self.p.pk}/issues/new/"
        base = {"category": self.common.pk, "title": "t", "body": "b", "priority": "low"}
        self.client.post(new, {**base, "part": "design"})                                   # 데드라인이 없으면 안 된다
        self.client.post(new, {**base, "part": "plan", "deadline": "2026-12-31"})           # 기획은 목적 및 의도가 꼭 필요하다
        self.client.post(new, {**base, "part": "design", "deadline": "2026-12-31", "purpose": "x"})  # 기획이 아니면 목적은 버린다
        i = Issue.objects.get()
        self.assertEqual((i.part, i.purpose, str(i.deadline)), ("design", "", "2026-12-31"))
        i.deadline = timezone.localdate() - timedelta(days=2)
        self.assertEqual(i.days_left, -2)
        i.status = "done"
        self.assertIsNone(i.days_left)
