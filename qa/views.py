import calendar as pycal
import re
from datetime import date, datetime, timedelta

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import notify
from .models import (PART, PART_FIELDS, PRIORITY, STATUS, Attachment, Availability, Category, Comment, Event, History,
                     Issue, Member, NotifyConfig, Notification, Project)

User = get_user_model()
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
WEBHOOK = re.compile(r"^https://(discord|discordapp)\.com/api/webhooks/\d+/[\w-]+$")
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
IMAGE_MAGIC = (b"\xff\xd8\xff", b"\x89PNG", b"RIFF")
MAX_IMAGES, MAX_BYTES = 10, 10 * 1024 * 1024
STATUS_LABEL, PRIORITY_LABEL, PART_LABEL = dict(STATUS), dict(PRIORITY), dict(PART)
PART_COLOR = {"dev": "#2563eb", "design": "#db2777", "plan": "#16a34a"}  # 제보 목록의 파트 칩 색과 같다


def name(u):
    return notify.name(u)


def access(request, project):
    """프로젝트 멤버만 들어올 수 있다. 슈퍼유저는 모든 프로젝트의 관리자."""
    u = request.user
    if u.is_superuser:
        return True
    m = Member.objects.filter(project=project, user=u).first()
    if not m:
        raise Http404
    return m.role == "admin"


def project_ctx(request, pid):
    project = get_object_or_404(Project, pk=pid)
    return project, access(request, project)


def members_of(project):
    return User.objects.filter(memberships__project=project).distinct().order_by("first_name", "username")


def log(issue, actor, text):
    History.objects.create(issue=issue, actor=actor, text=text)
    Issue.objects.filter(pk=issue.pk).update(updated=timezone.now())


def save_images(request, issue, comment=None):
    """붙여넣거나 고른 이미지를 검사해 저장한다. 문제가 있으면 안내 문구를 돌려준다."""
    files = request.FILES.getlist("images")
    if not files:
        return ""
    if issue.attachments.count() + len(files) > MAX_IMAGES:
        return f"이미지는 본문과 댓글을 합쳐 최대 {MAX_IMAGES}장까지 올릴 수 있습니다."
    for f in files:
        if f.content_type not in IMAGE_TYPES or not f.read(4).startswith(IMAGE_MAGIC):
            return "JPEG, PNG, WebP 이미지만 올릴 수 있습니다."
        f.seek(0)
        if f.size > MAX_BYTES:
            return "이미지는 한 장당 10MB까지입니다."
    for f in files:
        Attachment.objects.create(issue=issue, comment=comment, file=f)
    return ""


@login_required
def projects(request):
    qs = Project.objects.all() if request.user.is_superuser else Project.objects.filter(members__user=request.user)
    items = qs.distinct().annotate(
        total=Count("issues", distinct=True),
        todo=Count("issues", filter=~Q(issues__status="done"), distinct=True))
    return render(request, "qa/projects.html", {"items": items})


@login_required
def issue_list(request, pid):
    project, is_admin = project_ctx(request, pid)
    g = request.GET
    all_issues = project.issues
    part = g.get("part") if g.get("part") in PART_LABEL else ""
    part_tabs = [("", "전체", all_issues.exclude(status="done").count())]
    part_counts = {r["part"]: r["n"] for r in all_issues.exclude(status="done").values("part").annotate(n=Count("id"))}
    part_tabs += [(k, label, part_counts.get(k, 0)) for k, label in PART]
    base = all_issues.select_related("category", "assignee", "author")
    if part:
        base = base.filter(part=part)
    counts = {s: 0 for s, _ in STATUS}
    for row in base.values("status").annotate(n=Count("id")):
        counts[row["status"]] = row["n"]
    tabs = [("all", "전체", sum(counts.values())), ("todo", "미완료", sum(counts.values()) - counts["done"])]
    tabs += [(s, label, counts[s]) for s, label in STATUS]
    tab = g.get("s", "all")
    qs = base
    if tab == "todo":
        qs = qs.exclude(status="done")
    elif tab in counts:
        qs = qs.filter(status=tab)
    if q := g.get("q", "").strip():
        qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q) | Q(repro__icontains=q) | Q(purpose__icontains=q))
    if g.get("cat", "").isdigit():
        qs = qs.filter(category_id=g["cat"])
    if g.get("who") == "none":
        qs = qs.filter(assignee=None)
    elif g.get("who", "").isdigit():
        qs = qs.filter(assignee_id=g["who"])
    if g.get("pri") in PRIORITY_LABEL:
        qs = qs.filter(priority=g["pri"])
    if g.get("mine"):
        qs = qs.filter(assignee=request.user)
    page = Paginator(qs.annotate(ncomments=Count("comments")).order_by("-updated"), 30).get_page(g.get("page"))
    keep = g.copy()
    keep.pop("page", None)
    return render(request, "qa/issue_list.html", {
        "project": project, "active": "issues", "tabs": tabs, "tab": tab, "page": page,
        "categories": categories_for(project, part), "members": members_of(project),
        "part": part, "part_tabs": part_tabs, "priorities": PRIORITY, "g": g, "qs": keep.urlencode(),
    })


def categories_for(project, part=""):
    """그 파트에서 고를 수 있는 카테고리: 파트 전용과 모두가 쓰는 것. 파트가 없으면 전부."""
    qs = project.categories.filter(active=True)
    return qs.filter(Q(part="") | Q(part=part)) if part else qs


def issue_form_data(request, project, issue=None):
    """제보 입력값 검사. (값, 오류) 를 돌려준다."""
    p = request.POST
    part = p.get("part", "dev")
    cat = categories_for(project, part).filter(pk=p.get("category") or 0).first()
    data = {k: p.get(k, "").strip() for k in ("title", "body", "repro", "env", "purpose")}
    if part != "plan":
        data["purpose"] = ""
    try:
        deadline = date.fromisoformat(p.get("deadline", ""))
    except ValueError:
        deadline = None
    data.update(category=cat, priority=p.get("priority", ""), part=part, deadline=deadline)
    err = ""
    if part not in PART_LABEL:
        err = "파트를 선택해 주세요."
    elif not cat and (part == "dev" or p.get("category")):
        err = "카테고리를 선택해 주세요."
    elif not data["title"] or len(data["title"]) > 200:
        err = "프로젝트명을 200자 안으로 적어 주세요."
    elif part == "plan" and not data["purpose"]:
        err = "목적 및 의도를 적어 주세요."
    elif not data["body"]:
        err = f"{PART_FIELDS[part][0]}을(를) 적어 주세요."
    elif data["priority"] not in PRIORITY_LABEL:
        err = "우선순위를 선택해 주세요."
    elif not deadline:
        err = "데드라인을 정해 주세요."
    return data, err


@login_required
def issue_new(request, pid):
    project, _ = project_ctx(request, pid)
    form = {"priority": "normal", "part": request.GET.get("part") if request.GET.get("part") in PART_LABEL else "dev"}
    if request.method == "POST":
        form, err = issue_form_data(request, project)
        if not err:
            issue = Issue.objects.create(project=project, author=request.user, **form)
            err = save_images(request, issue)
            if err:
                messages.warning(request, "제보는 등록했지만 이미지는 올리지 못했습니다. " + err)
            log(issue, request.user, "제보를 등록했습니다")
            notify.issue_event(issue, f"새 제보 · {name(request.user)}", issue.body[:300])
            return redirect("issue", pk=issue.pk)
        messages.error(request, err)
    return render(request, "qa/issue_form.html", {
        "project": project, "active": "issues", "form": form, "priorities": PRIORITY,
        "parts": PART, "part_fields": PART_FIELDS, "categories": project.categories.filter(active=True)})


@login_required
def issue_edit(request, pk):
    issue = get_object_or_404(Issue.objects.select_related("project"), pk=pk)
    is_admin = access(request, issue.project)
    if not (is_admin or issue.author == request.user):
        raise Http404
    form = {"title": issue.title, "body": issue.body, "repro": issue.repro, "env": issue.env,
            "category": issue.category, "priority": issue.priority, "part": issue.part,
            "purpose": issue.purpose, "deadline": issue.deadline}
    if request.method == "POST":
        form, err = issue_form_data(request, issue.project)
        if not err:
            old_deadline = issue.deadline
            for k, val in form.items():
                setattr(issue, k, val)
            issue.save()
            if old_deadline and old_deadline != issue.deadline:
                log(issue, request.user, f"데드라인을 {old_deadline:%m.%d}에서 {issue.deadline:%m.%d}(으)로 바꿨습니다")
            err = save_images(request, issue)
            log(issue, request.user, "제보 내용을 수정했습니다")
            if err:
                messages.warning(request, err)
            return redirect("issue", pk=issue.pk)
        messages.error(request, err)
    return render(request, "qa/issue_form.html", {
        "project": issue.project, "active": "issues", "form": form, "issue": issue, "priorities": PRIORITY,
        "parts": PART, "part_fields": PART_FIELDS, "categories": issue.project.categories.filter(active=True)})


@login_required
def issue_detail(request, pk):
    issue = get_object_or_404(Issue.objects.select_related("project", "category", "assignee", "author"), pk=pk)
    is_admin = access(request, issue.project)
    return render(request, "qa/issue_detail.html", {
        "issue": issue, "project": issue.project, "active": "issues", "is_admin": is_admin,
        "can_edit": is_admin or issue.author == request.user,
        "body_images": issue.attachments.filter(comment=None),
        "comments": issue.comments.select_related("author").prefetch_related("attachments"),
        "history": issue.history.select_related("actor"), "members": members_of(issue.project),
        "statuses": STATUS, "notify_on": bool(getattr(issue.project, "notify", None) and issue.project.notify.webhook_url),
    })


@login_required
@require_POST
def issue_action(request, pk):
    issue = get_object_or_404(Issue.objects.select_related("project", "assignee"), pk=pk)
    is_admin = access(request, issue.project)
    p, me, act = request.POST, request.user, request.POST.get("action")
    if act == "claim":
        issue.assignee = me
        if issue.status == "open":
            issue.status = "checking"
        issue.save()
        log(issue, me, "담당자로 지정되어 확인 중으로 바꿨습니다")
        notify.issue_event(issue, f"{name(me)} 님이 처리를 맡았습니다")
    elif act == "assign":
        who = User.objects.filter(pk=p.get("assignee") or 0, memberships__project=issue.project).first()
        issue.assignee = who
        issue.save()
        log(issue, me, f"담당자를 {name(who) if who else '미배정'}(으)로 바꿨습니다")
        notify.issue_event(issue, f"담당자: {name(who) if who else '미배정'}")
    elif act == "status" and p.get("status") in STATUS_LABEL:
        old, issue.status = issue.status, p["status"]
        issue.save()
        reason = p.get("reason", "").strip()
        log(issue, me, f"상태를 {STATUS_LABEL[old]}에서 {STATUS_LABEL[issue.status]}(으)로 바꿨습니다")
        if reason:
            Comment.objects.create(issue=issue, author=me, body=reason)
        notify.issue_event(issue, f"{name(me)} 님이 상태를 {STATUS_LABEL[issue.status]}(으)로 바꿨습니다", reason)
    elif act == "remind":
        n = notify.send(issue.project, f"#{issue.number}", notify.issue_embed(issue, f"리마인드 · {name(me)}"), issue, force=True)
        messages.success(request, "디스코드로 보냈습니다." if n and n.state == "sent" else "보내지 못했습니다. 설정의 알림 탭을 확인해 주세요.")
    elif act == "delete":
        if not (is_admin or issue.author == me):
            raise Http404
        proj = issue.project_id
        issue.delete()
        return redirect("issues", pid=proj)
    return redirect("issue", pk=issue.pk)


@login_required
@require_POST
def issue_comment(request, pk):
    issue = get_object_or_404(Issue.objects.select_related("project"), pk=pk)
    access(request, issue.project)
    body = request.POST.get("body", "").strip()
    if not body:
        messages.error(request, "댓글 내용을 적어 주세요.")
        return redirect("issue", pk=pk)
    c = Comment.objects.create(issue=issue, author=request.user, body=body)
    err = save_images(request, issue, c)
    if err:
        messages.warning(request, err)
    Issue.objects.filter(pk=pk).update(updated=timezone.now())
    notify.issue_event(issue, f"새 댓글 · {name(request.user)}", body[:300])
    return redirect(f"/issues/{pk}/#c{c.pk}")


# ---- 공유 일정 ----

def parse_month(s):
    try:
        y, m = map(int, s.split("-"))
        return date(y, m, 1)
    except (ValueError, AttributeError):
        return timezone.localdate().replace(day=1)


@login_required
def calendar_view(request, pid):
    project, _ = project_ctx(request, pid)
    g, today = request.GET, timezone.localdate()
    month = parse_month(g.get("month"))
    weeks = pycal.Calendar(firstweekday=6).monthdatescalendar(month.year, month.month)
    first, last = weeks[0][0], weeks[-1][-1]
    events = project.events.filter(start_date__lte=last, end_date__gte=first)
    if not g.get("cancelled"):
        events = events.filter(cancelled=False)
    if g.get("kind"):
        events = events.filter(kind=g["kind"])
    events = list(events)
    by_day = {}
    for e in events:
        d = max(e.start_date, first)
        while d <= min(e.end_date, last):
            by_day.setdefault(d, []).append(e)
            d += timedelta(days=1)
    # 제보는 등록한 날부터 데드라인까지 자동으로 일정에 나온다 (완료한 제보는 흐리게)
    issue_days, cells = {}, {}
    for i in project.issues.filter(deadline__isnull=False):
        start = min(timezone.localtime(i.created).date(), i.deadline)
        d = max(start, first)
        while d <= min(i.deadline, last):
            issue_days.setdefault(d, []).append(i)
            cells.setdefault(d, []).append({"title": ("마감 " if d == i.deadline else "") + f"#{i.number} {i.title}",
                                            "color": PART_COLOR[i.part], "x": i.status == "done"})
            d += timedelta(days=1)
    try:
        selected = date.fromisoformat(g.get("day", ""))
    except ValueError:
        selected = today if first <= today <= last else month
    rows = [[{"date": d, "items": [{"title": e.title, "color": e.color, "x": e.cancelled} for e in by_day.get(d, [])] + cells.get(d, []),
              "other": d.month != month.month} for d in w] for w in weeks]
    prev_m, next_m = (month - timedelta(days=1)).replace(day=1), (month + timedelta(days=31)).replace(day=1)
    return render(request, "qa/calendar.html", {
        "project": project, "active": "calendar", "month": month, "rows": rows, "today": today,
        "selected": selected, "selected_events": by_day.get(selected, []), "selected_issues": issue_days.get(selected, []),
        "view": g.get("view", "month"),
        "prev": prev_m.strftime("%Y-%m"), "next": next_m.strftime("%Y-%m"), "g": g,
        "kinds": project.events.exclude(kind="").values_list("kind", flat=True).distinct(),
        "month_events": [e for e in events if e.end_date >= month and e.start_date < next_m],
        "upcoming": project.events.filter(cancelled=False, end_date__gte=today)[:6],
        "weekdays": "일월화수목금토", "keep": "&kind=" + g.get("kind", "") + ("&cancelled=1" if g.get("cancelled") else ""), "month_count": len([e for e in events if e.end_date >= month and e.start_date < next_m]),
    })


@login_required
def event_form(request, pid, eid=None):
    project, is_admin = project_ctx(request, pid)
    event = get_object_or_404(Event, pk=eid, project=project) if eid else None
    errors = ""
    if request.method == "POST":
        p = request.POST
        try:
            start = date.fromisoformat(p.get("start_date", ""))
            end = date.fromisoformat(p.get("end_date") or p.get("start_date", ""))
            all_day = bool(p.get("all_day"))
            st = None if all_day else datetime.strptime(p.get("start_time", ""), "%H:%M").time()
            et = None if all_day else (datetime.strptime(p["end_time"], "%H:%M").time() if p.get("end_time") else None)
        except ValueError:
            start = end = st = et = None
        title = p.get("title", "").strip()
        if not title:
            errors = "일정 제목을 적어 주세요."
        elif not start or end < start:
            errors = "날짜와 시간을 확인해 주세요. 종료일은 시작일보다 빠를 수 없습니다."
        else:
            is_new = event is None
            e = event or Event(project=project, creator=request.user)
            e.title, e.kind = title, p.get("kind", "").strip()[:30]
            e.color = p["color"] if HEX.match(p.get("color", "")) else "#2563eb"
            e.start_date, e.end_date, e.start_time, e.end_time = start, end, st, et
            e.description, e.location = p.get("description", "").strip(), p.get("location", "").strip()[:200]
            e.save()
            e.participants.set(members_of(project).filter(pk__in=p.getlist("participants")))
            e.issues.set(project.issues.filter(pk__in=p.getlist("issues")))
            if is_new:
                notify.event_event(e, f"새 일정 · {name(request.user)}")
            return redirect(f"/projects/{pid}/calendar/?month={start:%Y-%m}&day={start}")
    return render(request, "qa/event_form.html", {
        "project": project, "active": "calendar", "event": event, "errors": errors,
        "kinds": project.events.exclude(kind="").values_list("kind", flat=True).distinct(),
        "members": members_of(project), "issues": project.issues.exclude(status="done")[:100],
        "prefill": request.GET.get("day", ""),
        "chosen_users": set(event.participants.values_list("pk", flat=True)) if event else set(),
        "chosen_issues": set(event.issues.values_list("pk", flat=True)) if event else set(),
        "presets": ["#2563eb", "#e25241", "#d97706", "#dc2626", "#7c3aed", "#db2777", "#475569"],
    })


@login_required
@require_POST
def event_cancel(request, pid, eid):
    project, _ = project_ctx(request, pid)
    e = get_object_or_404(Event, pk=eid, project=project)
    e.cancelled = not e.cancelled
    e.save()
    notify.event_event(e, ("일정 취소 · " if e.cancelled else "일정 취소 해제 · ") + name(request.user))
    return redirect(f"/projects/{pid}/calendar/?month={e.start_date:%Y-%m}&day={e.start_date}")


# ---- 프로젝트 설정 ----

@login_required
def settings_view(request, pid):
    project, is_admin = project_ctx(request, pid)
    cfg, _ = NotifyConfig.objects.get_or_create(project=project)
    tab = request.GET.get("tab", "members")
    if request.method == "POST":
        if not is_admin:
            raise Http404
        do, p = request.POST.get("do"), request.POST
        back = redirect(f"/projects/{pid}/settings/?tab={tab}")
        if do == "cat_add":
            n, c = p.get("name", "").strip()[:30], p.get("color", "")
            if n and HEX.match(c):
                Category.objects.create(project=project, name=n, color=c, part=p.get("part") if p.get("part") in PART_LABEL else "")
            else:
                messages.error(request, "카테고리 이름과 색상을 확인해 주세요.")
        elif do == "cat_del":
            project.categories.filter(pk=p.get("id") or 0).update(active=False)
        elif do == "general":
            project.name = p.get("name", "").strip()[:60] or project.name
            project.description = p.get("description", "").strip()[:200]
            project.save()
            messages.success(request, "저장했습니다.")
        elif do == "notify_save":
            url = p.get("webhook_url", "").strip()
            if url and not WEBHOOK.match(url):
                messages.error(request, "디스코드 웹훅 주소(https://discord.com/api/webhooks/…)만 쓸 수 있습니다.")
                return back
            if url:
                cfg.webhook_url = url
            cfg.server_label, cfg.channel_label = p.get("server_label", "").strip()[:60], p.get("channel_label", "").strip()[:60]
            cfg.enabled = bool(p.get("enabled")) and bool(cfg.webhook_url)
            cfg.save()
            messages.success(request, "디스코드 설정을 저장했습니다.")
        elif do == "notify_test":
            n = notify.send(project, "테스트 알림", {"content": f"✅ {project.name} 테스트 알림입니다."}, force=True)
            messages.success(request, "테스트 알림을 보냈습니다.") if n and n.state == "sent" else messages.error(request, "보내지 못했습니다. 웹훅 주소를 확인해 주세요.")
        elif do == "notify_off":
            cfg.webhook_url, cfg.enabled, cfg.digest_enabled = "", False, False
            cfg.save()
        elif do == "digest_save":
            cfg.digest_enabled = bool(p.get("digest_enabled"))
            cfg.digest_days = ",".join(d for d in p.getlist("days") if d in "0123456") or "0,1,2,3,4"
            cfg.digest_hour = min(max(int(p.get("hour", 9) or 9), 0), 23)
            cfg.stale_days = min(max(int(p.get("stale_days", 3) or 3), 1), 90)
            cfg.save()
            messages.success(request, "요약 설정을 저장했습니다.")
        elif do == "digest_now":
            n = notify.digest(project, force=True)
            messages.success(request, "요약을 보냈습니다.") if n and n.state == "sent" else messages.info(request, "알릴 제보가 없거나 보내지 못했습니다.")
        elif do == "retry":
            n = project.notifications.filter(pk=p.get("id") or 0, state="failed").first()
            if n and cfg.webhook_url:
                notify.deliver(n)
        return back
    return render(request, "qa/settings.html", {
        "project": project, "active": "settings", "tab": tab, "is_admin": is_admin, "cfg": cfg,
        "members": Member.objects.filter(project=project).select_related("user").order_by("user__first_name"),
        "categories": project.categories.filter(active=True), "parts": PART,
        "notes": project.notifications.select_related("issue")[:20],
        "days": list(enumerate("월화수목금토일")), "chosen_days": cfg.digest_days.split(","),
        "hours": range(24),
    })


# ---- 개인 일정 (주간 근무 가능 시간표) ----

def hhmm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


@login_required
def schedule_view(request, pid):
    project, _ = project_ctx(request, pid)
    members = members_of(project)
    if request.method == "POST":
        p, mine = request.POST, project.availabilities.filter(user=request.user)
        back = redirect(f"/projects/{pid}/schedule/")
        if p.get("do") == "del":
            mine.filter(pk=p.get("id") or 0).delete()  # 내 것만 지울 수 있다
        elif p.get("do") == "add":
            days = sorted({int(d) for d in p.getlist("days") if d in "0123456" and d})
            try:
                s, e = int(p.get("start")), int(p.get("end"))
            except (TypeError, ValueError):
                s = e = 0
            if not days or not (0 <= s < e <= 1440):
                messages.error(request, "요일을 고르고, 끝나는 시각이 시작 시각보다 늦게 해 주세요.")
            else:
                clash = [d for d in days if mine.filter(weekday=d, start_min__lt=e, end_min__gt=s).exists()]
                if clash:
                    messages.error(request, "이미 등록한 시간과 겹치는 요일이 있습니다: " + ", ".join("월화수목금토일"[d] for d in clash))
                else:
                    note = p.get("note", "").strip()[:30]
                    Availability.objects.bulk_create([Availability(project=project, user=request.user, weekday=d, start_min=s, end_min=e, note=note) for d in days])
                    messages.success(request, "근무 가능 시간을 등록했습니다.")
        return back
    allv = list(project.availabilities.all())
    first_h = min([9] + [b.start_min // 60 for b in allv])
    last_h = max([22] + [-(-b.end_min // 60) for b in allv])
    hour = 30  # 한 시간의 높이(px). 모든 팀원의 시간표가 같은 눈금을 쓴다
    tables = []
    for m in sorted(members, key=lambda m: m != request.user):  # 내 시간표가 맨 위
        mine_blocks = [b for b in allv if b.user_id == m.pk]
        tables.append({"user": m, "is_me": m == request.user, "count": len(mine_blocks), "cols": [{"label": l, "blocks": [
            {"id": b.pk, "top": (b.start_min - first_h * 60) * hour / 60, "height": (b.end_min - b.start_min) * hour / 60,
             "text": f"{hhmm(b.start_min)}–{hhmm(b.end_min)}", "note": b.note}
            for b in mine_blocks if b.weekday == i]} for i, l in enumerate("월화수목금토일")]})
    team = {}
    for a in allv:
        team.setdefault(a.weekday, []).append(f"{name(a.user)} {hhmm(a.start_min)}–{hhmm(a.end_min)}")
    return render(request, "qa/schedule.html", {
        "project": project, "active": "schedule", "tables": tables, "hours": [{"label": f"{h}", "top": (h - first_h) * hour} for h in range(first_h, last_h)],
        "grid_height": (last_h - first_h) * hour, "hour_px": hour, "days": list(enumerate("월화수목금토일")),
        "times": [(m, hhmm(m)) for m in range(0, 1441, 30)], "team": [(l, team.get(i, [])) for i, l in enumerate("월화수목금토일")],
    })
