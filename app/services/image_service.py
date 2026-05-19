import base64
import io
from PIL import Image

from app.core.config import settings


def resize_frame(b64_str):
    img_bytes = base64.b64decode(b64_str)

    img = Image.open(io.BytesIO(img_bytes))

    if (
        img.width <= settings.MAX_IMAGE_SIZE
        and img.height <= settings.MAX_IMAGE_SIZE
    ):
        return b64_str

    img.thumbnail((settings.MAX_IMAGE_SIZE, settings.MAX_IMAGE_SIZE))

    buffer = io.BytesIO()

    img.save(
        buffer,
        format="JPEG",
        quality=settings.JPEG_QUALITY
    )

    return base64.b64encode(buffer.getvalue()).decode("utf-8")