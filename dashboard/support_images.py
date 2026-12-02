from io import BytesIO

from django import forms
from PIL import Image, ImageOps


MAX_BYTES = 4 * 1024 * 1024


def clean_chat_image(upload):
    if upload.size > MAX_BYTES:
        raise forms.ValidationError('Choose an image up to 4 MB.')

    try:
        with Image.open(upload, formats=['JPEG', 'PNG', 'WEBP']) as source:
            if source.width * source.height > 12_000_000:
                raise forms.ValidationError('Choose an image up to 12 megapixels.')
            if getattr(source, 'is_animated', False):
                raise forms.ValidationError('Choose a still image.')
            image = ImageOps.exif_transpose(source).convert('RGBA')
            image.info.clear()
            output = BytesIO()
            image.save(output, format='WEBP', quality=90)
    except (Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        raise forms.ValidationError('Upload a valid JPEG, PNG, or WebP image.') from None
    if output.tell() > MAX_BYTES:
        raise forms.ValidationError('Choose a smaller image.')
    return output.getvalue()
