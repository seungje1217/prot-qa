from django.contrib.auth import views as auth
from django.urls import path

from . import views as v

urlpatterns = [
    path("login/", auth.LoginView.as_view(template_name="registration/login.html", redirect_authenticated_user=True), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("password/", auth.PasswordChangeView.as_view(template_name="registration/password.html", success_url="/"), name="password"),
    path("", v.projects, name="projects"),
    path("projects/<int:pid>/", v.issue_list, name="issues"),
    path("projects/<int:pid>/issues/new/", v.issue_new, name="issue_new"),
    path("issues/<int:pk>/", v.issue_detail, name="issue"),
    path("issues/<int:pk>/edit/", v.issue_edit, name="issue_edit"),
    path("issues/<int:pk>/action/", v.issue_action, name="issue_action"),
    path("issues/<int:pk>/comment/", v.issue_comment, name="issue_comment"),
    path("projects/<int:pid>/calendar/", v.calendar_view, name="calendar"),
    path("projects/<int:pid>/calendar/new/", v.event_form, name="event_new"),
    path("projects/<int:pid>/calendar/<int:eid>/edit/", v.event_form, name="event_edit"),
    path("projects/<int:pid>/calendar/<int:eid>/cancel/", v.event_cancel, name="event_cancel"),
    path("projects/<int:pid>/schedule/", v.schedule_view, name="schedule"),
    path("projects/<int:pid>/settings/", v.settings_view, name="settings"),
]
