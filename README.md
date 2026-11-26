# IAM-811 · Sistema Inteligente de Control de Peaje

**Entrega individual**
- **Estudiante:** Diego Alex Quispe Torrez. Rol: todos los componentes (datasets, entrenamiento, inferencia, backend, web, agente y app móvil).
- **Docente:** Ing. Alvaro Pinto Mamani · **Materia:** IAM-811 Machine Learning y Aprendizaje Profundo · La Paz, 2026

## Enlaces
| Componente | URL |
|---|---|
| Aplicación web (HTTPS) | https://lab3fronted.vercel.app |
| API REST (Swagger/OpenAPI) | https://lab3backend-ehd7.onrender.com/docs |
| Endpoint de inferencia (RunPod) | `https://<POD_ID>-8000.proxy.runpod.net/health` (el valor vigente está en la variable `INFERENCE_URL` del backend) |
| Datasets | Roboflow Universe (fuentes en el informe) + proyecto propio `peaje-m2-vehiculos-bolivia` |
| Informe, video, APK y evidencias | Carpeta de Drive entregada en Moodle |

## Arquitectura (100 % en la nube)
```
Google OAuth 2.0 (Sign-In · lista blanca · roles admin/operador)
        │
App móvil Flutter ──frames 2 FPS + JWT──► Backend FastAPI (Render) ◄──REST + SSE──► Panel web React (Vercel)
                                              │  API REST /api/v1 · tarifas, estados, alertas
                                              │  Agente conversacional (1 consulta a BD + LLM)
                                              ├── Supabase: PostgreSQL + Storage (evidencias)
                                              ▼ INFERENCE_URL + X-API-Token
                                   RunPod (GPU) · FastAPI :8000
                                   ├─ M1  Placa YOLOv9-t (ONNX) + OCR fast-plate-ocr
                                   ├─ M2  YOLO11m-seg propio (moto, auto, minibus, camion, bus)
                                   ├─ M3  YOLO11s-pose propio (5 keypoints por rueda → ejes)
                                   ├─ M4  YOLO11n-seg: pasajeros visibles (bonus)
                                   └─ LLM qwen2.5:3b en Ollama: redacción del agente (/agente/redactar)
```
La web y la app solo hablan con el backend; cambiar entre RunPod y Colab es cambiar `INFERENCE_URL`.

## Estructura
| Carpeta | Contenido |
|---|---|
| `entrenamiento/` | Notebooks: `01` (datasets Roboflow, M2 v1 y M3), `02` (M2 v2 con etiquetas YOLOE), `04` (M2 v4 final balanceado) y `diagnostico_entorno.py` |
| `inferencia/` | `app.py` (endpoint único M1–M4), `agente_llm.py` (LLM con validación), notebooks `servidor_inferencia_runpod.ipynb` y `05_agente_llm_runpod.ipynb`, `requirements.txt`, `environment.yml` |
| `web/backend/` | FastAPI: OAuth Google + JWT, API REST, SSE, agente, `supabase_schema.sql`, `render.yaml` |
| `web/frontend/` | React + Vite + Tailwind: Panel, Vehículos, Pasos, Alertas, Chat, Estado |
| `movil/` | Flutter: Google Sign-In, modo Caseta (2 FPS), modo Consulta, resumen |
| `docs/` | Guía de despliegue, guion del video y evidencias de pruebas |

## Tecnologías
Ultralytics YOLO11 / YOLOE · ONNX Runtime · fast-plate-ocr · Ollama (qwen2.5:3b) · FastAPI · SQLAlchemy · PostgreSQL/Supabase · Server-Sent Events · React 18 + Vite · Flutter · Google OAuth 2.0 · RunPod · Render · Vercel · Roboflow

## Resultados principales
| Modelo | Métrica |
|---|---|
| M2 (YOLO11m-seg v4) | Mask mAP50 0.867 · mAP50-95 0.797 (val. 209 img) · 45/48 (94 %) en test nunca visto |
| M1 OCR | 17/18 placas bolivianas propias (94 %) |
| M3 ejes | 12/15 exactos (80 %), 11/11 en vista lateral, error medio 0.33 ejes |
| M4 pasajeros | 12/21 exactos, 8/9 en motos |
| Latencia de inferencia | media 514 ms por imagen en el servidor |

## Variables de entorno
Nunca se suben secretos: copia los `.env.example` a `.env` y complétalos.
- `web/backend/.env.example`: BD, Supabase, Google, JWT, `INFERENCE_URL`, `INFERENCE_API_TOKEN`, `AGENTE_LLM`.
- `web/frontend/.env.example`: `VITE_API_URL`, `VITE_GOOGLE_CLIENT_ID`.
- Inferencia: `INFERENCE_API_TOKEN` (obligatorio, el mismo que en el backend), `MODELS_DIR`, `OLLAMA_URL`, `LLM_MODEL`.

## Despliegue
### 1. Inferencia en RunPod
1. Crea un pod con GPU, volumen en `/workspace` y el puerto HTTP **8000** expuesto.
2. Sube `inferencia/` a `/workspace/inferencia/` y los pesos `m2_vehiculos_seg.pt` y `m3_llantas_pose.pt` a `/workspace/inferencia/modelos/`.
3. Define `INFERENCE_API_TOKEN` en el pod.
4. Abre `inferencia/05_agente_llm_runpod.ipynb`. La primera vez corre todas las celdas; cada vez que reinicies el pod, corre las celdas **0, 2 y 4**.
5. Comprueba `https://<POD_ID>-8000.proxy.runpod.net/health`: deben aparecer los 4 modelos y `agente_llm: ok`.

### 2. Base de datos (Supabase)
Ejecuta `web/backend/supabase_schema.sql`. Crea las tablas, el seed de 20 vehículos, las tarifas, las casetas y la lista blanca (docente = admin).

### 3. Backend (Render)
`render.yaml` con `rootDir: web/backend`. Configura las variables de `web/backend/.env.example` en *Environment*.

### 4. Frontend (Vercel)
Raíz `web/frontend`, `npm run build`, variables `VITE_API_URL` y `VITE_GOOGLE_CLIENT_ID`.

### 5. App móvil
```bash
cd movil
flutter build apk --release --dart-define=API_BASE_URL=https://<TU_BACKEND>.onrender.com
```

## Entornos (bonus +5)
```bash
# Inferencia: conda/mamba
mamba env create -f inferencia/environment.yml && mamba activate peaje-inferencia
# o venv
python -m venv .venv && source .venv/bin/activate && pip install -r inferencia/requirements.txt
# Backend
pip install -r web/backend/requirements.txt
# Diagnóstico (Python, torch, CUDA, ultralytics)
python entrenamiento/diagnostico_entorno.py
```

## Datos y pesos
Los zips de datos de entrenamiento y prueba, los pesos `.pt` y el APK no se versionan por su tamaño. Están en la carpeta de Drive de la entrega.
