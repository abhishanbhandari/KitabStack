import csv
from io import StringIO

from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import generics, mixins, serializers, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from .models import Book, CatalogEdit, CatalogIssue, Collection, ReadingStatus, Shelf, UserProfile, Work
from .permissions import IsStaffOrReadOnly
from .resources import resource_content_type
from .serializers import BookSerializer, ShelfSerializer, UserProfileSerializer


def book_snapshot(book):
    return {
        'title': book.title, 'author': book.author_id, 'categories': sorted(book.categories.values_list('pk', flat=True)),
        'description': book.description, 'source_url': book.source_url, 'work': book.work_id,
        'edition_name': book.edition_name, 'isbn': book.isbn, 'language': book.language,
        'public_domain': book.public_domain, 'cover_credit': book.cover_credit,
        'publication_year': book.publication_year, 'availability': book.availability,
        **{field: getattr(book, field).name for field in ('cover_image', 'pdf_file', 'epub_file', 'audio_file')},
    }


def log_book_edit(book, actor, action_name, previous=None):
    before = previous or {}
    after = {} if action_name == 'delete' else book_snapshot(book)
    changes = {field: {'before': before.get(field), 'after': after.get(field)}
               for field in before.keys() | after.keys() if before.get(field) != after.get(field)}
    if changes or action_name != 'update':
        CatalogEdit.objects.create(book=book, actor=actor, action=action_name, title=book.title, changes=changes)


class WorkSerializer(serializers.ModelSerializer):
    def validate_author(self, author):
        if self.instance and author.pk != self.instance.author_id and self.instance.editions.exists():
            raise serializers.ValidationError('Remove or reassign the editions before changing the author.')
        return author

    author_name = serializers.CharField(source='author.name', read_only=True)

    class Meta:
        model = Work
        fields = ['id', 'title', 'author', 'author_name']


class CollectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Collection
        fields = ['id', 'name', 'description', 'books']


class ReadingStatusSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source='book.title', read_only=True)

    class Meta:
        model = ReadingStatus
        fields = ['id', 'book', 'title', 'state', 'updated_at']
        read_only_fields = ['id', 'updated_at']


class IssueSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source='book.title', read_only=True)

    class Meta:
        model = CatalogIssue
        fields = ['id', 'book', 'title', 'reason', 'status', 'resolution', 'created_at']
        read_only_fields = ['id', 'status', 'resolution', 'created_at']


class IssueResolutionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CatalogIssue
        fields = ['status', 'resolution']


class CatalogEditSerializer(serializers.ModelSerializer):
    actor = serializers.CharField(source='actor.username', read_only=True, default=None)

    class Meta:
        model = CatalogEdit
        fields = ['id', 'book', 'actor', 'title', 'action', 'changes', 'created_at']


class WorkViewSet(viewsets.ModelViewSet):
    queryset = Work.objects.select_related('author').order_by('title', 'pk')
    serializer_class = WorkSerializer
    permission_classes = [IsStaffOrReadOnly]


class CollectionViewSet(viewsets.ModelViewSet):
    queryset = Collection.objects.prefetch_related('books').order_by('name', 'pk')
    serializer_class = CollectionSerializer
    permission_classes = [IsStaffOrReadOnly]


class ReadingStatusViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.DestroyModelMixin,
                           viewsets.GenericViewSet):
    queryset = ReadingStatus.objects.select_related('book').order_by('-updated_at', 'pk')
    serializer_class = ReadingStatusSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return self.queryset.none()
        return self.queryset.filter(user=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item, created = ReadingStatus.objects.update_or_create(
            user=request.user, book=serializer.validated_data['book'],
            defaults={'state': serializer.validated_data['state']},
        )
        return Response(self.get_serializer(item).data, status=201 if created else 200)


class IssueViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    queryset = CatalogIssue.objects.select_related('book').order_by('status', '-created_at', '-pk')
    serializer_class = IssueSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return self.queryset.none()
        if self.request.user.is_staff:
            return self.queryset
        return self.queryset.filter(reporter=self.request.user)

    def perform_create(self, serializer):
        serializer.save(reporter=self.request.user)

    @extend_schema(request=IssueResolutionSerializer, responses=IssueSerializer)
    @action(detail=True, methods=['patch'], permission_classes=[IsAdminUser])
    def resolve(self, request, pk=None):
        issue = self.get_object()
        serializer = IssueResolutionSerializer(issue, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(self.get_serializer(issue).data)


class CatalogEditViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = CatalogEdit.objects.select_related('actor').order_by('-created_at', '-pk')
    serializer_class = CatalogEditSerializer
    permission_classes = [IsAdminUser]


class PublicProfileDetail(generics.RetrieveAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [AllowAny]

    def get_object(self):
        return get_object_or_404(UserProfile.objects.select_related('user'), user__username=self.kwargs['username'], is_public=True)


class PublicShelfDetail(generics.RetrieveAPIView):
    serializer_class = ShelfSerializer
    permission_classes = [AllowAny]
    queryset = Shelf.objects.filter(is_public=True).prefetch_related('books')


@extend_schema(responses={(200, 'image/*'): OpenApiTypes.BINARY})
@api_view(['GET'])
@permission_classes([AllowAny])
def reader_avatar(request, username):
    profile = get_object_or_404(UserProfile.objects.select_related('user'), user__username=username)
    if not profile.is_public and request.user != profile.user:
        raise Http404
    mime = resource_content_type('cover_image', profile.avatar.name) if profile.avatar else None
    if not mime:
        raise Http404
    try:
        response = FileResponse(profile.avatar.open('rb'), content_type=mime)
    except FileNotFoundError as exc:
        raise Http404 from exc
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


@extend_schema(responses=inline_serializer(name='StaffCatalogSummary', fields={
    'total': serializers.IntegerField(), 'missing_cover': serializers.IntegerField(),
    'missing_file': serializers.IntegerField(), 'open_issues': serializers.IntegerField(),
}))
@api_view(['GET'])
@permission_classes([IsAdminUser])
def staff_summary(request):
    from .views import MISSING_COVER, MISSING_FILE

    return Response({
        'total': Book.objects.count(), 'missing_cover': Book.objects.filter(MISSING_COVER).count(),
        'missing_file': Book.objects.filter(MISSING_FILE).count(),
        'open_issues': CatalogIssue.objects.filter(status=CatalogIssue.Status.OPEN).count(),
    })


class CatalogImportSerializer(serializers.Serializer):
    csv = serializers.CharField(max_length=150_000, trim_whitespace=False)
    commit = serializers.BooleanField(default=False)


@extend_schema(request=CatalogImportSerializer, responses=inline_serializer(
    name='CatalogImportResult', fields={'rows': serializers.ListField(), 'created': serializers.IntegerField()},
))
@api_view(['POST'])
@permission_classes([IsAdminUser])
def catalog_import(request):
    payload = CatalogImportSerializer(data=request.data)
    payload.is_valid(raise_exception=True)
    allowed = {'title', 'author', 'categories', 'isbn', 'language', 'publication_year', 'description',
               'public_domain', 'work', 'edition_name', 'source_url', 'cover_credit'}
    try:
        reader = csv.DictReader(StringIO(payload.validated_data['csv'].lstrip('\ufeff')), strict=True)
        headers = reader.fieldnames or []
        if not {'title', 'author', 'categories'} <= set(headers) or set(headers) - allowed or len(headers) != len(set(headers)):
            raise ValidationError({'csv': 'Use unique supported columns including title, author and categories.'})
        inputs = list(reader)
    except csv.Error as exc:
        raise ValidationError({'csv': 'The CSV could not be parsed.'}) from exc
    if not 1 <= len(inputs) <= 200:
        raise ValidationError({'csv': 'Include between 1 and 200 records.'})

    records, rows, seen = [], [], set()
    for line, raw in enumerate(inputs, 2):
        if None in raw or None in raw.values():
            rows.append({'line': line, 'title': raw.get('title', ''), 'errors': {'csv': ['Column count does not match the header.']}})
            continue
        data = {key: value.strip() for key, value in raw.items() if value.strip()}
        data['categories'] = [value.strip() for value in raw['categories'].split('|') if value.strip()]
        serializer = BookSerializer(data=data, context={'request': request})
        valid = serializer.is_valid()
        errors = dict(serializer.errors)
        if valid:
            entry = serializer.validated_data
            isbn = entry.get('isbn')
            edition = entry.get('edition_name', '')
            identity = ('isbn', isbn) if isbn else ('edition', entry['author'].pk, entry['title'].casefold(), edition.casefold())
            if identity in seen:
                errors['isbn' if isbn else 'title'] = ['Repeated in this CSV.']
            elif not isbn and Book.objects.filter(
                author=entry['author'], title__iexact=entry['title'], edition_name__iexact=edition,
            ).exists():
                errors['title'] = ['An edition with this title, author and edition name already exists. Add a distinct edition name or ISBN.']
            seen.add(identity)
        rows.append({'line': line, 'title': raw['title'], 'errors': errors})
        records.append(serializer)

    if not payload.validated_data['commit']:
        return Response({'rows': rows, 'created': 0})
    if any(row['errors'] for row in rows):
        return Response({'rows': rows, 'created': 0}, status=400)
    try:
        with transaction.atomic():
            for serializer in records:
                book = serializer.save(uploaded_by=request.user)
                log_book_edit(book, request.user, 'create')
    except IntegrityError as exc:
        raise ValidationError({'csv': 'The catalog changed during import. Preview the rows again.'}) from exc
    return Response({'rows': rows, 'created': len(records)}, status=201)
