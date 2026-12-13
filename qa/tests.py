from datetime import date
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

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
        r = self.client.post(f"/projects/{pid}/issues/new/", {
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
        self.client.post(f"/projects/{self.p.pk}/issues/new/", {
            "category": self.cat.pk, "title": "t", "body": "b", "priority": "low",
            "images": SimpleUploadedFile("a.png", b"not an image", "image/png")})
        self.assertEqual(Issue.objects.get().attachments.count(), 0)
        self.client.post(f"/projects/{self.p.pk}/settings/?tab=notifications", {"do": "notify_save", "webhook_url": "http://127.0.0.1/x"})
        self.assertEqual(self.p.notify.webhook_url, "")

    def test_discord(self):
        url = "https://discord.com/api/webhooks/123/abc-DEF"
        self.client.post(f"/projects/{self.p.pk}/settings/?tab=notifications", {"do": "notify_save", "webhook_url": url, "enabled": "on"})
        with mock.patch("qa.notify.post") as post:
            self.client.post(f"/projects/{self.p.pk}/issues/new/", {"category": self.cat.pk, "title": "t", "body": "b", "priority": "low"})
        self.assertEqual(post.call_args[0][0], url)
        self.assertEqual(self.p.notifications.get().state, "sent")
