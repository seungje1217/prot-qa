"""디스코드 웹훅 알림. 슬랙처럼 주소 하나만 붙이면 되고 무료다."""
import json
import urllib.error
import urllib.request

from django.conf import settings
from django.utils import timezone

from .models import Notification

COLORS = {"open": 0xD97706, "checking": 0x2563EB, "hold": 0x6B7280, "done": 0x16A34A}


def post(url, payload):
    req = urllib.request.Request(
        url, json.dumps(payload).encode(),
        # 디스코드는 파이썬 기본 User-Agent 를 막는다
        {"Content-Type": "application/json", "User-Agent": "prot-qa/1.0"},
    )
    urllib.request.urlopen(req, timeout=8).read()


def deliver(note):
    cfg = note.project.notify
    note.attempts += 1
    try:
        post(cfg.webhook_url, note.payload)
        note.state, note.error = "sent", ""
        cfg.last_success = timezone.now()
        cfg.save(update_fields=["last_success"])
    except (urllib.error.URLError, ValueError, OSError) as e:
        note.state, note.error = "failed", str(e)[:300]
    note.save()
    return note.state == "sent"


def send(project, title, payload, issue=None, force=False):
    """알림 한 건을 보내고 기록한다. 꺼져 있거나 주소가 없으면 보내지 않는다 (나중에 몰아 보내지도 않는다)."""
    cfg = getattr(project, "notify", None)
    if not cfg or not cfg.webhook_url or not (cfg.enabled or force):
        return None
    note = Notification(project=project, issue=issue, title=title[:200], payload=payload)
    deliver(note)
    return note


def issue_embed(issue, headline, extra=""):
    return {"embeds": [{
        "title": f"#{issue.number} {issue.title}"[:250],
        "url": f"{settings.SITE_URL}/issues/{issue.pk}/",
        "description": f"**{headline}**" + (f"\n{extra}" if extra else ""),
        "color": COLORS.get(issue.status, 0x6B7280),
        "fields": [
            {"name": "파트", "value": issue.get_part_display(), "inline": True},
            {"name": "상태", "value": issue.get_status_display(), "inline": True},
            {"name": "우선순위", "value": issue.get_priority_display(), "inline": True},
            {"name": "담당자", "value": name(issue.assignee) if issue.assignee else "미배정", "inline": True},
            {"name": "데드라인", "value": f"{issue.deadline:%Y.%m.%d}" if issue.deadline else "없음", "inline": True},
        ],
    }]}


def name(user):
    return (user.first_name or user.username) if user else ""


def issue_event(issue, headline, extra=""):
    send(issue.project, f"#{issue.number} {issue.title}", issue_embed(issue, headline, extra), issue)


def digest(project, force=False):
    """담당자 없는 접수 + 오래 멈춘 확인 중 제보를 모아 보낸다. 보낼 게 없으면 보내지 않는다."""
    from datetime import timedelta
    cfg = project.notify
    issues = project.issues
    unassigned = list(issues.filter(status="open", assignee=None))
    stale = list(issues.filter(status="checking", updated__lt=timezone.now() - timedelta(days=cfg.stale_days)))
    if not (unassigned or stale):
        return None
    def lines(qs):
        return "\n".join(f"• [{i.get_part_display()}] [#{i.number} {i.title}]({settings.SITE_URL}/issues/{i.pk}/)"[:200] for i in qs[:15])
    fields = []
    if unassigned:
        fields.append({"name": f"담당자 없는 접수 {len(unassigned)}건", "value": lines(unassigned)})
    if stale:
        fields.append({"name": f"{cfg.stale_days}일 넘게 멈춘 확인 중 {len(stale)}건", "value": lines(stale)})
    payload = {"embeds": [{"title": f"{project.name} 매일 리마인드", "color": 0xE25241, "fields": fields}]}
    return send(project, f"{project.name} 매일 리마인드", payload, force=force)


def event_event(event, headline):
    """일정이 올라오거나 취소되면 알린다."""
    when = f"{event.start_date:%Y.%m.%d}" + (f" ~ {event.end_date:%m.%d}" if event.end_date != event.start_date else "")
    when += f" {event.start_time:%H:%M}" if event.start_time else " (종일)"
    fields = [{"name": "날짜", "value": when, "inline": True}]
    if event.kind:
        fields.append({"name": "유형", "value": event.kind, "inline": True})
    if event.location:
        fields.append({"name": "장소", "value": event.location[:200], "inline": True})
    payload = {"embeds": [{
        "title": f"📅 {event.title}"[:250],
        "url": f"{settings.SITE_URL}/projects/{event.project_id}/calendar/?month={event.start_date:%Y-%m}&day={event.start_date}",
        "description": f"**{headline}**" + (f"\n{event.description[:300]}" if event.description else ""),
        "color": int(event.color.lstrip("#"), 16), "fields": fields}]}
    send(event.project, f"일정 {event.title}", payload)


def deadline_reminder(project, today=None):
    """내일이 데드라인인 미완료 제보를 한 번에 모아 알린다. 같은 데드라인으로는 다시 보내지 않는다."""
    from datetime import timedelta
    tomorrow = (today or timezone.localdate()) + timedelta(days=1)
    issues = list(project.issues.filter(deadline=tomorrow).exclude(status="done").exclude(reminded_for=tomorrow)
                  .select_related("assignee"))
    if not issues:
        return None
    project.issues.filter(pk__in=[i.pk for i in issues]).update(reminded_for=tomorrow)  # 보내지 못해도 다시 시도하지 않는다
    lines = "\n".join(
        f"• [{i.get_part_display()}] [#{i.number} {i.title}]({settings.SITE_URL}/issues/{i.pk}/) · 담당 {name(i.assignee) if i.assignee else '미배정'}"[:200]
        for i in issues[:15])
    payload = {"embeds": [{"title": f"⏰ 내일 마감 {len(issues)}건", "color": 0xDC2626,
                           "description": f"{tomorrow:%Y.%m.%d} 데드라인인 미완료 제보입니다.\n{lines}"}]}
    return send(project, f"{project.name} 내일 마감 {len(issues)}건", payload)
