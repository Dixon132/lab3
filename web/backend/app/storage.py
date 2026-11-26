import base64
import uuid
import httpx

from app.config import settings


async def subir_evidencia(imagen_b64: str, fallback_bytes: bytes | None = None) -> str:
    """Sube la imagen anotada a Supabase Storage si está configurado; si no, devuelve data URL JPEG."""
    raw_bytes = None
    data_uri = imagen_b64 or ""
    if imagen_b64 and "," in imagen_b64:
        try:
            raw_bytes = base64.b64decode(imagen_b64.split(",", 1)[1])
        except Exception:
            raw_bytes = fallback_bytes
    elif fallback_bytes:
        raw_bytes = fallback_bytes
        data_uri = "data:image/jpeg;base64," + base64.b64encode(fallback_bytes).decode("utf-8")

    if raw_bytes and settings.supabase_url and settings.supabase_service_role_key:
        bucket = settings.supabase_storage_bucket or "evidencias"
        filename = f"pasos/{uuid.uuid4().hex}.jpg"
        upload_url = f"{settings.supabase_url.rstrip('/')}/storage/v1/object/{bucket}/{filename}"
        headers = {
            "Authorization": f"Bearer {settings.supabase_service_role_key}",
            "apikey": settings.supabase_service_role_key,
            "Content-Type": "image/jpeg",
            "x-upsert": "true",
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                r = await client.post(upload_url, content=raw_bytes, headers=headers)
                if r.is_success:
                    return f"{settings.supabase_url.rstrip('/')}/storage/v1/object/public/{bucket}/{filename}"
        except Exception:
            pass
    return data_uri
