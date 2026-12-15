from io import BytesIO
from tempfile import TemporaryDirectory

from django.db import IntegrityError, transaction
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image

from books.serializers import BookSerializer

from rest_framework.test import APITestCase
from rest_framework import status 

from django.urls import reverse
from django.contrib.auth.models import User
from books.models import Author, Category, Book

class BookAPITests(APITestCase):
    def test_list_books_returns_200(self):
        url = reverse('book-list')
        response = self.client.get(url) 
        # fake request to the book-list endpoint
        self.assertEqual(response.status_code, status.HTTP_200_OK) 
        # check if the response status code is 200 OK
    def test_create_book_requires_authentication(self):
        url = reverse('book-list')
        data = { 'title': 'Unauthorized Book'}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_book_as_staff(self):
        user = User.objects.create_user(username='testuser', password='testpassword', is_staff=True)
        self.client.force_authenticate(user=user)
        author = Author.objects.create(name='Test Author')
        category = Category.objects.create(name='Test Category')
        url = reverse('book-list')
        data = {'title': 'Authorized Book', 'author': author.id, 'categories': [category.id]}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['uploaded_by'], user.id)


class BookPermissionTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='original-uploader', password='testpassword')
        self.staff = User.objects.create_user(username='catalog-staff', is_staff=True)
        self.other_user = User.objects.create_user(username='other', password='testpassword')
        author = Author.objects.create(name='Test Author')
        category = Category.objects.create(name='Test Category')
        self.book = Book.objects.create(
            title='Owned Book',
            author=author,
            uploaded_by=self.owner,
        )
        self.book.categories.add(category)
        self.detail_url = reverse('book-detail', args=[self.book.id])

    def test_non_owner_cannot_edit_book(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.patch(self.detail_url, {'title': 'Changed Book'})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_non_owner_cannot_delete_book(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_original_uploader_cannot_edit_book_without_staff_access(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.patch(self.detail_url, {'title': 'Updated Book'})
        self.assertEqual(response.status_code, 403)

    def test_staff_can_edit_and_delete_another_upload(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.patch(self.detail_url, {'title': 'Updated Book'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(self.detail_url).status_code, 204)

    def test_reader_cannot_create_book(self):
        self.client.force_authenticate(user=self.other_user)
        self.assertEqual(self.client.post(reverse('book-list'), {'title': 'New Book'}).status_code, 403)


class FavouriteAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='reader', password='testpassword')
        self.other_user = User.objects.create_user(username='other-reader', password='testpassword')
        author = Author.objects.create(name='Test Author')
        self.book = Book.objects.create(title='Favourite Book', author=author)
        self.url = reverse('favourite-list')

    def test_user_can_add_and_list_favourite(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.url, {'book': self.book.id})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['book'], self.book.id)

        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    def test_user_cannot_add_the_same_favourite_twice(self):
        self.client.force_authenticate(user=self.user)
        self.client.post(self.url, {'book': self.book.id})
        response = self.client.post(self.url, {'book': self.book.id})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_cannot_see_or_remove_another_users_favourite(self):
        self.client.force_authenticate(user=self.user)
        favourite = self.client.post(self.url, {'book': self.book.id}).data

        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self.url)
        self.assertEqual(response.data['count'], 0)
        response = self.client.delete(reverse('favourite-detail', args=[favourite['id']]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class ReviewAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='reviewer', password='testpassword')
        self.other_user = User.objects.create_user(username='other-reviewer', password='testpassword')
        author = Author.objects.create(name='Test Author')
        self.book = Book.objects.create(title='Reviewed Book', author=author)
        self.url = reverse('review-list')

    def test_user_can_create_and_list_review_for_book(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.url, {'book': self.book.id, 'rating': 5, 'comment': 'Excellent'})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['username'], self.user.username)

        response = self.client.get(self.url, {'book': self.book.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    def test_non_owner_cannot_edit_or_delete_review(self):
        self.client.force_authenticate(user=self.user)
        review = self.client.post(self.url, {'book': self.book.id, 'rating': 4, 'comment': 'Good'}).data

        self.client.force_authenticate(user=self.other_user)
        detail_url = reverse('review-detail', args=[review['id']])
        response = self.client.patch(detail_url, {'rating': 1})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        response = self.client.delete(detail_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class CatalogAPITests(APITestCase):
    def setUp(self):
        self.staff = User.objects.create_user(username='catalog-manager', is_staff=True)
        self.reader = User.objects.create_user(username='reader')

    def test_author_and_category_crud_requires_staff_for_writes(self):
        for resource in ('author', 'category'):
            with self.subTest(resource=resource):
                list_url = reverse(f'{resource}-list')
                payload = {'name': f'Test {resource}'}
                self.client.force_authenticate(user=None)
                self.assertEqual(self.client.get(list_url).status_code, 200)
                self.assertEqual(self.client.post(list_url, payload).status_code, 401)

                self.client.force_authenticate(user=self.staff)
                response = self.client.post(list_url, payload)
                self.assertEqual(response.status_code, 201)
                detail_url = reverse(f'{resource}-detail', args=[response.data['id']])

                self.client.force_authenticate(user=self.reader)
                self.assertEqual(self.client.get(detail_url).status_code, 200)
                self.assertEqual(self.client.post(list_url, payload).status_code, 403)
                self.assertEqual(self.client.patch(detail_url, {'name': 'Changed'}).status_code, 403)
                self.assertEqual(self.client.delete(detail_url).status_code, 403)

                self.client.force_authenticate(user=self.staff)
                self.assertEqual(self.client.patch(detail_url, {'name': 'Updated'}).status_code, 200)
                self.assertEqual(self.client.delete(detail_url).status_code, 204)

    def test_book_relationships_search_filter_pagination_and_delete(self):
        author = Author.objects.create(name='Mary Shelley')
        fiction = Category.objects.create(name='Fiction')
        gothic = Category.objects.create(name='Gothic')
        self.client.force_authenticate(user=self.staff)
        list_url = reverse('book-list')
        response = self.client.post(list_url, {
            'title': 'Frankenstein', 'author': author.pk, 'categories': [fiction.pk, gothic.pk],
        }, format='json')
        self.assertEqual(response.status_code, 201)
        book_id = response.data['id']
        detail_url = reverse('book-detail', args=[book_id])
        self.assertCountEqual(self.client.get(detail_url).data['categories'], [fiction.pk, gothic.pk])
        self.assertEqual(self.client.get(detail_url).data['author'], author.pk)

        for index in range(5):
            other_book = Book.objects.create(title=f'Demo {index}', author=author)
            other_book.categories.add(fiction)

        page = self.client.get(list_url, {'page': 2})
        self.assertEqual(page.data['count'], 6)
        self.assertEqual([book['id'] for book in page.data['results']], [other_book.pk])
        filtered = self.client.get(list_url, {'search': 'Shelley', 'author': author.pk, 'categories': gothic.pk})
        self.assertEqual([book['id'] for book in filtered.data['results']], [book_id])
        self.assertEqual(self.client.delete(detail_url).status_code, 204)
        self.assertEqual(self.client.get(detail_url).status_code, 404)


class BookUploadTests(APITestCase):
    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        settings_override = override_settings(MEDIA_ROOT=media.name)
        settings_override.enable()
        self.addCleanup(settings_override.disable)
        user = User.objects.create_user(username='uploader', is_staff=True)
        self.client.force_authenticate(user)
        author = Author.objects.create(name='Upload Author')
        self.book = Book.objects.create(title='Upload Test', author=author, uploaded_by=user)
        self.url = reverse('book-detail', args=[self.book.pk])

    def image_bytes(self, format):
        buffer = BytesIO()
        Image.new('RGB', (5, 5)).save(buffer, format=format)
        return buffer.getvalue()

    def test_accepts_valid_cover_and_pdf(self):
        cover = SimpleUploadedFile('cover.png', self.image_bytes('PNG'), 'image/png')
        pdf = SimpleUploadedFile('book.pdf', self.image_bytes('PDF'), 'application/pdf')
        response = self.client.patch(self.url, {'cover_image': cover, 'pdf_file': pdf}, format='multipart')
        self.assertEqual(response.status_code, 200)
        self.book.refresh_from_db()
        self.assertTrue(self.book.cover_image.storage.exists(self.book.cover_image.name))
        self.assertTrue(self.book.pdf_file.storage.exists(self.book.pdf_file.name))

    def test_rejects_wrong_extensions_and_invalid_pdf(self):
        files = [
            ('cover_image', SimpleUploadedFile('cover.txt', self.image_bytes('PNG'))),
            ('pdf_file', SimpleUploadedFile('book.txt', self.image_bytes('PDF'))),
            ('pdf_file', SimpleUploadedFile('book.pdf', b'Plain text')),
            ('pdf_file', SimpleUploadedFile('header.pdf', b'%PDF-1.7\nThis is malformed.')),
            ('cover_image', SimpleUploadedFile('broken.png', b'Not an image.')),
        ]
        for field, file in files:
            with self.subTest(field=field, filename=file.name):
                response = self.client.patch(self.url, {field: file}, format='multipart')
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data)

    def test_rejects_oversized_files(self):
        files = [
            ('cover_image', SimpleUploadedFile('cover.png', self.image_bytes('PNG')), 5),
            ('pdf_file', SimpleUploadedFile('book.pdf', self.image_bytes('PDF')), 25),
        ]
        for field, file, limit in files:
            with self.subTest(field=field):
                file.size = limit * 1024 * 1024 + 1
                serializer = BookSerializer(self.book, data={field: file}, partial=True)
                self.assertFalse(serializer.is_valid())
                self.assertIn(field, serializer.errors)

    def test_metadata_update_preserves_files_and_replacement_cleans_old_file(self):
        cover = SimpleUploadedFile('cover.png', self.image_bytes('PNG'), 'image/png')
        pdf = SimpleUploadedFile('book.pdf', self.image_bytes('PDF'), 'application/pdf')
        self.assertEqual(self.client.patch(self.url, {'cover_image': cover, 'pdf_file': pdf}, format='multipart').status_code, 200)
        self.book.refresh_from_db()
        cover_name, original_pdf = self.book.cover_image.name, self.book.pdf_file.name
        storage = self.book.pdf_file.storage

        self.assertEqual(self.client.patch(self.url, {'description': 'Updated'}, format='json').status_code, 200)
        self.book.refresh_from_db()
        self.assertEqual(self.book.cover_image.name, cover_name)
        self.assertEqual(self.book.pdf_file.name, original_pdf)
        self.assertTrue(storage.exists(original_pdf))

        with self.captureOnCommitCallbacks(execute=True):
            new_file = SimpleUploadedFile('revision.pdf', self.image_bytes('PDF'), 'application/pdf')
            self.assertEqual(self.client.patch(self.url, {'pdf_file': new_file}, format='multipart').status_code, 200)
        self.book.refresh_from_db()
        self.assertFalse(storage.exists(original_pdf))
        self.assertTrue(storage.exists(self.book.pdf_file.name))
        self.assertTrue(storage.exists(cover_name))

        # A legacy record may share a file name. Keep the file until its last reference is gone.
        other = Book.objects.create(title='Other book', author=self.book.author, cover_image=cover_name)
        pdf_name = self.book.pdf_file.name
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.delete(self.url).status_code, 204)
        self.assertFalse(storage.exists(pdf_name))
        self.assertTrue(storage.exists(cover_name))
        with self.captureOnCommitCallbacks(execute=True):
            other.delete()
        self.assertFalse(storage.exists(cover_name))

    def test_removing_pdf_preserves_other_files(self):
        cover = SimpleUploadedFile('cover.png', self.image_bytes('PNG'), 'image/png')
        pdf = SimpleUploadedFile('book.pdf', self.image_bytes('PDF'), 'application/pdf')
        self.assertEqual(self.client.patch(self.url, {'cover_image': cover, 'pdf_file': pdf}, format='multipart').status_code, 200)
        self.book.refresh_from_db()
        cover_name, pdf_name = self.book.cover_image.name, self.book.pdf_file.name
        storage = self.book.pdf_file.storage
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.patch(self.url, {'pdf_file': None}, format='json').status_code, 200)
        self.book.refresh_from_db()
        self.assertFalse(self.book.pdf_file)
        self.assertFalse(storage.exists(pdf_name))
        self.assertTrue(storage.exists(cover_name))

    def test_media_access_is_enforced_on_the_resource_url(self):
        pdf = SimpleUploadedFile('book.pdf', self.image_bytes('PDF'), 'application/pdf')
        response = self.client.patch(self.url, {'pdf_file': pdf}, format='multipart')
        self.assertEqual(response.status_code, 200)
        resource_url = reverse('book-resource', args=[self.book.pk, 'pdf_file'])
        self.assertTrue(response.data['pdf_file'].endswith(resource_url))
        allowed = self.client.get(resource_url)
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed['Content-Type'], 'application/pdf')
        self.assertTrue(b''.join(allowed.streaming_content).startswith(b'%PDF-'))

        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(resource_url).status_code, 401)
        self.client.force_authenticate(User.objects.create_user(username='reader'))
        self.assertEqual(self.client.get(resource_url).status_code, 403)
        self.book.refresh_from_db()
        self.assertEqual(self.client.get(f'/media/{self.book.pdf_file.name}').status_code, 404)

        self.book.public_domain = True
        self.book.save(update_fields=['public_domain'])
        self.client.force_authenticate(user=None)
        public = self.client.get(resource_url)
        self.assertEqual(public.status_code, 200)
        self.assertTrue(b''.join(public.streaming_content).startswith(b'%PDF-'))


class AuthenticationAndSchemaTests(APITestCase):
    def test_password_validation_and_jwt_flow(self):
        self.assertEqual(self.client.post(reverse('register'), {'username': 'reader', 'password': '123'}, format='json').status_code, 400)
        credentials = {'username': 'reader', 'password': 'kitab-test-Password-28'}
        self.assertEqual(self.client.post(reverse('register'), credentials, format='json').status_code, 201)
        self.assertEqual(self.client.get(reverse('profile')).status_code, 401)
        tokens = self.client.post(reverse('token_obtain_pair'), credentials, format='json')
        self.assertEqual(tokens.status_code, 200)
        refreshed = self.client.post(reverse('token_refresh'), {'refresh': tokens.data['refresh']}, format='json')
        self.assertEqual(refreshed.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refreshed.data['access']}")
        self.assertEqual(self.client.get(reverse('profile')).data['username'], credentials['username'])

    def test_swagger_routes_and_upload_schema(self):
        self.assertEqual(self.client.get(reverse('swagger-ui')).status_code, 200)
        response = self.client.get(reverse('schema'))
        self.assertEqual(response.status_code, 200)
        paths = response.data['paths']
        self.assertIn('/api/profile/', paths)
        self.assertIn('multipart/form-data', paths['/api/books/']['post']['requestBody']['content'])
        fields = response.data['components']['schemas']['BookRequest']['properties']
        self.assertEqual(fields['pdf_file']['format'], 'binary')


class ReadingProgressAPITests(APITestCase):
    def test_relocation_updates_single_row_and_filters_by_book(self):
        user = User.objects.create_user(username='reader')
        self.client.force_authenticate(user)
        author = Author.objects.create(name='Author')
        book = Book.objects.create(title='First book', author=author)
        other = Book.objects.create(title='Second book', author=author)
        url = reverse('reading-progress-list')
        created = self.client.post(url, {'book': book.pk, 'location': 'first'}, format='json')
        self.assertEqual(created.status_code, 201)
        updated = self.client.post(url, {'book': book.pk, 'location': 'next'}, format='json')
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data['id'], created.data['id'])
        self.assertEqual(updated.data['location'], 'next')
        self.assertEqual(self.client.get(url, {'book': book.pk}).data['count'], 1)
        self.assertEqual(self.client.get(url, {'book': other.pk}).data['count'], 0)


class CatalogValidationTests(APITestCase):
    def setUp(self):
        self.staff = User.objects.create_user(username='staff', is_staff=True)
        self.client.force_authenticate(self.staff)
        self.author = Author.objects.create(name='H. G. Wells')
        self.category = Category.objects.create(name='Science Fiction')

    def test_author_with_books_cannot_be_deleted(self):
        book = Book.objects.create(title='The Time Machine', author=self.author)
        url = reverse('author-detail', args=[self.author.pk])
        self.assertEqual(self.client.delete(url).status_code, 409)
        self.assertTrue(Book.objects.filter(pk=book.pk, author=self.author).exists())

    def test_duplicate_categories_and_isbns_return_field_errors(self):
        category_url = reverse('category-list')
        duplicate = self.client.post(category_url, {'name': ' science fiction '}, format='json')
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn('name', duplicate.data)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Category.objects.create(name=' Science Fiction ')

        Book.objects.create(title='The Time Machine', author=self.author, isbn='978-0141439976')
        data = {'title': 'Another title', 'author': self.author.pk, 'categories': [self.category.pk],
                'isbn': '9780141439976'}
        response = self.client.post(reverse('book-list'), data, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('isbn', response.data)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Book.objects.create(title='Direct duplicate', author=self.author, isbn='978 0141439976')

    def test_invalid_book_and_ordered_search(self):
        list_url = reverse('book-list')
        invalid = self.client.post(list_url, {'title': ' ', 'author': 99999, 'categories': [99999]}, format='json')
        self.assertEqual(invalid.status_code, 400)
        self.assertIn('title', invalid.data)
        for title in ('War of the Worlds', 'The Time Machine'):
            book = Book.objects.create(title=title, author=self.author)
            book.categories.add(self.category)
        by_title = self.client.get(list_url, {'search': 'Time Machine'})
        self.assertEqual(by_title.data['count'], 1)
        ordered = self.client.get(list_url, {'search': 'Wells', 'categories': self.category.pk, 'ordering': 'title'})
        self.assertEqual([entry['title'] for entry in ordered.data['results']], ['The Time Machine', 'War of the Worlds'])
        by_date = self.client.get(list_url, {'ordering': '-created_at'})
        self.assertEqual([entry['title'] for entry in by_date.data['results']], ['The Time Machine', 'War of the Worlds'])
        self.assertEqual(self.client.get(list_url, {'page': 'not-a-page'}).status_code, 404)


    def test_discovery_filters_and_ratings_apply_before_pagination(self):
        from books.models import Review

        reader = User.objects.create_user(username='catalog-reader')
        for index in range(6):
            Book.objects.create(title=f'Audio {index}', author=self.author, audio_file=f'audio/{index}.mp3')
        first = Book.objects.create(title='First PDF', author=self.author, pdf_file='pdfs/first.pdf')
        second = Book.objects.create(title='Second PDF', author=self.author, pdf_file='pdfs/second.pdf')
        Book.objects.create(title='Unrated PDF', author=self.author, pdf_file='pdfs/unrated.pdf')
        Review.objects.create(user=reader, book=first, rating=3)
        Review.objects.create(user=reader, book=second, rating=5)
        url = reverse('book-list')
        response = self.client.get(url, {'media_format': 'pdf', 'language': 'english', 'ordering': '-rating'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 3)
        self.assertEqual([book['title'] for book in response.data['results']], ['Second PDF', 'First PDF', 'Unrated PDF'])
        self.assertEqual(self.client.get(url, {'media_format': 'unknown'}).status_code, 400)


class LibraryPlatformTests(APITestCase):
    def setUp(self):
        self.staff = User.objects.create_user(username='curator', is_staff=True)
        self.reader = User.objects.create_user(username='private-reader')
        self.author = Author.objects.create(name='Platform Author')
        self.category = Category.objects.create(name='Platform Category')
        self.book = Book.objects.create(title='An existing title', author=self.author)

    def test_staff_import_preview_commit_editions_and_audit(self):
        url = reverse('staff-import')
        payload = {'csv': f'title,author,categories\nImported title,{self.author.pk},{self.category.pk}'}
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.post(url, payload, format='json').status_code, 403)
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.post(url, payload, format='json').data['created'], 0)
        self.assertFalse(Book.objects.filter(title='Imported title').exists())
        self.assertEqual(self.client.post(url, {**payload, 'commit': True}, format='json').status_code, 201)
        book = Book.objects.get(title='Imported title')
        duplicate = self.client.post(url, {**payload, 'commit': True}, format='json')
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn('title', duplicate.data['rows'][0]['errors'])
        self.assertEqual(Book.objects.filter(title='Imported title').count(), 1)
        work = self.client.post(reverse('work-list'), {'title': 'Work', 'author': self.author.pk}, format='json')
        self.assertEqual(work.status_code, 201)
        detail = reverse('book-detail', args=[book.pk])
        self.assertEqual(self.client.patch(detail, {'work': work.data['id'], 'edition_name': 'Second edition'}, format='json').status_code, 200)
        history = self.client.get(reverse('catalog-edit-list')).data
        self.assertEqual(history['count'], 2)
        self.assertEqual(history['results'][0]['changes']['edition_name']['after'], 'Second edition')
        self.assertEqual(self.client.get(reverse('book-list'), {'work': work.data['id']}).data['count'], 1)
        self.assertEqual(self.client.get(reverse('staff-summary')).data['missing_cover'], 2)

    def test_shelves_profiles_and_reader_progress_are_private_until_shared(self):
        self.client.force_authenticate(self.reader)
        profile = reverse('public-profile')
        self.assertFalse(self.client.get(profile).data['is_public'])
        public = reverse('reader-detail', args=[self.reader.username])
        self.assertEqual(self.client.get(public).status_code, 404)
        self.assertEqual(self.client.patch(profile, {'display_name': 'A Reader', 'is_public': True}, format='json').status_code, 200)
        self.assertEqual(self.client.post(reverse('reading-status-list'), {'book': self.book.pk, 'state': 'reading'}, format='json').status_code, 201)
        self.assertEqual(self.client.post(reverse('reading-status-list'), {'book': self.book.pk, 'state': 'finished'}, format='json').status_code, 200)
        shelf = self.client.post(reverse('shelf-list'), {'name': 'My list', 'books': [self.book.pk]}, format='json')
        shared = reverse('public-shelf', args=[shelf.data['id']])
        self.assertEqual(self.client.get(shared).status_code, 404)
        self.client.patch(reverse('shelf-detail', args=[shelf.data['id']]), {'is_public': True}, format='json')
        self.client.force_authenticate(User.objects.create_user(username='other-reader'))
        self.assertEqual(self.client.get(reverse('reading-status-list')).data['count'], 0)
        self.assertEqual(self.client.get(public).data['display_name'], 'A Reader')
        self.assertEqual(self.client.get(shared).data['books'], [self.book.pk])

    def test_catalog_reports_and_resolution_permissions(self):
        self.client.force_authenticate(self.reader)
        issue = self.client.post(reverse('catalog-issue-list'), {'book': self.book.pk, 'reason': 'Incorrect cover'}, format='json')
        self.assertEqual(issue.status_code, 201)
        resolve = reverse('catalog-issue-resolve', args=[issue.data['id']])
        payload = {'status': 'resolved', 'resolution': 'Updated the credit'}
        self.assertEqual(self.client.patch(resolve, payload, format='json').status_code, 403)
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.patch(resolve, payload, format='json').data['status'], 'resolved')

    def test_related_and_separate_advanced_fields(self):
        related = Book.objects.create(title='Another title', author=self.author, publication_year=1902)
        self.client.force_authenticate(self.staff)
        collection = self.client.post(reverse('collection-list'), {'name': 'Modern classics', 'books': [related.pk]}, format='json')
        self.assertEqual(collection.status_code, 201)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(reverse('collection-detail', args=[collection.data['id']])).status_code, 200)
        self.assertEqual(self.client.get(reverse('book-related', args=[self.book.pk])).data[0]['id'], related.pk)
        results = self.client.get(reverse('book-list'), {'title': 'another', 'year_from': 1900, 'year_to': 1910})
        self.assertEqual(results.data['count'], 1)

    def test_pdf_page_progress_and_bookmark_roundtrip(self):
        self.client.force_authenticate(self.reader)
        position = {'book': self.book.pk, 'location': 'pdf:2'}
        self.assertEqual(self.client.post(reverse('reading-progress-list'), {**position, 'progress_percent': 50}, format='json').status_code, 201)
        self.assertEqual(self.client.post(reverse('bookmark-list'), {**position, 'label': 'Page 2'}, format='json').status_code, 201)
        self.assertEqual(self.client.post(reverse('bookmark-list'), position, format='json').status_code, 400)
        self.assertEqual(self.client.get(reverse('bookmark-list'), {'book': self.book.pk}).data['results'][0]['location'], 'pdf:2')


class PasswordResetTests(APITestCase):
    def setUp(self):
        from django.core.cache import cache

        cache.clear()
        self.addCleanup(cache.clear)
        self.user = User.objects.create_user(username='reader-reset', email='reader@example.test', password='ExistingPass-98325')

    @override_settings(
        FRONTEND_ORIGIN='https://library.example.test',
        DEFAULT_FROM_EMAIL='Kitab Stack <library@example.test>',
        MAILERS={'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}},
    )
    def test_password_reset_uses_a_one_time_link_and_revokes_sessions(self):
        from urllib.parse import parse_qs, urlsplit
        from django.core import mail

        before = self.client.post(reverse('token_obtain_pair'), {'username': self.user.username, 'password': 'ExistingPass-98325'})
        self.assertEqual(before.status_code, 200)
        delivery = self.client.post(reverse('password-reset'), {'email': self.user.email})
        unknown = self.client.post(reverse('password-reset'), {'email': 'unknown@example.test'})
        self.assertEqual(delivery.status_code, 202)
        self.assertEqual(delivery.data, unknown.data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        url = next(line for line in mail.outbox[0].body.splitlines() if line.startswith('https://'))
        parsed = urlsplit(url)
        self.assertEqual(parsed.netloc, 'library.example.test')
        self.assertEqual(parsed.path, '/reset-password')
        parts = {key: values[0] for key, values in parse_qs(parsed.fragment).items()}
        confirm = reverse('password-reset-confirm')
        self.assertEqual(self.client.post(confirm, {**parts, 'password': 'password'}).status_code, 400)
        self.assertEqual(self.client.post(confirm, {**parts, 'password': 'Replacement-45784'}).status_code, 204)
        self.assertEqual(self.client.post(confirm, {**parts, 'password': 'CannotReuse-45784'}).status_code, 400)
        self.assertEqual(self.client.get(reverse('profile'), HTTP_AUTHORIZATION=f"Bearer {before.data['access']}").status_code, 401)
        self.assertEqual(self.client.post(reverse('token_refresh'), {'refresh': before.data['refresh']}).status_code, 401)
        self.assertEqual(self.client.post(reverse('token_obtain_pair'), {'username': self.user.username, 'password': 'Replacement-45784'}).status_code, 200)

    def test_invalid_reset_id_and_confirmation_rate_limit(self):
        for _ in range(12):
            response = self.client.post(reverse('password-reset-confirm'), {'uid': 'invalid', 'token': 'no', 'password': 'Replacement-45784'})
            self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.post(reverse('password-reset-confirm'), {'uid': 'invalid', 'token': 'no', 'password': 'Replacement-45784'}).status_code, 429)
