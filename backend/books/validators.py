import zlib

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from pypdf import PdfReader
from pypdf.errors import PdfReadError


cover_extension = FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])
pdf_extension = FileExtensionValidator(['pdf'])
epub_extension = FileExtensionValidator(['epub'])
audio_extension = FileExtensionValidator(['mp3', 'm4a', 'ogg', 'wav', 'aac', 'flac'])


def validate_cover_size(file):
    if file.size > 5 * 1024 * 1024:
        raise ValidationError('Cover images must be 5 MB or smaller.')


def validate_pdf_content(file):
    if getattr(file, '_committed', False):
        return
    if file.size > 25 * 1024 * 1024:
        raise ValidationError('PDF files must be 25 MB or smaller.')

    position = file.tell()
    try:
        file.seek(0)
        document = PdfReader(file, strict=True)
        if document.is_encrypted or not document.pages:
            raise PdfReadError('Encrypted or empty PDF')
    except (PdfReadError, OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError, zlib.error) as exc:
        raise ValidationError('Upload a readable, unencrypted PDF containing at least one page.') from exc
    finally:
        file.seek(position)
