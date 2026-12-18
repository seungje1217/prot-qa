"""5분마다 돌리는 명령(cron). 설정한 요일·시각이 되면 프로젝트별 매일 리마인드를 하루 한 번 보내고,
같은 시각 이후 내일이 데드라인인 미완료 제보를 한 번 알린다(요약을 꺼 둬도 알림이 켜져 있으면 보낸다)."""
from django.core.management.base import BaseCommand
from django.utils import timezone

from qa import notify
from qa.models import NotifyConfig


class Command(BaseCommand):
    def handle(self, *a, **kw):
        now = timezone.localtime()
        for cfg in NotifyConfig.objects.filter(digest_enabled=True, enabled=True).select_related("project"):
            if (str(now.weekday()) in cfg.digest_days.split(",") and now.hour >= cfg.digest_hour
                    and cfg.last_digest_date != now.date()):
                cfg.last_digest_date = now.date()  # 보낼 게 없어도 오늘은 다시 보지 않는다
                cfg.save(update_fields=["last_digest_date"])
                notify.digest(cfg.project)
        for cfg in NotifyConfig.objects.filter(enabled=True).select_related("project"):
            if now.hour >= cfg.digest_hour:
                notify.deadline_reminder(cfg.project, now.date())
