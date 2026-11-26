# IAM-811 · Sistema Inteligente de Control de Peaje

**Estudiante:** Diego Alex Quispe (`lpze.diegoalex.quispe.to@unifranz.edu.bo`)  
**Materia:** IAM-811 Machine Learning y Aprendizaje Profundo  
**Docente:** Ing. Alvaro Pinto Mamani (`doc.alvaro.pinto.ma@unifranz.edu.bo`)

## Arquitectura del Sistema (100% en la Nube)
```
Google OAuth 2.0 (Web + Android, Lista Blanca + Roles)
          │
          ▼
App Móvil (Flutter APK) ──frames JPEG──► Backend FastAPI (Render HTTPS) ◄──SSE tiempo real──► Panel Web (Vercel HTTPS)
                                                │                                                    ├─ Panel en vivo
                                                ├── PostgreSQL + Storage (Supabase)                  ├─ Vehículos CRUD
                                                ├── Agente Conversacional (Gemini API + BD)          ├─ Pasos + Evidencia
                                                │                                                    ├─ Alertas
                                                ▼ INFERENCE_URL                                      ├─ Chat Agente
                                        Endpoint GPU (RunPod / Colab, puerto 8000)                   └─ Estado Inferencia
                                                ├─ M1: Detección de placas (YOLOv9-t ONNX) + OCR (fast-plate-ocr)
                                                ├─ M2: Segmentación de vehículos (YOLO11s-seg, 5 clases)
                                                ├─ M3: Keypoints de ruedas (YOLO11s-pose, 5 kpts → ejes)
                                                └─ M4 (Bonus +5): Conteo de pasajeros por segmentación
```

## Estructura del Repositorio
- `/entrenamiento` — Notebook de preparación de datasets Roboflow + entrenamiento M2 y M3 + `diagnostico_entorno.py`
- `/inferencia` — Servidor unificado FastAPI (`app.py`), notebook RunPod/Colab (`servidor_inferencia_runpod.ipynb`), `requirements.txt` y `environment.yml`
- `/web/backend` — API REST FastAPI, SSE en tiempo real, Google OAuth 2.0, Agente conversacional, `supabase_schema.sql` y `render.yaml`
- `/web/frontend` — Panel Web React + Vite + Tailwind listo para Vercel
- `/movil` — Aplicación móvil Flutter (Google Sign-In, Modo Caseta, Modo Consulta, Resumen)
- `/docs` — Guía completa paso a paso de despliegue y obtención de keys ([guia_despliegue_y_keys.md](docs/guia_despliegue_y_keys.md))

## Recrear Entornos (+5 pts Gestión de Entornos)
### Servicio de Inferencia (Conda/Mamba o venv)
```bash
# Opción Conda / Mamba
mamba env create -f inferencia/environment.yml
mamba activate peaje-inferencia

# Opción venv
python -m venv .venv_inferencia
source .venv_inferencia/bin/activate
pip install -r inferencia/requirements.txt

# Diagnóstico de entorno
python entrenamiento/diagnostico_entorno.py
```

### Backend Web
```bash
python -m venv .venv_backend
source .venv_backend/bin/activate
pip install -r web/backend/requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Enlaces de Producción (completar tras desplegar)
- **Aplicación Web (Subdominio HTTPS):** `https://<tu-app>.vercel.app`
- **API Swagger/OpenAPI:** `https://<tu-backend>.onrender.com/docs`
- **Endpoint de Inferencia (RunPod):** `https://<POD_ID>-8000.proxy.runpod.net/health`
- **Datasets en Roboflow:** Ver `docs/guia_despliegue_y_keys.md`
