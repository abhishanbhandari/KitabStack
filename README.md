# Kitab Stack — Book Management Platform

A REST API for managing books, authors, and categories, built with Django REST Framework and PostgreSQL. Developed as part of an internship project.

## Windows setup with Docker Desktop

Open PowerShell in the extracted project folder. Start Docker Desktop and use Linux containers.

```powershell
Copy-Item backend/.env.example backend/.env
[guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
notepad backend/.env
```

Paste the generated value into `SECRET_KEY`. Set `DB_PASSWORD` to a strong local password. For an existing PostgreSQL volume, keep the database name, user, and password that originally initialized it.

```powershell
docker compose --env-file backend/.env up --build -d
docker compose --env-file backend/.env ps
docker compose --env-file backend/.env exec backend python manage.py createsuperuser
docker compose --env-file backend/.env exec backend python manage.py test books
docker compose --env-file backend/.env exec backend python manage.py spectacular --validate --fail-on-warn
```

Compose waits for PostgreSQL before running the Django migrations. The React app is at http://localhost:5173/ and Swagger is at http://localhost:8000/api/docs/. The admin is at http://localhost:8000/admin/. If you run PostgreSQL locally on port 5432 too, set `DB_PORT=5433` in `backend/.env` before starting Compose.

To populate a fresh demo database with sample books and placeholder PDFs:

```powershell
docker compose --env-file backend/.env exec backend python manage.py seed_books
```

## Windows setup without Docker

Install Python 3.12 or newer and PostgreSQL 16. Create a PostgreSQL database and role with access to that database. Match the role and database in `backend/.env`. Give the local development role permission to create a temporary database when running tests.

```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py test books
.\.venv\Scripts\python.exe manage.py runserver
```

For the existing React UI, install Node.js 24 and run these commands from the project folder in a second PowerShell window.

```powershell
cd frontend
npm ci
npm run dev
```

## Permissions and uploads

- Visitors can browse, search, and filter books. Staff can create, edit, and delete any book, author, or category. Signed-in readers can still use features such as favourites and reviews.
- Authors with books cannot be deleted. Reassign or delete their books first. Deleting a category only removes its book links.
- Cover uploads accept JPEG, PNG, and WebP up to 5 MiB. PDFs must be readable, unencrypted, and at most 25 MiB. The API parses the PDF before storing it. Use multipart form data to upload files. A metadata-only update keeps existing files. Send JSON `null` for an individual file field to remove it.
- Covers are public. PDF, EPUB, and audio files can be opened by anyone when the book is marked public domain. Other files require a staff JWT. Set the public-domain flag only for resources you can distribute. API clients should follow the resource URLs returned by book endpoints. Serve files through Django’s resource endpoint and keep the upload directory outside any static web root.
- PostgreSQL persists in the Compose volume. Uploaded files persist in `backend/media/`, which is mounted from the project folder. Back up that folder and the database together. Local storage is intended for a single application instance.

## Verify the catalog

1. Open Swagger at http://localhost:8000/api/docs/ and try `GET /api/books/` without a token. Combine `search`, `author` or `categories`, and `ordering=title` or `ordering=-created_at`. Browse by author or category with its ID.
2. Use `POST /api/token/` with your staff account, authorize Swagger with the access token, then create an author, a category, and a book. Try a metadata-only update and confirm its cover and PDF are still present.
3. Try deleting the linked author and expect HTTP 409. Delete the book or reassign it to a different author, then retry. A regular account should receive HTTP 403 for catalog writes.
4. Open a public-domain book's resource URL in a signed-out window. A non-public file should require staff access. The API returns HTTP 401 to signed-out visitors and HTTP 403 to signed-in readers without access.

To stop the Compose stack while retaining records and uploads:

```powershell
docker compose --env-file backend/.env down
```

### Upgrading an existing database

Back up the database and `backend/media/` first. The catalog migration checks for repeated category names (ignoring surrounding spaces and case) and repeated nonblank ISBNs (ignoring spaces, hyphens, and case). If it reports duplicates, reconcile the records in the existing application before retrying the upgrade. The migration preserves your rows and does not merge records for you.

API Endpoints
Authentication
Method	Endpoint	Description
POST	/api/token/	Log in — returns access and refresh JWT tokens
POST	/api/token/refresh/	Get a new access token using a refresh token
POST	/api/register/	Create a new user account
Books
Method	Endpoint	Description
GET	/api/books/	List all books (paginated, supports ?search= and ?author=/?categories= filters)
POST	/api/books/	Create a new book (staff only)
GET	/api/books/{id}/	Retrieve a single book
PUT/PATCH	/api/books/{id}/	Update a book (staff only)
DELETE	/api/books/{id}/	Delete a book (staff only)

GET	/api/books/{id}/resources/{field}/	Open a book cover or permitted digital resource

Book creation/updates that include cover_image or pdf_file must be sent as multipart/form-data, not JSON.

Authors
Method	Endpoint	Description
GET	/api/authors/	List all authors
POST	/api/authors/	Create an author (staff only)
GET	/api/authors/{id}/	Retrieve a single author
PUT/PATCH	/api/authors/{id}/	Update an author (staff only)
DELETE	/api/authors/{id}/	Delete an author (staff only)
Categories
Method	Endpoint	Description
GET	/api/categories/	List all categories
POST	/api/categories/	Create a category (staff only)
GET	/api/categories/{id}/	Retrieve a single category
PUT/PATCH	/api/categories/{id}/	Update a category (staff only)
DELETE	/api/categories/{id}/	Delete a category (staff only)
Interactive documentation

Full interactive API documentation (Swagger UI) is available at:

http://127.0.0.1:8000/api/docs/

Raw OpenAPI schema:

http://127.0.0.1:8000/api/schema/
Authentication Usage
Obtain tokens by logging in:
   POST /api/token/
   Body: { "username": "...", "password": "..." }
Include the access token in the header of protected requests:
   Authorization: Bearer <access_token>
When the access token expires, refresh it:
   POST /api/token/refresh/
   Body: { "refresh": "<refresh_token>" }
Implementation Notes
All three resources (Book, Author, Category) use DRF ModelViewSet for consistency, registered via DefaultRouter.
JWT was chosen over DRF's basic token authentication for token expiry and refresh support, aligning with common industry practice.
Database credentials are kept out of source control via python-decouple and a .env file (excluded via .gitignore).
API documentation is auto-generated from the codebase using drf-spectacular, so it stays in sync with the actual implementation.
The project follows a backend/frontend structure with a React frontend and Docker Compose setup.
Frontend pages
- Login and registration
- Book list with search and author/category filters
- Book detail, add, edit, and delete
- Profile and logout
Roadmap
 Book, Author, Category models and CRUD
 Search, filtering, and pagination
 File uploads (cover images, PDFs)
 Environment-based secrets management
 JWT authentication and permissions
 Automated tests
 Interactive API documentation (Swagger)
 Restructure into backend//frontend/ folders
License
This project was developed for internship/educational purposes.

## Reader and staff features

After starting the stack, load the optional real-edition collection:

```sh
docker compose --env-file backend/.env exec backend python manage.py load_classics
```

This command preserves your existing catalog. It groups the original demo preview records with the sourced editions, publishes the **Classics to start with** collection, and records credits and source pages. Frankenstein and The Picture of Dorian Gray have bundled EPUBs and cover images. Pride and Prejudice has a source cover and links readers to the complete edition at Project Gutenberg. The original `seed_books` command creates sample PDFs for demonstrating the PDF reader.

- Reader profiles are private by default. Existing profiles are set to private during the upgrade because their former visibility flag did not expose a public page. Reading shelves and progress are private. Only lists explicitly shared by their owner are discoverable via their public link.
- In **My Library**, create a list first, then add a title from the book page. Choose **Want to read**, **Currently reading**, or **Finished** on a book page. PDF page navigation saves progress to the signed-in user's account.
- **Staff workspace** shows missing metadata, reports, and edit history. Create works there and assign individual editions in the book form. The workspace also publishes curated collections. Use Django admin to edit or remove collection records after publication.
- CSV import validates rows before it writes them. Include `title,author,categories` as headers and use numeric record IDs for author and categories. Separate multiple category IDs with `|`. Files are attached separately after import. The import commits the whole valid batch together.
- The edit log captures book creation, updates, and deletion through the API and Django admin, plus CSV imports. Demo data commands and direct database edits are outside that activity log.

## Account recovery

The registration page asks for an email address. An existing account needs an email on its Django user record to use **Forgot password?**. For an older local staff account, an administrator can add the address under **Users** in Django admin.

With the local `DEBUG=True` setup and no SMTP server, reset emails are printed to the backend container log. Open the link for your account from:

```sh
docker compose --env-file backend/.env logs --since 5m backend
```

For email delivery, set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_USE_TLS`, and `MAIL_FROM` in `backend/.env`. Set `FRONTEND_ORIGIN` to the address readers use for Kitab Stack so reset links point to the right site. For the existing local Docker install that address is `http://localhost:5173`. Restart the backend after changes. Upgrading this release requires users with older sign-in tokens to sign in again.

## Expanded classics collection

Rerun `python manage.py load_classics` inside the backend container to add the six full EPUB editions. The command reuses your existing catalog entries and keeps their uploads. The additions are Alice's Adventures in Wonderland, Dracula, The Adventures of Sherlock Holmes, The Time Machine, A Tale of Two Cities, and Adventures of Huckleberry Finn. Covers and EPUBs come from their linked Project Gutenberg edition records.
