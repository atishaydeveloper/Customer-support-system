import tempfile
from pathlib import Path

from customer_support.utils import image_encoder
from customer_support.llm import image_analyser
from customer_support.api.services.storage_service import upload_image


MAX_IMAGE_SIZE = 5 * 1024 * 1024

ALLOWED_CONTENT_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
}


def process_uploaded_image(
    image_bytes: bytes,
    content_type: str,
    user_id: str,
    conversation_id: str,
    *,
    company_name: str | None = None,
    custom_prompt: str | None = None,
) -> dict:
    """
    Validate, analyze, and upload a customer screenshot.
    Returns its storage path and image analysis.
    """

    if content_type not in ALLOWED_CONTENT_TYPES:
        raise ValueError("Only PNG and JPEG images are supported.")

    if not image_bytes:
        raise ValueError("Uploaded image is empty.")

    if len(image_bytes) > MAX_IMAGE_SIZE:
        raise ValueError("Image cannot exceed 5 MB.")

    suffix = ALLOWED_CONTENT_TYPES[content_type]

    # Reuse the existing path-based image encoder.
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=suffix,
            delete=False,
        ) as temp_file:
            temp_file.write(image_bytes)
            temp_path = Path(temp_file.name)

        encoded_image = image_encoder(temp_path)

    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()

    # Reuse the existing vision analysis function with optional tenant context.
    if custom_prompt or company_name:
        analysed_image = image_analyser(
            encoded_image,
            company_name=company_name,
            custom_prompt=custom_prompt,
        )
    else:
        analysed_image = image_analyser(encoded_image)

    # Upload only after successful image analysis.
    storage_path = upload_image(
        image_bytes=image_bytes,
        user_id=user_id,
        conversation_id=conversation_id,
        content_type=content_type,
    )

    return {
        "storage_path": storage_path,
        "image_analysis": analysed_image,
    }