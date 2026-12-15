from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.db.models import Avg, F, OuterRef, Q, Subquery, Value
from django.db.models.functions import Lower, Replace
from django.db.models.deletion import ProtectedError
from django.http import FileResponse, Http404
from django_filters import rest_framework as catalog_filters
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import filters, generics, status, viewsets
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import (
    Author, AuthorFollow, Book, Bookmark, CartItem, Category, Discussion,
    Favourite, Hold, Loan, Notification, ReaderAnnotation, ReaderFollow,
    ReaderPreference, ReadingChallenge, ReadingClub, ReadingGoal, ReadingProgress,
    Review, Shelf, UserProfile, WishlistItem,
)
from .platform import book_snapshot, log_book_edit
from .permissions import CanReadBookResource, IsClubOwnerOrReadOnly, IsStaffOrReadOnly, IsUserOrReadOnly
from .resources import RESOURCE_TYPES, resource_content_type
from .serializers import (
    AuthorFollowSerializer, AuthorSerializer, BookSerializer, BookmarkSerializer,
    CartItemSerializer, CategorySerializer, DiscussionSerializer, FavouriteSerializer,
    HoldSerializer, LoanSerializer, NotificationSerializer, ProfileSerializer,
    ReaderAnnotationSerializer, ReaderFollowSerializer, ReaderPreferenceSerializer,
    ReadingChallengeSerializer, ReadingClubSerializer, ReadingGoalSerializer,
    ReadingProgressSerializer, RegisterSerializer, ReviewSerializer, ShelfSerializer,
    UserProfileSerializer, WishlistItemSerializer,
)


class CatalogConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = 'catalog_conflict'


class CatalogOrderingFilter(filters.OrderingFilter):
    def get_ordering(self, request, queryset, view):
        fields = super().get_ordering(request, queryset, view)
        ordering = [F('rating').desc(nulls_last=True) if field == '-rating' else field for field in fields]
        return [*ordering, 'pk']


MISSING_COVER = Q(cover_image__isnull=True) | Q(cover_image='')
MISSING_FILE = (
    (Q(pdf_file__isnull=True) | Q(pdf_file='')) &
    (Q(epub_file__isnull=True) | Q(epub_file='')) &
    (Q(audio_file__isnull=True) | Q(audio_file='')) & Q(source_url='')
)


class BookFilters(catalog_filters.FilterSet):
    title = catalog_filters.CharFilter(lookup_expr='icontains')
    author_name = catalog_filters.CharFilter(field_name='author__name', lookup_expr='icontains')
    isbn = catalog_filters.CharFilter(method='filter_isbn')
    year_from = catalog_filters.NumberFilter(field_name='publication_year', lookup_expr='gte')
    year_to = catalog_filters.NumberFilter(field_name='publication_year', lookup_expr='lte')
    missing_cover = catalog_filters.BooleanFilter(method='filter_missing_cover')
    missing_file = catalog_filters.BooleanFilter(method='filter_missing_file')

    def filter_isbn(self, queryset, name, value):
        return queryset.alias(
            normalized_isbn=Lower(Replace(Replace('isbn', Value('-'), Value('')), Value(' '), Value(''))),
        ).filter(normalized_isbn=value.replace('-', '').replace(' ', '').lower())

    def filter_missing_cover(self, queryset, name, value):
        return queryset.filter(MISSING_COVER if value else ~MISSING_COVER)

    def filter_missing_file(self, queryset, name, value):
        return queryset.filter(MISSING_FILE if value else ~MISSING_FILE)

    language = catalog_filters.CharFilter(lookup_expr='icontains')
    media_format = catalog_filters.ChoiceFilter(
        choices=[('pdf', 'PDF'), ('epub', 'EPUB'), ('audio', 'Audiobook')],
        method='filter_format',
    )

    class Meta:
        model = Book
        fields = ['author', 'categories', 'language', 'publication_year', 'availability', 'public_domain', 'work']

    def filter_format(self, queryset, name, value):
        field = {'pdf': 'pdf_file', 'epub': 'epub_file', 'audio': 'audio_file'}[value]
        return queryset.filter(**{f'{field}__isnull': False}).exclude(**{field: ''})


class CatalogWriteMixin:
    duplicate_errors = {
        'unique_book_isbn': {'isbn': 'A book with this ISBN already exists.'},
        'unique_category_name': {'name': 'A category with this name already exists.'},
    }

    def save_catalog_record(self, serializer, **kwargs):
        try:
            with transaction.atomic():
                serializer.save(**kwargs)
        except IntegrityError as exc:
            cause = exc.__cause__
            constraint = getattr(getattr(cause, 'diag', None), 'constraint_name', None)
            if constraint in self.duplicate_errors:
                raise ValidationError(self.duplicate_errors[constraint]) from exc
            raise

    def perform_create(self, serializer):
        self.save_catalog_record(serializer)

    def perform_update(self, serializer):
        self.save_catalog_record(serializer)


@extend_schema_view(
    list=extend_schema(
        auth=[],
        description='Browse and search the public catalog. Combine filters including media_format=pdf. Use ordering=title, ordering=-created_at, or ordering=-rating.',
    ),
    retrieve=extend_schema(auth=[], responses={200: BookSerializer, 404: OpenApiResponse(description='Book not found.')}),
    create=extend_schema(
        description='Staff only. Send JSON for metadata or multipart form data when including a cover or PDF.',
        responses={
            201: BookSerializer,
            400: OpenApiResponse(description='A field is invalid or an ISBN is duplicated.'),
            401: OpenApiResponse(description='A valid JWT is required.'),
            403: OpenApiResponse(description='Staff access is required.'),
        },
        examples=[
            OpenApiExample('Create a book', value={'title': 'The Time Machine', 'author': 1, 'categories': [2], 'public_domain': True}, request_only=True),
            OpenApiExample(
                'Book created',
                value={'id': 12, 'title': 'The Time Machine', 'author': 1, 'author_name': 'H. G. Wells',
                       'categories': [2], 'category_names': ['Science Fiction'], 'cover_image': None,
                       'pdf_file': None, 'public_domain': True, 'created_at': '2026-12-09T10:00:00Z'},
                response_only=True,
            ),
            OpenApiExample('Validation error', value={'title': ['This field is required.']}, response_only=True, status_codes=['400']),
            OpenApiExample('Permission denied', value={'detail': 'You do not have permission to perform this action.'}, response_only=True, status_codes=['403']),
        ],
    ),
    partial_update=extend_schema(description='Staff only. Omitted files remain unchanged. Send JSON null to remove a file.'),
    destroy=extend_schema(description='Staff only. Delete the book and clean up any files no other record references.'),
)
class BookViewSet(CatalogWriteMixin, viewsets.ModelViewSet):
    queryset = Book.objects.select_related('author').prefetch_related('categories', 'reviews').order_by('pk')
    serializer_class = BookSerializer
    filter_backends = [filters.SearchFilter, DjangoFilterBackend, CatalogOrderingFilter]
    ordering_fields = ['title', 'created_at', 'rating']
    ordering = ['created_at']
    search_fields = ['title', 'author__name', 'categories__name', 'isbn', 'narrator', 'description']
    filterset_class = BookFilters
    permission_classes = [IsStaffOrReadOnly]

    @transaction.atomic
    def perform_create(self, serializer):
        self.save_catalog_record(serializer, uploaded_by=self.request.user)
        log_book_edit(serializer.instance, self.request.user, 'create')

    def perform_update(self, serializer):
        before = book_snapshot(serializer.instance)
        self.save_catalog_record(serializer)
        log_book_edit(serializer.instance, self.request.user, 'update', before)

    def perform_destroy(self, instance):
        log_book_edit(instance, self.request.user, 'delete', book_snapshot(instance))
        instance.delete()

    @extend_schema(responses=BookSerializer(many=True))
    @action(detail=True)
    def related(self, request, pk=None):
        book = self.get_object()
        candidates = self.queryset.exclude(pk=book.pk).exclude(work_id=book.work_id) if book.work_id else self.queryset.exclude(pk=book.pk)
        categories = book.categories.values_list('pk', flat=True)
        shared = candidates.filter(Q(author_id=book.author_id) | Q(categories__in=categories)).distinct()
        return Response(self.get_serializer(shared[:6], many=True).data)

    def get_queryset(self):
        if self.action in ('update', 'partial_update', 'destroy'):
            return Book.objects.select_for_update()
        queryset = super().get_queryset()
        if self.action == 'list':
            ratings = Review.objects.filter(book_id=OuterRef('pk')).order_by().values('book')
            queryset = queryset.annotate(rating=Subquery(ratings.annotate(average=Avg('rating')).values('average')))
        return queryset

    def filter_queryset(self, queryset):
        return super().filter_queryset(queryset) if self.action == 'list' else queryset

    @extend_schema(
        description='Covers are public. Other resources require staff access unless the book is marked public domain.',
        parameters=[OpenApiParameter('field', str, OpenApiParameter.PATH, enum=list(RESOURCE_TYPES))],
        responses={
            (200, 'application/pdf'): OpenApiTypes.BINARY,
            (200, 'image/*'): OpenApiTypes.BINARY,
            (200, 'audio/*'): OpenApiTypes.BINARY,
            (200, 'application/epub+zip'): OpenApiTypes.BINARY,
            401: OpenApiResponse(description='Authentication is required for this resource.'),
            403: OpenApiResponse(description='The account cannot access this resource.'),
            404: OpenApiResponse(description='No such book or resource.'),
        },
    )
    @action(detail=True, url_path=r'resources/(?P<field>cover_image|pdf_file|epub_file|audio_file)')
    def resource(self, request, field, **kwargs):
        book = self.get_object()
        if field != 'cover_image' and not CanReadBookResource().has_object_permission(request, self, book):
            self.permission_denied(request)
        file = getattr(book, field)
        content_type = resource_content_type(field, file.name) if file else None
        if not content_type:
            raise Http404
        try:
            response = FileResponse(
                file.open('rb'), content_type=content_type, as_attachment=field == 'epub_file',
            )
        except FileNotFoundError as exc:
            raise Http404 from exc
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        return response

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


@extend_schema(responses=ProfileSerializer)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def profile(request):
    return Response(ProfileSerializer(request.user).data)


class AuthorViewSet(viewsets.ModelViewSet):
    queryset = Author.objects.order_by('pk')
    serializer_class = AuthorSerializer
    permission_classes = [IsStaffOrReadOnly]


    @extend_schema(responses={
        204: None,
        401: OpenApiResponse(description='A valid JWT is required.'),
        403: OpenApiResponse(description='Staff access is required.'),
        404: OpenApiResponse(description='Author not found.'),
        409: OpenApiResponse(description='The author still has books assigned.'),
    })
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as exc:
            raise CatalogConflict('Reassign or remove this author’s books before deleting the author.') from exc


class CategoryViewSet(CatalogWriteMixin, viewsets.ModelViewSet):
    queryset = Category.objects.order_by('pk')
    serializer_class = CategorySerializer
    permission_classes = [IsStaffOrReadOnly]


class FavouriteViewSet(viewsets.ModelViewSet):
    queryset = Favourite.objects.all()
    serializer_class = FavouriteSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            self.queryset.filter(user=self.request.user)
            .select_related('book__author')
            .prefetch_related('book__categories', 'book__reviews')
            .order_by('pk')
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, IsUserOrReadOnly]
    queryset = Review.objects.select_related('user').order_by('pk')
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['book']

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ReadingProgressViewSet(viewsets.ModelViewSet):
    serializer_class = ReadingProgressSerializer
    permission_classes = [IsAuthenticated]
    queryset = ReadingProgress.objects.select_related('book__author').order_by('-last_read_at', '-pk')
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['book']

    def get_queryset(self):
        return self.queryset.filter(user=self.request.user)

    @extend_schema(responses={200: ReadingProgressSerializer, 201: ReadingProgressSerializer})
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = dict(serializer.validated_data)
        book = values.pop('book')
        progress, created = ReadingProgress.objects.update_or_create(
            user=request.user, book=book, defaults=values,
        )
        response_status = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(self.get_serializer(progress).data, status=response_status)


class BookmarkViewSet(viewsets.ModelViewSet):
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['book']
    queryset = Bookmark.objects.all()
    serializer_class = BookmarkSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return self.queryset.filter(user=self.request.user).order_by('pk')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


@extend_schema(methods=['GET'], responses=ReaderPreferenceSerializer)
@extend_schema(methods=['PATCH'], request=ReaderPreferenceSerializer, responses=ReaderPreferenceSerializer)
@api_view(['GET', 'PATCH'])
@permission_classes([IsAuthenticated])
def reader_preferences(request):
    preference, _ = ReaderPreference.objects.get_or_create(user=request.user)
    if request.method == 'PATCH':
        serializer = ReaderPreferenceSerializer(preference, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
    return Response(ReaderPreferenceSerializer(preference).data)


class ReaderAnnotationViewSet(viewsets.ModelViewSet):
    queryset = ReaderAnnotation.objects.all()
    serializer_class = ReaderAnnotationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return self.queryset.filter(user=self.request.user).order_by('-created_at', '-pk')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


@extend_schema(methods=['GET'], responses=ReadingGoalSerializer)
@extend_schema(methods=['PATCH'], request=ReadingGoalSerializer, responses=ReadingGoalSerializer)
@api_view(['GET', 'PATCH'])
@permission_classes([IsAuthenticated])
def reading_goal(request):
    goal, _ = ReadingGoal.objects.get_or_create(user=request.user)
    if request.method == 'PATCH':
        serializer = ReadingGoalSerializer(goal, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
    return Response(ReadingGoalSerializer(goal).data)


class ShelfViewSet(viewsets.ModelViewSet):
    queryset = Shelf.objects.all()
    serializer_class = ShelfSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return self.queryset.filter(user=self.request.user).order_by('pk')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class AuthorFollowViewSet(viewsets.ModelViewSet):
    queryset = AuthorFollow.objects.all()
    serializer_class = AuthorFollowSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return self.queryset.filter(user=self.request.user).order_by('pk')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ReaderFollowViewSet(viewsets.ModelViewSet):
    queryset = ReaderFollow.objects.all()
    serializer_class = ReaderFollowSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return self.queryset.filter(follower=self.request.user).order_by('pk')

    def perform_create(self, serializer):
        serializer.save(follower=self.request.user)


class ReadingClubViewSet(viewsets.ModelViewSet):
    serializer_class = ReadingClubSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, IsClubOwnerOrReadOnly]
    queryset = ReadingClub.objects.order_by('pk')

    def perform_create(self, serializer):
        club = serializer.save(owner=self.request.user)
        club.members.add(self.request.user)


class DiscussionViewSet(viewsets.ModelViewSet):
    serializer_class = DiscussionSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, IsUserOrReadOnly]
    queryset = Discussion.objects.select_related('user').order_by('pk')
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['book', 'club']

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ReadingChallengeViewSet(viewsets.ModelViewSet):
    serializer_class = ReadingChallengeSerializer
    permission_classes = [IsStaffOrReadOnly]
    queryset = ReadingChallenge.objects.order_by('pk')


@extend_schema(methods=['GET'], responses=UserProfileSerializer)
@extend_schema(methods=['PATCH'], request=UserProfileSerializer, responses=UserProfileSerializer)
@api_view(['GET', 'PATCH'])
@permission_classes([IsAuthenticated])
def public_profile(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'PATCH':
        serializer = UserProfileSerializer(profile, data=request.data, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        old_name = profile.avatar.name
        serializer.save()
        if old_name and old_name != profile.avatar.name:
            storage = profile.avatar.storage
            transaction.on_commit(lambda: storage.delete(old_name), robust=True)
    return Response(UserProfileSerializer(profile, context={'request': request}).data)


class PrivateUserViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return self.queryset.filter(user=self.request.user).order_by('pk')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class LoanViewSet(PrivateUserViewSet):
    queryset = Loan.objects.all()
    serializer_class = LoanSerializer


class HoldViewSet(PrivateUserViewSet):
    queryset = Hold.objects.all()
    serializer_class = HoldSerializer


class CartItemViewSet(PrivateUserViewSet):
    queryset = CartItem.objects.all()
    serializer_class = CartItemSerializer


class WishlistItemViewSet(PrivateUserViewSet):
    queryset = WishlistItem.objects.all()
    serializer_class = WishlistItemSerializer


class NotificationViewSet(PrivateUserViewSet):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
