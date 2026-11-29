import os
from uuid import uuid4

from supabase import create_client


BUCKET_NAME = "conversation-images"
SIGNED_URL_EXPIRY = 3600

supabase_client = None


def get_supabase_client():
    global supabase_client

    if supabase_client is None:
        supabase_url = os.getenv("SUPABASE_URL")
        supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

        if not supabase_url or not supabase_key:
            raise ValueError(
                "Supabase Storage environment variables are missing."
            )

        supabase_client = create_client(
            supabase_url,
            supabase_key,
        )

    return supabase_client


def upload_image(
    image_bytes: bytes,
    user_id: str,
    conversation_id: str,
    content_type: str,
) -> str:
    """
    Upload an image to private Supabase Storage.
    Returns the persistent storage path.
    """

    extensions = {
        "image/png": "png",
        "image/jpeg": "jpg",
    }

    if content_type not in extensions:
        raise ValueError("Only PNG and JPEG images are supported.")

    if not image_bytes:
        raise ValueError("Image cannot be empty.")

    extension = extensions[content_type]

    filename = f"{uuid4()}.{extension}"

    storage_path = (
        f"{user_id}/{conversation_id}/{filename}"
    )

    client = get_supabase_client()

    client.storage.from_(BUCKET_NAME).upload(
        path=storage_path,
        file=image_bytes,
        file_options={
            "content-type": content_type,
            "upsert": "false",
        },
    )

    return storage_path


def create_image_signed_url(
    storage_path: str,
    expires_in: int = SIGNED_URL_EXPIRY,
) -> str:
    """
    Generate a temporary signed URL for a private image.
    """

    client = get_supabase_client()

    response = client.storage.from_(BUCKET_NAME).create_signed_url(
        path=storage_path,
        expires_in=expires_in,
    )

    signed_url = (
        response.get("signedURL")
        or response.get("signedUrl")
    )

    if not signed_url:
        raise RuntimeError("Failed to generate image signed URL.")

    return signed_url