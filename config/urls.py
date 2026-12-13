from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [path("admin/", admin.site.urls), path("", include("qa.urls"))]
# ponytail: 업로드 이미지를 장고가 직접 내준다. 서버에 올릴 땐 nginx 로 /media/ 를 내보낸다
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
