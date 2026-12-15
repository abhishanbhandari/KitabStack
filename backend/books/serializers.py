from django.contrib.auth.password_validation import validate_password
from django.db.models import Value
from django.db.models.functions import Lower, Replace, Trim
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework.reverse import reverse
from .models import Book, Author, Category, Favourite, Review, ReadingProgress, Bookmark, ReaderPreference, ReaderAnnotation, ReadingGoal, Tag, Shelf, AuthorFollow, UserProfile, ReaderFollow, ReadingClub, Discussion, DiscussionLike, ReviewVote, ModerationReport, ReadingChallenge, Loan, Hold, CartItem, WishlistItem, Notification
from django.contrib.auth.models import User

@extend_schema_field(serializers.FileField)
class BookFileField(serializers.FileField):
    def __init__(self, *args, **kwargs):
        self.resource = kwargs.pop('resource')
        super().__init__(*args, **kwargs)

    def to_representation(self, value):
        if not value:
            return None
        request = self.context.get('request')
        return reverse('book-resource', kwargs={'pk': value.instance.pk, 'field': self.resource}, request=request)


@extend_schema_field(serializers.ImageField)
class BookCoverField(serializers.ImageField):
    def to_representation(self, value):
        if not value:
            return None
        request = self.context.get('request')
        return reverse('book-resource', kwargs={'pk': value.instance.pk, 'field': 'cover_image'}, request=request)


class BookSerializer(serializers.ModelSerializer):
    cover_image = BookCoverField(required=False, allow_null=True, validators=Book._meta.get_field('cover_image').validators)
    pdf_file = BookFileField(resource='pdf_file', required=False, allow_null=True, validators=Book._meta.get_field('pdf_file').validators)
    epub_file = BookFileField(resource='epub_file', required=False, allow_null=True, validators=Book._meta.get_field('epub_file').validators)
    audio_file = BookFileField(resource='audio_file', required=False, allow_null=True, validators=Book._meta.get_field('audio_file').validators)
    author_name = serializers.CharField(source='author.name', read_only=True)
    category_names = serializers.SerializerMethodField()
    average_rating = serializers.SerializerMethodField()

    class Meta:
        model = Book
        fields = [
            'id',
            'title',
            'work', 'edition_name', 'source_url', 'cover_credit',
            'author',
            'categories',
            'author_name',
            'category_names',
            'created_at',
            'cover_image',
            'pdf_file',
            'epub_file',
            'audio_file',
            'isbn', 'publication_year', 'language', 'narrator', 'availability', 'purchase_url',
            'description', 'public_domain', 'download_count',
            'uploaded_by',
            'average_rating',
        ]
        read_only_fields = ['uploaded_by', 'download_count']

    def validate(self, attrs):
        work = attrs.get('work', self.instance.work if self.instance else None)
        author = attrs.get('author', self.instance.author if self.instance else None)
        if work and work.author_id != getattr(author, 'pk', None):
            raise serializers.ValidationError({'work': 'Choose a work by the same author.'})
        return attrs

    def validate_isbn(self, value):
        normalized = value.replace('-', '').replace(' ', '').upper()
        if normalized:
            matches = Book.objects.alias(
                normalized_isbn=Lower(Replace(Replace('isbn', Value('-'), Value('')), Value(' '), Value(''))),
            ).filter(normalized_isbn=normalized.lower())
            if self.instance is not None:
                matches = matches.exclude(pk=self.instance.pk)
            if matches.exists():
                raise serializers.ValidationError('A book with this ISBN already exists.')
        return normalized

    def get_category_names(self, obj) -> list[str]:
        return [category.name for category in obj.categories.all()]

    def get_average_rating(self, obj) -> float | None:
        reviews = obj.reviews.all()
        if not reviews:
            return None
        return round(sum(review.rating for review in reviews) / len(reviews), 1)

class AuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Author
        fields = ['id', 'name', 'bio']


class FavouriteSerializer(serializers.ModelSerializer):
    user = serializers.HiddenField(default=serializers.CurrentUserDefault())
    book_details = BookSerializer(source='book', read_only=True)

    class Meta:
        model = Favourite
        fields = ['id', 'user', 'book', 'book_details']
        read_only_fields = ['id']
        validators = [
            serializers.UniqueTogetherValidator(
                queryset=Favourite.objects.all(),
                fields=['user', 'book'],
            ),
        ]


class ReviewSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(read_only=True, default=serializers.CurrentUserDefault())
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Review
        fields = ['id', 'user', 'username', 'book', 'rating', 'comment', 'created_at']
        read_only_fields = ['id', 'user', 'created_at']
        validators = [
            serializers.UniqueTogetherValidator(
                queryset=Review.objects.all(),
                fields=['user', 'book'],
            ),
        ]

    def validate_rating(self, value):
        if value < 1 or value > 5:
            raise serializers.ValidationError('Rating must be between 1 and 5.')
        return value


class ReadingProgressSerializer(serializers.ModelSerializer):
    book_details = BookSerializer(source='book', read_only=True)

    class Meta:
        model = ReadingProgress
        fields = ['id', 'book', 'book_details', 'location', 'progress_percent', 'last_read_at']
        read_only_fields = ['id', 'last_read_at']


class BookmarkSerializer(serializers.ModelSerializer):
    def validate(self, attrs):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            instance = self.instance
            book = attrs.get('book', instance.book if instance else None)
            location = attrs.get('location', instance.location if instance else '')
            matches = Bookmark.objects.filter(user=request.user, book=book, location=location)
            if instance:
                matches = matches.exclude(pk=instance.pk)
            if matches.exists():
                raise serializers.ValidationError({'location': 'This page is already bookmarked.'})
        return attrs

    class Meta:
        model = Bookmark
        fields = ['id', 'book', 'location', 'label', 'created_at']
        read_only_fields = ['id', 'created_at']


class ReaderPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReaderPreference
        fields = ['theme', 'font_size', 'font_family', 'line_height', 'margin', 'dyslexia_friendly']


class ReaderAnnotationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReaderAnnotation
        fields = ['id', 'book', 'location', 'selected_text', 'note', 'kind', 'created_at']
        read_only_fields = ['id', 'created_at']


class ReadingGoalSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReadingGoal
        fields = ['books_target', 'books_completed', 'updated_at']
        read_only_fields = ['books_completed', 'updated_at']


class ShelfSerializer(serializers.ModelSerializer):
    def validate_name(self, name):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            shelves = Shelf.objects.filter(user=request.user, name=name)
            if self.instance:
                shelves = shelves.exclude(pk=self.instance.pk)
            if shelves.exists():
                raise serializers.ValidationError('You already have a list with this name.')
        return name

    class Meta:
        model = Shelf
        fields = ['id', 'name', 'is_public', 'books']
        read_only_fields = ['id']


class AuthorFollowSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuthorFollow
        fields = ['id', 'author']
        read_only_fields = ['id']

class UserProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    class Meta:
        model = UserProfile
        fields = ['username', 'display_name', 'bio', 'is_public', 'preferred_language', 'avatar']

    avatar = serializers.ImageField(required=False, validators=UserProfile._meta.get_field('avatar').validators)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        data['avatar'] = reverse('reader-avatar', kwargs={'username': instance.user.username}, request=request) if instance.avatar else None
        return data

class ReaderFollowSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReaderFollow
        fields = ['id', 'following']
        read_only_fields = ['id']

class ReadingClubSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReadingClub
        fields = ['id', 'name', 'description', 'book', 'members', 'created_at']
        read_only_fields = ['id', 'members', 'created_at']

class DiscussionSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    class Meta:
        model = Discussion
        fields = ['id', 'club', 'book', 'username', 'body', 'created_at']
        read_only_fields = ['id', 'username', 'created_at']

class ReadingChallengeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReadingChallenge
        fields = ['id', 'title', 'description', 'target_books', 'starts_at', 'ends_at', 'participants']
        read_only_fields = ['id', 'participants']

class LoanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Loan
        fields = ['id', 'book', 'borrowed_at', 'due_at', 'returned_at', 'renewals']
        read_only_fields = ['id', 'borrowed_at', 'returned_at', 'renewals']

class HoldSerializer(serializers.ModelSerializer):
    class Meta:
        model = Hold
        fields = ['id', 'book', 'created_at']
        read_only_fields = ['id', 'created_at']

class CartItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CartItem
        fields = ['id', 'book', 'quantity']
        read_only_fields = ['id']

class WishlistItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = WishlistItem
        fields = ['id', 'book']
        read_only_fields = ['id']

class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'title', 'body', 'kind', 'read', 'created_at']
        read_only_fields = ['id', 'title', 'body', 'kind', 'created_at']

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name']

    def validate_name(self, value):
        matches = Category.objects.alias(normalized_name=Lower(Trim('name'))).filter(normalized_name=value.lower())
        if self.instance is not None:
            matches = matches.exclude(pk=self.instance.pk)
        if matches.exists():
            raise serializers.ValidationError('A category with this name already exists.')
        return value


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password']

    def validate(self, attrs):
        user = User(username=attrs['username'], email=attrs.get('email', ''))
        validate_password(attrs['password'], user=user)
        return attrs

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data.get('email', ''),
            password=validated_data['password']
        )
        return user



class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'is_staff']
        read_only_fields = fields
