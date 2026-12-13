from django.contrib import admin

from . import models

# 멤버 초대·제외와 역할 변경은 운영 관리자(슈퍼유저)가 /admin/ 에서 한다
for m in (models.Project, models.Member, models.Category):
    admin.site.register(m)
