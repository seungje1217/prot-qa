from django.conf import settings
from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),
    # 업로드 이미지는 로그인한 사람만 본다. ponytail: 장고가 직접 내준다(팀 규모에선 충분). 느려지면 nginx 로 옮긴다
    re_path(r"^media/(?P<path>.*)$", login_required(serve), {"document_root": settings.MEDIA_ROOT}),
    path("", include("qa.urls")),
]
