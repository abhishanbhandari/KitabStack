from django.db import models
from django.db.models.functions import Lower, Replace, Trim
from django.contrib.auth.models import User

from .validators import (
    audio_extension, cover_extension, epub_extension, pdf_extension,
    validate_cover_size, validate_pdf_content,
)

class Author(models.Model):
    name = models.CharField(max_length=200)
    bio = models.TextField(blank=True)
    photo = models.ImageField(upload_to='authors/', blank=True, null=True)

    def __str__(self):
        return self.name

class Category(models.Model):
    name = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower(Trim('name')), name='unique_category_name'),
        ]

    def __str__(self):
        return self.name

class Work(models.Model):
    title = models.CharField(max_length=200)
    author = models.ForeignKey(Author, on_delete=models.PROTECT, related_name='works')

    def __str__(self):
        return f'{self.title} — {self.author}'


class Book(models.Model):
    title = models.CharField(max_length=200)
    author = models.ForeignKey(Author, on_delete=models.PROTECT, related_name='books')
    categories = models.ManyToManyField(Category, related_name='books')
    work = models.ForeignKey(Work, on_delete=models.SET_NULL, null=True, blank=True, related_name='editions')
    edition_name = models.CharField(max_length=120, blank=True)
    source_url = models.URLField(max_length=500, blank=True)
    cover_credit = models.CharField(max_length=180, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    cover_image = models.ImageField(
        upload_to='covers/', blank=True, null=True,
        validators=[cover_extension, validate_cover_size],
    )
    pdf_file = models.FileField(
        upload_to='pdfs/', blank=True, null=True,
        validators=[pdf_extension, validate_pdf_content],
    )
    epub_file = models.FileField(upload_to='epubs/', blank=True, null=True, validators=[epub_extension])
    audio_file = models.FileField(upload_to='audiobooks/', blank=True, null=True, validators=[audio_extension])
    isbn = models.CharField(max_length=17, blank=True, db_index=True)
    publication_year = models.PositiveSmallIntegerField(null=True, blank=True, db_index=True)
    language = models.CharField(max_length=50, default='English', db_index=True)
    narrator = models.CharField(max_length=200, blank=True)
    availability = models.CharField(max_length=20, default='available')
    purchase_url = models.URLField(blank=True)
    description = models.TextField(blank=True)
    public_domain = models.BooleanField(default=False)
    download_count = models.PositiveIntegerField(default=0)
    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='uploaded_books',
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower(Replace(Replace('isbn', models.Value('-'), models.Value('')), models.Value(' '), models.Value(''))),
                condition=~models.Q(isbn=''),
                name='unique_book_isbn',
            ),
        ]

    def __str__(self):
        return self.title


class Favourite(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favourites')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='favourites')

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'book'], name='unique_user_book_favourite'),
        ]


class Review(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField()
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'book'], name='unique_user_book_review'),
        ]


class ReadingProgress(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reading_progress')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='reading_progress')
    location = models.CharField(max_length=255, blank=True)
    progress_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    last_read_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'book'], name='unique_user_book_progress')]
        ordering = ['-last_read_at']


class Bookmark(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookmarks')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='bookmarks')
    location = models.CharField(max_length=255)
    label = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'book', 'location'], name='unique_bookmark_location')]


class ReaderPreference(models.Model):
    THEME_CHOICES = [('light', 'Light'), ('dark', 'Dark'), ('sepia', 'Sepia')]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='reader_preference')
    theme = models.CharField(max_length=10, choices=THEME_CHOICES, default='light')
    font_size = models.PositiveSmallIntegerField(default=18)
    font_family = models.CharField(max_length=100, default='serif')
    line_height = models.DecimalField(max_digits=3, decimal_places=1, default=1.6)
    margin = models.PositiveSmallIntegerField(default=24)
    dyslexia_friendly = models.BooleanField(default=False)


class ReaderAnnotation(models.Model):
    KIND_CHOICES = [('highlight', 'Highlight'), ('note', 'Note')]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reader_annotations')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='reader_annotations')
    location = models.CharField(max_length=255)
    selected_text = models.TextField(blank=True)
    note = models.TextField(blank=True)
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, default='highlight')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class ReadingGoal(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='reading_goal')
    books_target = models.PositiveSmallIntegerField(default=12)
    books_completed = models.PositiveSmallIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)


class Tag(models.Model):
    name = models.CharField(max_length=80, unique=True)


class Shelf(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='shelves')
    name = models.CharField(max_length=100)
    is_public = models.BooleanField(default=False)
    books = models.ManyToManyField(Book, blank=True, related_name='shelves')

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'name'], name='unique_user_shelf')]


class AuthorFollow(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='followed_authors')
    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name='followers')

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'author'], name='unique_author_follow')]


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='public_profile')
    display_name = models.CharField(max_length=100, blank=True)
    bio = models.TextField(blank=True)
    is_public = models.BooleanField(default=False)
    preferred_language = models.CharField(max_length=50, blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, validators=[cover_extension, validate_cover_size])


class ReaderFollow(models.Model):
    follower = models.ForeignKey(User, on_delete=models.CASCADE, related_name='following_readers')
    following = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reader_followers')
    class Meta:
        constraints = [models.UniqueConstraint(fields=['follower', 'following'], name='unique_reader_follow')]


class ReadingClub(models.Model):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='owned_clubs')
    members = models.ManyToManyField(User, blank=True, related_name='reading_clubs')
    book = models.ForeignKey(Book, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)


class Discussion(models.Model):
    club = models.ForeignKey(ReadingClub, null=True, blank=True, on_delete=models.CASCADE, related_name='discussions')
    book = models.ForeignKey(Book, null=True, blank=True, on_delete=models.CASCADE, related_name='discussions')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class DiscussionLike(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    discussion = models.ForeignKey(Discussion, on_delete=models.CASCADE, related_name='likes')
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'discussion'], name='unique_discussion_like')]


class ReviewVote(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name='votes')
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'review'], name='unique_review_vote')]


class ModerationReport(models.Model):
    reporter = models.ForeignKey(User, on_delete=models.CASCADE)
    review = models.ForeignKey(Review, null=True, blank=True, on_delete=models.CASCADE)
    discussion = models.ForeignKey(Discussion, null=True, blank=True, on_delete=models.CASCADE)
    reason = models.TextField()
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class ReadingChallenge(models.Model):
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    target_books = models.PositiveSmallIntegerField(default=1)
    starts_at = models.DateField()
    ends_at = models.DateField()
    participants = models.ManyToManyField(User, blank=True, related_name='reading_challenges')


class Loan(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='loans')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='loans')
    borrowed_at = models.DateTimeField(auto_now_add=True)
    due_at = models.DateTimeField()
    returned_at = models.DateTimeField(null=True, blank=True)
    renewals = models.PositiveSmallIntegerField(default=0)


class Hold(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='holds')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='holds')
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'book'], name='unique_user_hold')]


class CartItem(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cart_items')
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField(default=1)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'book'], name='unique_cart_book')]


class WishlistItem(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist_items')
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'book'], name='unique_wishlist_book')]


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    kind = models.CharField(max_length=50, default='system')
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class PromoCode(models.Model):
    code = models.CharField(max_length=40, unique=True)
    percent_off = models.PositiveSmallIntegerField(default=0)
    active = models.BooleanField(default=True)



class ReadingStatus(models.Model):
    class State(models.TextChoices):
        WANT = 'want', 'Want to read'
        READING = 'reading', 'Currently reading'
        FINISHED = 'finished', 'Finished'

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    state = models.CharField(max_length=8, choices=State.choices)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'book'], name='one_reading_status_per_book')]


class Collection(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    books = models.ManyToManyField(Book, blank=True)


class CatalogIssue(models.Model):
    class Status(models.TextChoices):
        OPEN = 'open', 'Open'
        RESOLVED = 'resolved', 'Resolved'

    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    reporter = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    reason = models.CharField(max_length=500)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.OPEN)
    resolution = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class CatalogEdit(models.Model):
    book = models.ForeignKey(Book, on_delete=models.SET_NULL, null=True)
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    title = models.CharField(max_length=200)
    action = models.CharField(max_length=10)
    changes = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
