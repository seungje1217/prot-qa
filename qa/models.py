from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

User = settings.AUTH_USER_MODEL

STATUS = [("open", "접수"), ("checking", "확인 중"), ("hold", "보류"), ("done", "완료")]
PRIORITY = [("low", "낮음"), ("normal", "보통"), ("high", "높음"), ("urgent", "긴급")]
PART = [("dev", "개발"), ("design", "디자인"), ("plan", "기획")]
# 파트마다 본문 칸(body, repro, env)의 이름이 다르다. 칸은 그대로 두고 화면 문구만 바꾼다
PART_FIELDS = {
    "dev": ("문제 설명", "재현 방법", "실행 환경"),
    "design": ("요청 내용", "참고 화면·링크", "디자인 툴·해상도"),
    "plan": ("배경과 내용", "기대 효과", "관련 문서·링크"),
}


class Project(models.Model):
    name = models.CharField("이름", max_length=60)
    description = models.CharField("설명", max_length=200, blank=True)
    next_number = models.PositiveIntegerField(default=1)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Member(models.Model):
    ROLE = [("admin", "관리자"), ("member", "멤버")]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=10, choices=ROLE, default="member")

    class Meta:
        unique_together = ("project", "user")

    def __str__(self):
        return f"{self.project} · {self.user}"


class Category(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="categories")
    name = models.CharField(max_length=30)
    color = models.CharField(max_length=7, default="#2563eb")
    # 비어 있으면 모든 파트가 함께 쓰는 카테고리
    part = models.CharField(max_length=10, choices=PART, blank=True, default="")
    # 삭제해도 기존 제보의 카테고리와 색은 남는다 → 지우지 않고 숨긴다
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class Issue(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="issues")
    number = models.PositiveIntegerField()
    title = models.CharField(max_length=200)
    body = models.TextField()
    repro = models.TextField(blank=True)
    env = models.TextField(blank=True)
    # 기획만 적는 칸
    purpose = models.TextField("목적 및 의도", blank=True)
    # 새로 쓰거나 고칠 때는 꼭 받는다. 이 칸이 생기기 전에 쓴 제보는 비어 있다
    deadline = models.DateField("데드라인", null=True, blank=True)
    # 하루 전 알림을 보낸 데드라인. 데드라인을 바꾸면 다시 알린다
    reminded_for = models.DateField(null=True, blank=True)
    category = models.ForeignKey(Category, null=True, on_delete=models.SET_NULL)
    part = models.CharField(max_length=10, choices=PART, default="dev")
    priority = models.CharField(max_length=10, choices=PRIORITY, default="normal")
    status = models.CharField(max_length=10, choices=STATUS, default="open")
    author = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    assignee = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_issues")
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ("project", "number")
        ordering = ["-created"]

    def save(self, *a, **kw):
        if not self.number:
            with transaction.atomic():
                p = Project.objects.select_for_update().get(pk=self.project_id)
                self.number = p.next_number
                Project.objects.filter(pk=p.pk).update(next_number=p.next_number + 1)
                return super().save(*a, **kw)
        return super().save(*a, **kw)

    @property
    def labels(self):
        return PART_FIELDS[self.part]

    @property
    def days_left(self):
        """데드라인까지 남은 날. 완료했거나 데드라인이 없으면 None"""
        if not self.deadline or self.status == "done":
            return None
        return (self.deadline - timezone.localdate()).days

    @property
    def assignee_name(self):
        u = self.assignee
        return (u.first_name or u.username) if u else "미배정"

    def __str__(self):
        return f"#{self.number} {self.title}"


class Comment(models.Model):
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    body = models.TextField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created"]


class Attachment(models.Model):
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name="attachments")
    comment = models.ForeignKey(Comment, null=True, blank=True, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to="issues/%Y/%m/")
    created = models.DateTimeField(auto_now_add=True)


class History(models.Model):
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name="history")
    actor = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    text = models.CharField(max_length=300)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created"]

    @property
    def actor_name(self):
        u = self.actor
        return (u.first_name or u.username) if u else "알 수 없음"


class Event(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="events")
    title = models.CharField(max_length=100)
    kind = models.CharField(max_length=30, blank=True)
    color = models.CharField(max_length=7, default="#2563eb")
    start_date = models.DateField()
    end_date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)  # 비어 있으면 종일
    end_time = models.TimeField(null=True, blank=True)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=200, blank=True)
    participants = models.ManyToManyField(User, blank=True, related_name="+")
    issues = models.ManyToManyField(Issue, blank=True, related_name="events")
    cancelled = models.BooleanField(default=False)
    creator = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_date", "start_time", "id"]

    @property
    def all_day(self):
        return self.start_time is None


class NotifyConfig(models.Model):
    project = models.OneToOneField(Project, on_delete=models.CASCADE, related_name="notify")
    webhook_url = models.URLField(max_length=500, blank=True)
    server_label = models.CharField(max_length=60, blank=True)
    channel_label = models.CharField(max_length=60, blank=True)
    enabled = models.BooleanField(default=False)
    digest_enabled = models.BooleanField(default=True)
    digest_days = models.CharField(max_length=20, default="0,1,2,3,4,5,6")  # 월=0 … 일=6, 기본은 매일 아침 9시
    digest_hour = models.PositiveSmallIntegerField(default=9)
    stale_days = models.PositiveSmallIntegerField(default=3)
    last_digest_date = models.DateField(null=True, blank=True)
    last_success = models.DateTimeField(null=True, blank=True)


class Notification(models.Model):
    STATE = [("sent", "전송 완료"), ("failed", "전송 실패")]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="notifications")
    issue = models.ForeignKey(Issue, null=True, blank=True, on_delete=models.SET_NULL)
    title = models.CharField(max_length=200)
    payload = models.JSONField()
    state = models.CharField(max_length=10, choices=STATE)
    attempts = models.PositiveSmallIntegerField(default=0)
    error = models.CharField(max_length=300, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]


class Availability(models.Model):
    """개인 일정: 한 주마다 반복되는 근무 가능 시간 (에브리타임 시간표처럼). 알림은 없다."""
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="availabilities")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="availabilities")
    weekday = models.PositiveSmallIntegerField()  # 월=0 … 일=6
    start_min = models.PositiveSmallIntegerField()  # 자정부터 지난 분 (9시 = 540)
    end_min = models.PositiveSmallIntegerField()  # 24시 = 1440
    note = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["weekday", "start_min"]
