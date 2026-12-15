from django.contrib import admin
from django.urls import include, path
from rest_framework_simplejwt.views import TokenObtainPairView
from books.account import KitabTokenRefreshView, reset_confirm, reset_request
from books.views import RegisterView, profile
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('books.urls')),
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', KitabTokenRefreshView.as_view(), name='token_refresh'),
    path('api/password-reset/', reset_request, name='password-reset'),
    path('api/password-reset/confirm/', reset_confirm, name='password-reset-confirm'),
    path('api/register/', RegisterView.as_view(), name='register'),
    path('api/profile/', profile, name='profile'),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
]
