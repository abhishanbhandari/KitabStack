from django.contrib import admin

from .models import Author, Book, CatalogIssue, Category, Collection, Favourite, Review, Work
from .platform import book_snapshot, log_book_edit


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ['title', 'author', 'edition_name', 'language']
    search_fields = ['title', 'author__name', 'isbn']
    list_filter = ['language', 'public_domain']

    def save_model(self, request, obj, form, change):
        old = book_snapshot(Book.objects.get(pk=obj.pk)) if change else None
        super().save_model(request, obj, form, change)
        obj._audit_before = old

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        log_book_edit(form.instance, request.user, 'update' if change else 'create', form.instance._audit_before)

    def delete_model(self, request, obj):
        log_book_edit(obj, request.user, 'delete', book_snapshot(obj))
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for book in queryset:
            log_book_edit(book, request.user, 'delete', book_snapshot(book))
        super().delete_queryset(request, queryset)


admin.site.register([Author, Category, Favourite, Review, Work, Collection, CatalogIssue])
