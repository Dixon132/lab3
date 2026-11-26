import time
import httpx
from fastapi import HTTPException

from app.config import settings


def _base_url() -> str:
    url = settings.inference_url.strip().rstrip("/")
    if not url:
        raise HTTPException(status_code=503, detail="INFERENCE_URL no está configurada en el backend.")
    return url


def _headers() -> dict[str, str]:
    return {"X-API-Token": settings.inference_api_token} if settings.inference_api_token else {}


async def inferir_frame(img_bytes: bytes, filename: str = "frame.jpg") -> dict:
    url = f"{_base_url()}/infer"
    async with httpx.AsyncClient(timeout=45.0) as client:
        try:
            resp = await client.post(
                url,
                files={"file": (filename, img_bytes, "image/jpeg")},
                headers=_headers(),
            )
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as e:
            raise HTTPException(status_code=502, detail=f"Error al contactar endpoint de inferencia: {e}")


async def inferir_placa_imagen(img_bytes: bytes, filename: str = "placa.jpg") -> dict:
    url = f"{_base_url()}/infer/placa"
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.post(
                url,
                files={"file": (filename, img_bytes, "image/jpeg")},
                headers=_headers(),
            )
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as e:
            raise HTTPException(status_code=502, detail=f"Error al consultar OCR de inferencia: {e}")


async def redactar_agente(pregunta: str, datos: dict, respuesta_base: str) -> dict | None:
    """Pide al LLM del pod que redacte la respuesta. Devuelve None si no está disponible (se usa el respaldo)."""
    url = settings.inference_url.strip().rstrip("/")
    if not url:
        return None
    try:
        async with httpx.AsyncClient(timeout=settings.agente_llm_timeout_s) as client:
            resp = await client.post(f"{url}/agente/redactar", headers=_headers(),
                                     json={"pregunta": pregunta, "datos": datos, "respuesta_base": respuesta_base})
            resp.raise_for_status()
            return resp.json()
    except Exception:
        return None


async def verificar_estado_inferencia() -> dict:
    url = settings.inference_url.strip().rstrip("/")
    if not url:
        return {"online": False, "url": "", "error": "INFERENCE_URL no configurada", "latencia_ms": None}
    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=8.0) as client:
        try:
            resp = await client.get(f"{url}/health")
            lat = round((time.perf_counter() - t0) * 1000, 1)
            if resp.is_success:
                return {"online": True, "url": url, "latencia_ms": lat, "detalle": resp.json()}
            return {"online": False, "url": url, "latencia_ms": lat, "error": f"HTTP {resp.status_code}"}
        except Exception as e:
            return {"online": False, "url": url, "latencia_ms": None, "error": str(e)}
