from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordResetForm, SetPasswordForm
from django.contrib.auth.tokens import default_token_generator
from django.core.mail.backends.console import EmailBackend as ConsoleEmailBackend
from django.db import transaction
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.utils import get_md5_hash_password
from rest_framework_simplejwt.views import TokenRefreshView


class LocalConsoleEmailBackend(ConsoleEmailBackend):
    """Keep reset URLs on a single line in development logs."""

    def write_message(self, message):
        self.stream.write(f'{message.subject}\n{message.body}\n')


class ResetEmailThrottle(AnonRateThrottle):
    scope = 'reset_email'
    rate = '6/hour'


class ResetConfirmThrottle(AnonRateThrottle):
    scope = 'reset_confirm'
    rate = '12/hour'


class ResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class ResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)


@extend_schema(request=ResetRequestSerializer, responses={202: inline_serializer(
    name='ResetRequested', fields={'detail': serializers.CharField()},
)})
@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([ResetEmailThrottle])
def reset_request(request):
    serializer = ResetRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    if settings.MAILERS['default']['BACKEND'] == 'django.core.mail.backends.dummy.EmailBackend':
        return Response({'detail': 'Password reset email is unavailable. Please contact the library.'}, status=503)
    origin = urlsplit(settings.FRONTEND_ORIGIN)
    if origin.scheme not in ('http', 'https') or not origin.hostname:
        return Response({'detail': 'Password reset email is unavailable. Please contact the library.'}, status=503)
    form = PasswordResetForm(serializer.validated_data)
    if form.is_valid():
        form.save(
            domain_override=origin.netloc,
            use_https=origin.scheme == 'https',
            subject_template_name='books/reset_subject.txt',
            email_template_name='books/reset_email.txt',
        )
    return Response({'detail': 'If an account uses that email, we’ll send a reset link.'}, status=202)


@extend_schema(request=ResetConfirmSerializer, responses={204: None})
@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([ResetConfirmThrottle])
def reset_confirm(request):
    serializer = ResetConfirmSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    try:
        pk = int(force_str(urlsafe_base64_decode(data['uid'])))
        if not 0 < pk <= 2**63 - 1:
            raise ValueError
    except (ValueError, UnicodeError, OverflowError):
        raise serializers.ValidationError({'detail': 'This reset link is invalid or expired.'})

    with transaction.atomic():
        user = get_user_model().objects.select_for_update().filter(pk=pk, is_active=True).first()
        if not user or not default_token_generator.check_token(user, data['token']):
            raise serializers.ValidationError({'detail': 'This reset link is invalid or expired.'})
        form = SetPasswordForm(user, {'new_password1': data['password'], 'new_password2': data['password']})
        if not form.is_valid():
            raise serializers.ValidationError({'password': list(form.errors.get('new_password2', []))})
        form.save()
    return Response(status=204)


class KitabTokenRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        refresh = self.token_class(attrs['refresh'])
        user = get_user_model().objects.filter(pk=refresh.get(api_settings.USER_ID_CLAIM), is_active=True).first()
        if user is None or refresh.get(api_settings.REVOKE_TOKEN_CLAIM) != get_md5_hash_password(user.password):
            raise InvalidToken('Sign in again to refresh your session.')
        return super().validate(attrs)


class KitabTokenRefreshView(TokenRefreshView):
    serializer_class = KitabTokenRefreshSerializer
