"""Определение изображений по содержимому, без доверия имени и MIME клиента."""

import warnings

from PIL import Image, UnidentifiedImageError


def is_image(file):
    position = file.tell()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(file)
            image.verify()
        return True
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError,
            Image.DecompressionBombWarning):
        return False
    finally:
        file.seek(position)
