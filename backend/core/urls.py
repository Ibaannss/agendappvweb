"""
URL configuration for core project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.contrib import admin
from django.urls import path, include, re_path
from django.views.generic import RedirectView
from django.views.static import serve
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)
from .health import health

urlpatterns = [
    path('health/', health, name='health'),
    # Alias bajo /api para que el frontend consulte el estado con su misma
    # base de API, tanto en local como en producción.
    path('api/health/', health, name='health-api'),
    path('admin/', admin.site.urls),
    path('api/auth/', include('authentication.urls')),
    path('api/catalogos/', include('catalogos.urls')),
    path('api/personal/', include('profesionales.urls')),
    path('api/reservas/', include('reservas.urls')),

    # Rutas para documentación automática Swagger y OpenAPI
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]

if settings.DEBUG:
    urlpatterns += [
        path('', RedirectView.as_view(url='/login_roles.html', permanent=False), name='home'),
        re_path(
            r'^(?P<path>[A-Za-z0-9_-]+\.html)$',
            serve,
            {'document_root': str(settings.BASE_DIR.parent)},
        ),
        path(
            'vendor/<path:path>',
            serve,
            {'document_root': str(settings.BASE_DIR.parent / 'vendor')},
        ),
        re_path(
            r'^(?P<path>[A-Za-z0-9_-]+\.(?:js|css))$',
            serve,
            {'document_root': str(settings.BASE_DIR.parent)},
        ),
    ]
else:
    # En producción la raíz del API redirige al frontend desplegado.
    urlpatterns += [
        path('', RedirectView.as_view(url=settings.FRONTEND_BASE_URL, permanent=False), name='home'),
    ]
