from pathlib import Path

from django.core.files.storage import storages
from django.db import transaction
from django.db.models import Q
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import Author, Book


RESOURCE_TYPES = {
    'cover_image': {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp',
                    '.gif': 'image/gif', '.bmp': 'image/bmp', '.tif': 'image/tiff', '.tiff': 'image/tiff'},
    'pdf_file': {'.pdf': 'application/pdf'},
    'epub_file': {'.epub': 'application/epub+zip'},
    'audio_file': {'.mp3': 'audio/mpeg', '.m4a': 'audio/mp4', '.ogg': 'audio/ogg',
                   '.wav': 'audio/wav', '.aac': 'audio/aac', '.flac': 'audio/flac'},
}


def resource_content_type(field, name):
    return RESOURCE_TYPES[field].get(Path(name).suffix.lower())


def delete_unreferenced_files(names, using):
    for name in names:
        references = Q()
        for field in RESOURCE_TYPES:
            references |= Q(**{field: name})
        if Book.objects.using(using).filter(references).exists():
            continue
        if not Author.objects.using(using).filter(photo=name).exists():
            storages['default'].delete(name)


@receiver(pre_save, sender=Book)
def capture_previous_files(sender, instance, using, raw=False, **kwargs):
    if not raw and instance.pk:
        instance._previous_files = sender.objects.using(using).filter(pk=instance.pk).values(*RESOURCE_TYPES).first()


@receiver(post_save, sender=Book)
def clean_replaced_files(sender, instance, using, raw=False, **kwargs):
    previous = getattr(instance, '_previous_files', None)
    if raw or not previous:
        return
    names = {name for field, name in previous.items() if name and name != getattr(instance, field).name}
    if names:
        transaction.on_commit(lambda: delete_unreferenced_files(names, using), using=using, robust=True)


@receiver(post_delete, sender=Book)
def clean_deleted_files(sender, instance, using, **kwargs):
    names = {getattr(instance, field).name for field in RESOURCE_TYPES if getattr(instance, field)}
    if names:
        transaction.on_commit(lambda: delete_unreferenced_files(names, using), using=using, robust=True)
