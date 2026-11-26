"""Backend Web + API REST + Tiempo Real (SSE) + Agente — IAM-811 Control de Peaje."""
import asyncio
import base64
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.agent import consultar_estado_placa_bd, normalizar_placa, responder_agente
from app.auth import (
    crear_jwt,
    get_current_user,
    get_current_user_sse,
    require_admin,
    verificar_google_id_token,
)
from app.config import settings
from app.database import Base, engine, get_db
from app.inference_client import inferir_frame, inferir_placa_imagen, verificar_estado_inferencia
from app.models import Alerta, Caseta, Paso, Tarifa, Usuario, Vehiculo
from app.realtime import event_bus
from app.schemas import (
    AgenteChatRequest,
    AuthResponse,
    GoogleAuthRequest,
    PlacaConsultaRequest,
    UsuarioCreate,
    UsuarioOut,
    VehiculoCreate,
    VehiculoOut,
    VehiculoUpdate,
)
from app.storage import subir_evidencia

app = FastAPI(
    title="IAM-811 · API Control Inteligente de Peaje",
    description="API REST con Google OAuth 2.0, inferencia en la nube (M1+M2+M3+M4), tiempo real (SSE) y agente conversacional.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins if settings.cors_origins != ["*"] else [],
    allow_origin_regex=r"https://.*\.vercel\.app|http://localhost:\d+|http://127\.0\.0\.1:\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    origin = request.headers.get("origin", "*")
    return JSONResponse(
        status_code=500,
        content={"detail": f"Error interno del servidor ({type(exc).__name__}): {exc}"},
        headers={
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
        },
    )


@app.on_event("startup")
def on_startup():
    try:
        Base.metadata.create_all(bind=engine)
        print("[DB] Tablas verificadas correctamente.")
    except Exception as e:
        print(f"[DB] ADVERTENCIA al verificar tablas al inicio: {e}")


CATEGORIAS_LIVIANAS = {"moto", "auto", "minibus"}   # tarifa fija por categoría
CATEGORIAS_PESADAS = {"bus", "camion"}             # tarifa según número de ejes
CONF_MIN_CATEGORIA = 0.45                          # bajo este valor se confía en el registro
PLACA_SIN_LECTURA = "SINPLACA"
VENTANA_DUPLICADO_S = 45                           # mismo vehículo en la misma caseta = 1 solo paso


def _calcular_tarifa(db: Session, categoria: str, ejes: int) -> float:
    """Tarifa base por categoría; para pesados se cobra por ejes (la fila con ejes más cercanos)."""
    if categoria in CATEGORIAS_LIVIANAS:
        ejes = 2
    tarifa = db.query(Tarifa).filter(Tarifa.categoria == categoria, Tarifa.ejes == ejes).first()
    if tarifa:
        return float(tarifa.monto)
    filas = db.query(Tarifa).filter(Tarifa.categoria == categoria).all()
    if filas:
        # Ejes más cercanos; ante empate se cobra la tarifa mayor (más ejes)
        mejor = min(filas, key=lambda t: (abs(t.ejes - ejes), -t.ejes))
        return float(mejor.monto)
    defaults = {"moto": 1.5, "auto": 3.0, "minibus": 4.0, "bus": 6.0, "camion": 8.0}
    return defaults.get(categoria, 3.0)


def _resolver_cobro(inf: dict, vehiculo: Vehiculo | None) -> tuple[str, int, str]:
    """Decide categoría y ejes de cobro combinando la visión (M2/M3) con el registro del vehículo.

    - Categoría: la detectada por M2 si es confiable; si no, la registrada.
    - Ejes: solo importan en bus/camión. Se usan los contados por M3 en vista lateral;
      si la cámara no ve los ejes (vista frontal/posterior), se usan los registrados (mínimo 2).
    Devuelve (categoria, ejes, fuente) donde fuente explica de dónde salió el dato.
    """
    cat_det = (inf.get("categoria") or "").strip()
    conf_cat = float(inf.get("confianza_categoria") or 0.0)
    vehiculo_visto = bool(inf.get("vehiculo_detectado", conf_cat > 0))
    ejes_raw = inf.get("ejes_detectados_raw")

    if cat_det and vehiculo_visto and conf_cat >= CONF_MIN_CATEGORIA:
        categoria, fuente = cat_det, "vision"
    elif vehiculo is not None:
        categoria, fuente = vehiculo.categoria, "registro"
    else:
        categoria, fuente = (cat_det or "auto"), "vision_baja_confianza"

    if categoria in CATEGORIAS_LIVIANAS:
        return categoria, 2, fuente

    if ejes_raw is not None and int(ejes_raw) >= 2:
        ejes = int(ejes_raw)
    elif vehiculo is not None and vehiculo.categoria in CATEGORIAS_PESADAS:
        ejes = int(vehiculo.ejes or 2)
        fuente += "+ejes_registro"
    else:
        ejes = int(inf.get("ejes") or 2)
    return categoria, max(2, ejes), fuente


def _serializar_paso(p: Paso) -> dict:
    return {
        "id": p.id,
        "placa_leida": p.placa_leida,
        "placa_normalizada": p.placa_normalizada,
        "confianza_ocr": float(p.confianza_ocr),
        "categoria_detectada": p.categoria_detectada,
        "ejes_detectados": p.ejes_detectados,
        "pasajeros": p.pasajeros,
        "monto": float(p.monto),
        "caseta_id": p.caseta_id,
        "caseta_nombre": p.caseta.nombre if p.caseta else f"Caseta {p.caseta_id}",
        "usuario_id": p.usuario_id,
        "imagen_url": p.imagen_url,
        "estado": p.estado,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


def _serializar_alerta(a: Alerta) -> dict:
    return {
        "id": a.id,
        "paso_id": a.paso_id,
        "tipo": a.tipo,
        "atendida": a.atendida,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "placa": a.paso.placa_normalizada if a.paso else "",
        "caseta_nombre": a.paso.caseta.nombre if (a.paso and a.paso.caseta) else "",
        "categoria": a.paso.categoria_detectada if a.paso else "",
        "imagen_url": a.paso.imagen_url if a.paso else "",
    }


# ==============================================================================
# 1. Autenticación Google OAuth 2.0 (Única ruta pública además de /health)
# ==============================================================================
@app.get("/health", tags=["Sistema"])
def health():
    return {"status": "ok", "service": "peaje-ia-backend"}


@app.post("/api/v1/auth/google", response_model=AuthResponse, tags=["Autenticación"])
def auth_google(body: GoogleAuthRequest, db: Session = Depends(get_db)):
    info = verificar_google_id_token(body.id_token)
    email = (info.get("email") or "").lower().strip()
    if not email:
        raise HTTPException(status_code=400, detail="El token de Google no contiene correo electrónico.")

    usuario = db.query(Usuario).filter(func.lower(Usuario.email_google) == email).first()
    if not usuario or not usuario.activo:
        raise HTTPException(
            status_code=403,
            detail=f"Acceso denegado: la cuenta {email} no está autorizada en la lista blanca del sistema.",
        )

    token = crear_jwt(usuario)
    return AuthResponse(access_token=token, usuario=UsuarioOut.model_validate(usuario))


@app.get("/api/v1/auth/me", response_model=UsuarioOut, tags=["Autenticación"])
def auth_me(usuario: Usuario = Depends(get_current_user)):
    return usuario


# ==============================================================================
# 2. Registro de Pasos desde Caseta (App Móvil -> Inferencia -> BD -> Tiempo Real)
# ==============================================================================
@app.post("/api/v1/pasos/frame", tags=["Pasos"])
async def registrar_paso_frame(
    file: UploadFile = File(...),
    caseta_id: int = Form(default=1),
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    img_bytes = await file.read()
    if not img_bytes:
        raise HTTPException(status_code=400, detail="Frame vacío")

    inf = await inferir_frame(img_bytes, file.filename or "frame.jpg")
    placa_cruda = inf.get("placa_cruda") or inf.get("placa") or ""
    placa_norm = normalizar_placa(inf.get("placa") or placa_cruda)
    conf_ocr = float(inf.get("confianza") or 0.0)
    pasajeros = int(inf.get("pasajeros") or 0)
    inf_resumen = {k: v for k, v in inf.items() if k not in ("imagen_anotada_b64", "placas_detectadas")}

    # Placa ilegible o con formato no boliviano y baja confianza -> no se registra (evita basura del video)
    formato_ok = bool(re.match(r"^\d{3,4}[A-Z]{3}$", placa_norm or ""))
    placa_ilegible = not placa_norm or (not formato_ok and conf_ocr < 0.85)
    vehiculo_claro = bool(inf.get("vehiculo_detectado")) and float(inf.get("confianza_categoria") or 0) >= CONF_MIN_CATEGORIA
    if placa_ilegible and vehiculo_claro:
        # Vehículo detectado sin placa legible: se registra como "SINPLACA" (no registrada + alerta de posible evasión),
        # conservando categoría, ejes y pasajeros. El anti-duplicado por caseta evita repetirlo en modo video.
        placa_cruda, placa_norm, conf_ocr, placa_ilegible = "SIN PLACA", PLACA_SIN_LECTURA, 0.0, False
    if placa_ilegible:
        return {
            "registrado": False,
            "motivo": "No se detectó una placa legible en el frame." if not placa_norm
            else f"Lectura '{placa_norm}' no tiene formato de placa boliviana; acerque la cámara.",
            "inferencia": inf_resumen,
        }

    # Anti-duplicado: el modo video envía 2-5 fps del mismo vehículo
    sin_placa = placa_norm == PLACA_SIN_LECTURA
    # Sin placa no se puede distinguir un vehículo de otro: ventana corta y solo si es la misma categoría
    ventana = 10 if sin_placa else VENTANA_DUPLICADO_S
    limite = datetime.now(timezone.utc) - timedelta(seconds=ventana)
    q = db.query(Paso).filter(Paso.placa_normalizada == placa_norm, Paso.caseta_id == caseta_id, Paso.created_at >= limite)
    if sin_placa:
        q = q.filter(Paso.categoria_detectada == (inf.get("categoria") or ""))
    previo = q.order_by(Paso.created_at.desc()).first()
    if previo is not None:
        return {
            "registrado": False,
            "duplicado": True,
            "motivo": f"{placa_norm} ya fue registrada en esta caseta hace menos de {ventana} s.",
            "paso": _serializar_paso(previo),
            "inferencia": inf_resumen,
        }

    caseta = db.query(Caseta).filter(Caseta.id == caseta_id).first()
    if not caseta:
        caseta = db.query(Caseta).first()
        if not caseta:
            raise HTTPException(status_code=400, detail="No hay casetas configuradas en la base de datos.")
        caseta_id = caseta.id

    vehiculo = db.query(Vehiculo).filter(Vehiculo.placa == placa_norm, Vehiculo.activo.is_(True)).first()
    categoria, ejes, fuente_cobro = _resolver_cobro(inf, vehiculo)
    monto = _calcular_tarifa(db, categoria, ejes)

    alerta_tipo = None
    if not vehiculo:
        estado = "no_registrada"
        alerta_tipo = "no_registrada"
    elif float(vehiculo.saldo) < monto:
        estado = "sin_saldo"
        alerta_tipo = "sin_saldo"
    else:
        estado = "aprobado"
        vehiculo.saldo = Decimal(str(vehiculo.saldo)) - Decimal(f"{monto:.2f}")

    imagen_url = await subir_evidencia(inf.get("imagen_anotada_b64", ""), fallback_bytes=img_bytes)

    paso = Paso(
        placa_leida=placa_cruda or placa_norm,
        placa_normalizada=placa_norm,
        confianza_ocr=conf_ocr,
        categoria_detectada=categoria,
        ejes_detectados=ejes,
        pasajeros=pasajeros,
        monto=monto if estado == "aprobado" else 0.0,
        caseta_id=caseta_id,
        usuario_id=usuario.id,
        imagen_url=imagen_url,
        estado=estado,
    )
    db.add(paso)
    db.flush()

    alerta_obj = None
    if alerta_tipo:
        alerta_obj = Alerta(paso_id=paso.id, tipo=alerta_tipo, atendida=False)
        db.add(alerta_obj)

    db.commit()
    db.refresh(paso)

    paso_dict = _serializar_paso(paso)
    await event_bus.publish("nuevo_paso", paso_dict)
    if alerta_obj is not None:
        db.refresh(alerta_obj)
        await event_bus.publish("nueva_alerta", _serializar_alerta(alerta_obj))

    return {
        "registrado": True,
        "paso": paso_dict,
        "alerta": _serializar_alerta(alerta_obj) if alerta_obj else None,
        "saldo_restante": float(vehiculo.saldo) if vehiculo else None,
        "tarifa_aplicable": monto,
        "fuente_cobro": fuente_cobro,
        "categoria_registrada": vehiculo.categoria if vehiculo else None,
        "inferencia": inf_resumen,
        "latencia_ms": inf.get("latencia_ms"),
    }


@app.get("/api/v1/pasos", tags=["Pasos"])
def listar_pasos(limit: int = 50, usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    pasos = db.query(Paso).order_by(Paso.created_at.desc()).limit(limit).all()
    return [_serializar_paso(p) for p in pasos]


# ==============================================================================
# 3. Consultas de Placas (Texto, Imagen, Historial)
# ==============================================================================
@app.post("/api/v1/placas/consultar", tags=["Placas"])
def consultar_placa_texto(
    body: PlacaConsultaRequest,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return consultar_estado_placa_bd(db, body.placa)


@app.post("/api/v1/placas/consultar-imagen", tags=["Placas"])
async def consultar_placa_imagen(
    file: UploadFile = File(...),
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    img_bytes = await file.read()
    inf = await inferir_placa_imagen(img_bytes, file.filename or "placa.jpg")
    placa = inf.get("placa") or ""
    if not placa:
        return {
            "placa_detectada": False,
            "mensaje": "No se pudo leer una placa en la imagen. Intente con otra foto más clara.",
            "ocr": inf,
        }
    res = consultar_estado_placa_bd(db, placa)
    res["ocr"] = inf
    return res


@app.get("/api/v1/placas/{placa}/historial", tags=["Placas"])
def historial_placa(placa: str, usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    placa_norm = normalizar_placa(placa)
    pasos = db.query(Paso).filter(Paso.placa_normalizada == placa_norm).order_by(Paso.created_at.desc()).all()
    return {"placa": placa_norm, "total": len(pasos), "pasos": [_serializar_paso(p) for p in pasos]}


# ==============================================================================
# 4. Casetas y Resumen Diario
# ==============================================================================
@app.get("/api/v1/casetas", tags=["Casetas"])
def listar_casetas(usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{"id": c.id, "nombre": c.nombre, "ubicacion": c.ubicacion} for c in db.query(Caseta).all()]


@app.get("/api/v1/casetas/{caseta_id}/resumen", tags=["Casetas"])
def resumen_caseta(caseta_id: int, usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    hoy_inicio = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    q = db.query(Paso).filter(Paso.created_at >= hoy_inicio)
    if caseta_id > 0:
        q = q.filter(Paso.caseta_id == caseta_id)
    pasos_hoy = q.all()
    recaudacion = sum(float(p.monto) for p in pasos_hoy if p.estado == "aprobado")
    alertas_pend = db.query(Alerta).filter(Alerta.atendida.is_(False)).count()
    return {
        "caseta_id": caseta_id,
        "fecha": hoy_inicio.date().isoformat(),
        "total_pasos": len(pasos_hoy),
        "aprobados": sum(1 for p in pasos_hoy if p.estado == "aprobado"),
        "sin_saldo": sum(1 for p in pasos_hoy if p.estado == "sin_saldo"),
        "no_registradas": sum(1 for p in pasos_hoy if p.estado == "no_registrada"),
        "recaudacion_bs": round(recaudacion, 2),
        "total_pasajeros": sum(p.pasajeros for p in pasos_hoy),
        "alertas_pendientes": alertas_pend,
    }


# ==============================================================================
# 5. Agente Conversacional (Texto o Imagen)
# ==============================================================================
@app.post("/api/v1/agente/chat", tags=["Agente"])
async def agente_chat(
    body: AgenteChatRequest,
    usuario: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    placa_img = None
    if body.imagen_b64:
        b64_data = body.imagen_b64.split(",", 1)[1] if "," in body.imagen_b64 else body.imagen_b64
        try:
            img_bytes = base64.b64decode(b64_data)
        except Exception:
            raise HTTPException(status_code=400, detail="imagen_b64 inválida")
        inf = await inferir_placa_imagen(img_bytes)
        placa_img = inf.get("placa") or ""
    return await responder_agente(db, body.mensaje, placa_detectada_img=placa_img)


# ==============================================================================
# 6. Tiempo Real (SSE) + Alertas + Estado Inferencia
# ==============================================================================
@app.get("/api/v1/stream", tags=["Tiempo Real"])
async def sse_stream(usuario: Usuario = Depends(get_current_user_sse)):
    q = event_bus.subscribe()

    async def gen():
        try:
            yield "event: connected\ndata: {\"ok\": true}\n\n"
            while True:
                try:
                    msg = await asyncio.wait_for(q.get(), timeout=20.0)
                    yield msg
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            event_bus.unsubscribe(q)

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/api/v1/alertas", tags=["Alertas"])
def listar_alertas(usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    alertas = db.query(Alerta).order_by(Alerta.created_at.desc()).limit(100).all()
    return [_serializar_alerta(a) for a in alertas]


@app.patch("/api/v1/alertas/{alerta_id}/atender", tags=["Alertas"])
async def atender_alerta(alerta_id: int, usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    alerta = db.query(Alerta).filter(Alerta.id == alerta_id).first()
    if not alerta:
        raise HTTPException(status_code=404, detail="Alerta no encontrada")
    alerta.atendida = True
    db.commit()
    data = _serializar_alerta(alerta)
    await event_bus.publish("alerta_atendida", data)
    return data


@app.get("/api/v1/estado", tags=["Sistema"])
async def estado_sistema(usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    inf_status = await verificar_estado_inferencia()
    return {
        "backend": "ok",
        "bd_vehiculos": db.query(Vehiculo).count(),
        "bd_pasos": db.query(Paso).count(),
        "inferencia": inf_status,
    }


# ==============================================================================
# 7. CRUD Vehículos y Gestión de Usuarios (Admin)
# ==============================================================================
@app.get("/api/v1/vehiculos", response_model=list[VehiculoOut], tags=["Vehículos"])
def listar_vehiculos(q: str = "", usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    query = db.query(Vehiculo)
    if q.strip():
        like = f"%{normalizar_placa(q)}%"
        query = query.filter(Vehiculo.placa.ilike(like) | Vehiculo.propietario.ilike(f"%{q.strip()}%"))
    return query.order_by(Vehiculo.id.desc()).all()


@app.post("/api/v1/vehiculos", response_model=VehiculoOut, tags=["Vehículos"])
def crear_vehiculo(body: VehiculoCreate, admin: Usuario = Depends(require_admin), db: Session = Depends(get_db)):
    placa_norm = normalizar_placa(body.placa)
    if db.query(Vehiculo).filter(Vehiculo.placa == placa_norm).first():
        raise HTTPException(status_code=409, detail=f"La placa {placa_norm} ya está registrada.")
    v = Vehiculo(
        placa=placa_norm,
        propietario=body.propietario.strip(),
        categoria=body.categoria,
        ejes=body.ejes,
        saldo=body.saldo,
        activo=body.activo,
    )
    db.add(v)
    db.commit()
    db.refresh(v)
    return v


@app.put("/api/v1/vehiculos/{vehiculo_id}", response_model=VehiculoOut, tags=["Vehículos"])
def actualizar_vehiculo(
    vehiculo_id: int,
    body: VehiculoUpdate,
    admin: Usuario = Depends(require_admin),
    db: Session = Depends(get_db),
):
    v = db.query(Vehiculo).filter(Vehiculo.id == vehiculo_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Vehículo no encontrado")
    for k, val in body.model_dump(exclude_unset=True).items():
        setattr(v, k, val)
    db.commit()
    db.refresh(v)
    return v


@app.delete("/api/v1/vehiculos/{vehiculo_id}", tags=["Vehículos"])
def eliminar_vehiculo(vehiculo_id: int, admin: Usuario = Depends(require_admin), db: Session = Depends(get_db)):
    v = db.query(Vehiculo).filter(Vehiculo.id == vehiculo_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Vehículo no encontrado")
    db.delete(v)
    db.commit()
    return {"ok": True}


@app.get("/api/v1/tarifas", tags=["Tarifas"])
def listar_tarifas(usuario: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{"id": t.id, "categoria": t.categoria, "ejes": t.ejes, "monto": float(t.monto)} for t in db.query(Tarifa).all()]


@app.get("/api/v1/usuarios", response_model=list[UsuarioOut], tags=["Usuarios"])
def listar_usuarios(admin: Usuario = Depends(require_admin), db: Session = Depends(get_db)):
    return db.query(Usuario).order_by(Usuario.id.asc()).all()


@app.post("/api/v1/usuarios", response_model=UsuarioOut, tags=["Usuarios"])
def crear_usuario(body: UsuarioCreate, admin: Usuario = Depends(require_admin), db: Session = Depends(get_db)):
    email = body.email_google.lower().strip()
    if db.query(Usuario).filter(func.lower(Usuario.email_google) == email).first():
        raise HTTPException(status_code=409, detail="Ese correo ya está registrado.")
    u = Usuario(email_google=email, nombre=body.nombre.strip(), rol=body.rol, activo=body.activo)
    db.add(u)
    db.commit()
    db.refresh(u)
    return u
