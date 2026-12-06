from django.conf import settings
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [path('', include('social.urls'))]

def serve_test_media(request, path):
    return serve(request, path, document_root=settings.MEDIA_ROOT)

urlpatterns += [re_path(r'^media/(?P<path>.*)$', serve_test_media)]
