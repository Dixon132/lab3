"""Agente Conversacional de Control de Peaje (IAM-811).

Requisitos cumplidos:
  - Normaliza placas (mayúsculas, sin guiones ni espacios, validación formato boliviano).
  - Responde exactamente los 4 estados obligatorios SOLO con datos de la BD:
      1. Registrada y con paso
      2. Registrada sin paso
      3. Identificada no registrada
      4. No existe
  - Ante errores probables de OCR (O↔0, I↔1, B↔8, S↔5, Z↔2, G↔6), sugiere coincidencias cercanas ("¿Quisiste decir…?").
  - Usa Gemini API (tier gratuito) con function calling / contexto estrictamente acotado a la BD,
    y cuenta con respuesta determinista de respaldo si GEMINI_API_KEY no está configurada.
"""
import re
from typing import Any
from sqlalchemy.orm import Session

from app.config import settings
from app.inference_client import redactar_agente
from app.models import Paso, Vehiculo

FORMATO_BOLIVIA = re.compile(r"^\d{3,4}[A-Z]{3}$")

CONFUSIONES_OCR = {
    "0": "O", "O": "0",
    "1": "I", "I": "1",
    "8": "B", "B": "8",
    "5": "S", "S": "5",
    "2": "Z", "Z": "2",
    "6": "G", "G": "6",
}


def normalizar_placa(texto: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (texto or "").upper())


def extraer_placa_de_mensaje(mensaje: str) -> str | None:
    """Extrae una posible placa boliviana o token alfanumérico de 6-7 caracteres de un mensaje natural."""
    limpio = (mensaje or "").upper()
    # Buscar patrones tipo 1234-ABC, 1234 ABC, 1234ABC o con confusiones OCR
    candidatos = re.findall(r"\b[0-9OIBSZG]{3,4}[-\s]?[A-Z0-9]{3}\b", limpio)
    if candidatos:
        return normalizar_placa(candidatos[0])
    # Si el usuario escribió solo la placa
    solo = normalizar_placa(limpio)
    if 5 <= len(solo) <= 8 and any(c.isdigit() for c in solo) and any(c.isalpha() for c in solo):
        return solo
    return None


def _es_confusion_ocr(a: str, b: str) -> bool:
    if len(a) != len(b):
        return False
    diffs = [(ca, cb) for ca, cb in zip(a, b) if ca != cb]
    if not diffs or len(diffs) > 2:
        return False
    # Aceptar si las diferencias son confusiones típicas de OCR o a lo sumo 1 carácter distinto
    return all(CONFUSIONES_OCR.get(ca) == cb or CONFUSIONES_OCR.get(cb) == ca for ca, cb in diffs) or len(diffs) == 1


def buscar_coincidencias_cercanas(db: Session, placa_norm: str) -> list[str]:
    if not placa_norm:
        return []
    placas_v = [r[0] for r in db.query(Vehiculo.placa).all()]
    placas_p = [r[0] for r in db.query(Paso.placa_normalizada).distinct().all()]
    universo = sorted(set(placas_v + placas_p))
    return [p for p in universo if p != placa_norm and _es_confusion_ocr(placa_norm, p)][:5]


def consultar_estado_placa_bd(db: Session, placa_entrada: str) -> dict[str, Any]:
    """Ejecuta la consulta real en PostgreSQL y clasifica exactamente en uno de los 4 estados."""
    placa_norm = normalizar_placa(placa_entrada)
    formato_valido = bool(FORMATO_BOLIVIA.match(placa_norm))

    vehiculo = db.query(Vehiculo).filter(Vehiculo.placa == placa_norm).first()
    pasos = (
        db.query(Paso)
        .filter(Paso.placa_normalizada == placa_norm)
        .order_by(Paso.created_at.desc())
        .limit(10)
        .all()
    )

    pasos_data = [
        {
            "id": p.id,
            "fecha": p.created_at.isoformat() if p.created_at else "",
            "caseta": p.caseta.nombre if p.caseta else f"Caseta {p.caseta_id}",
            "categoria": p.categoria_detectada,
            "ejes": p.ejes_detectados,
            "pasajeros": p.pasajeros,
            "monto": float(p.monto),
            "estado": p.estado,
        }
        for p in pasos
    ]

    if vehiculo and pasos:
        estado = "Registrada y con paso"
    elif vehiculo and not pasos:
        estado = "Registrada sin paso"
    elif not vehiculo and pasos:
        estado = "Identificada no registrada"
    else:
        estado = "No existe"

    sugerencias = [] if estado != "No existe" else buscar_coincidencias_cercanas(db, placa_norm)

    return {
        "placa_normalizada": placa_norm,
        "formato_bolivia_valido": formato_valido,
        "estado": estado,
        "vehiculo": {
            "placa": vehiculo.placa,
            "propietario": vehiculo.propietario,
            "categoria": vehiculo.categoria,
            "ejes": vehiculo.ejes,
            "saldo": float(vehiculo.saldo),
            "activo": vehiculo.activo,
        } if vehiculo else None,
        "total_pasos": len(pasos_data),
        "ultimo_paso": pasos_data[0] if pasos_data else None,
        "pasos": pasos_data,
        "sugerencias_ocr": sugerencias,
    }


def _respuesta_determinista(consulta: dict[str, Any]) -> str:
    placa = consulta["placa_normalizada"]
    estado = consulta["estado"]
    v = consulta["vehiculo"]
    up = consulta["ultimo_paso"]
    sugs = consulta["sugerencias_ocr"]

    if estado == "Registrada y con paso":
        return (
            f"**Estado: Registrada y con paso**\n"
            f"- **Placa:** `{placa}` (Propietario: {v['propietario']}, Categoría: {v['categoria']}, Saldo actual: Bs. {v['saldo']:.2f})\n"
            f"- **Último paso:** {up['fecha'][:19].replace('T', ' ')} | **{up['caseta']}** | Categoría detectada: {up['categoria']} ({up['ejes']} ejes) | Monto: **Bs. {up['monto']:.2f}** | Resultado: `{up['estado']}`\n"
            f"- **Total de pasos registrados:** {consulta['total_pasos']}."
        )
    if estado == "Registrada sin paso":
        return (
            f"**Estado: Registrada sin paso**\n"
            f"- La placa `{placa}` está registrada a nombre de **{v['propietario']}** ({v['categoria']}, {v['ejes']} ejes, saldo Bs. {v['saldo']:.2f}), pero **aún no registra ningún paso** por el peaje."
        )
    if estado == "Identificada no registrada":
        return (
            f"**Estado: Identificada no registrada (posible evasión)**\n"
            f"- La placa `{placa}` **NO está registrada** en el padrón de vehículos, pero fue captada por las cámaras ({consulta['total_pasos']} paso/s).\n"
            f"- **Último avistamiento:** {up['fecha'][:19].replace('T', ' ')} en **{up['caseta']}** ({up['categoria']}, {up['ejes']} ejes)."
        )

    msg = f"**Estado: No existe**\n- No se encontró ningún registro ni paso para la placa `{placa}`."
    if not consulta["formato_bolivia_valido"]:
        msg += "\n- Nota: el texto no coincide con el formato boliviano estándar (`3 o 4 dígitos + 3 letras`, ej. `5267CRD`)."
    if sugs:
        msg += f"\n- **¿Quisiste decir alguna de estas placas?** {', '.join(f'`{s}`' for s in sugs)}"
    return msg


async def responder_agente(db: Session, mensaje: str, placa_detectada_img: str | None = None) -> dict[str, Any]:
    placa = normalizar_placa(placa_detectada_img) if placa_detectada_img else extraer_placa_de_mensaje(mensaje)

    if placa_detectada_img is not None and not placa:
        return {
            "respuesta": "No se detectó ninguna placa legible en la imagen enviada. Por favor, toma o sube otra foto más clara y enfocada de la placa.",
            "estado": None,
            "consulta": None,
        }

    if not placa:
        base = ("Indícame el número de placa que deseas consultar (ej. `5267CRD` o `1691-IER`) o adjunta una foto "
                "de la placa para verificar su estado en el sistema.")
        resultado = {"respuesta": base, "estado": None, "consulta": None, "fuente": "determinista"}
        if settings.agente_llm and (mensaje or "").strip():
            # Mensaje sin placa (saludo, ayuda, tema ajeno): el LLM conversa sin acceso a datos de la BD.
            r = await redactar_agente(mensaje.strip(), {"modo": "conversacion"}, base)
            if r and r.get("valida") and r.get("respuesta"):
                resultado.update(respuesta=r["respuesta"], fuente="llm", modelo_llm=r.get("modelo"),
                                 latencia_llm_ms=r.get("latencia_ms"))
        return resultado

    # UNA sola consulta a la BD; el LLM solo redacta con estos datos (no vuelve a consultar).
    consulta = consultar_estado_placa_bd(db, placa)
    respuesta_base = _respuesta_determinista(consulta)
    resultado = {"respuesta": respuesta_base, "estado": consulta["estado"], "consulta": consulta,
                 "fuente": "determinista"}

    if settings.agente_llm:
        pregunta = (mensaje or "").strip() or f"Consulta por imagen de la placa {consulta['placa_normalizada']}"
        r = await redactar_agente(pregunta + _pista_info_extra(mensaje), consulta, respuesta_base)
        if r and r.get("valida") and r.get("respuesta"):
            resultado.update(respuesta=r["respuesta"], fuente="llm", modelo_llm=r.get("modelo"),
                             latencia_llm_ms=r.get("latencia_ms"))
    return resultado


_PISTAS = [
    (r"historial|casetas?|pasos|veces|cu[aá]ndo|d[oó]nde", "historial de pasos (fecha, caseta y monto de cada uno de los pasos en DATOS.pasos)"),
    (r"saldo|cr[eé]dito|cu[aá]nto (le )?queda", "saldo actual"),
    (r"propietario|due[nñ]o|a nombre", "propietario"),
    (r"ejes|pasajeros|categor[ií]a", "categoría, ejes y pasajeros detectados"),
]


def _pista_info_extra(mensaje: str | None) -> str:
    """Indica al LLM qué información extra pidió el usuario; si no pidió nada, que responda lo básico."""
    m = (mensaje or "").lower()
    pedidos = [desc for patron, desc in _PISTAS if re.search(patron, m)]
    if pedidos:
        return "\n[Información extra solicitada: " + "; ".join(pedidos) + "]"
    return "\n[El usuario no pidió información extra: responde solo lo básico]"
