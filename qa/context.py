from .models import Project


def sidebar(request):
    """사이드바에 보일 내가 참여한 프로젝트 목록."""
    u = request.user
    if not u.is_authenticated:
        return {}
    qs = Project.objects.all() if u.is_superuser else Project.objects.filter(members__user=u)
    return {"my_projects": qs.distinct(), "me_name": u.first_name or u.username}
