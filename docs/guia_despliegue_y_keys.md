# Guía Paso a Paso: Keys, Datasets, Despliegue en la Nube y APK

Sigue estos pasos en orden. **Todo es gratuito** (salvo tu pod de RunPod que ya tienes).

---

## Paso 1: Base de Datos y Storage en Supabase (Gratis)
1. Entra a https://supabase.com → **New Project** (ej. `peaje-ia`).
2. Ve a **SQL Editor** → pega todo el contenido de `web/backend/supabase_schema.sql` → **Run**.
   - Esto crea todas las tablas (`usuarios`, `vehiculos`, `casetas`, `tarifas`, `pasos`, `alertas`), carga los **20 vehículos reales de La Paz**, las **3 casetas**, las **tarifas**, y autoriza como **admin** a `doc.alvaro.pinto.ma@unifranz.edu.bo` y `lpze.diegoalex.quispe.to@unifranz.edu.bo`.
3. Ve a **Storage** → **New bucket** → nombre: `evidencias` → activa **Public bucket** → Create.
4. Copia tus credenciales:
   - **Project Settings → Database → Connection string (URI / Transaction pooler)** → `DATABASE_URL`
   - **Project Settings → API** → `Project URL` (`SUPABASE_URL`) y `service_role` key (`SUPABASE_SERVICE_ROLE_KEY`).

---

## Paso 2: Google Cloud Console (OAuth 2.0 Web + Android)
1. Entra a https://console.cloud.google.com → crea un proyecto (ej. `Peaje-IA-IAM811`).
2. Ve a **APIs y servicios → Pantalla de consentimiento de OAuth**:
   - Tipo: **Externo** (External) → llena nombre de la app y tu correo → **Publicar app** (o agrega los correos de prueba, incluido `doc.alvaro.pinto.ma@unifranz.edu.bo`).
3. Ve a **Credenciales → Crear credenciales → ID de cliente de OAuth**:
   - **Cliente 1 (Aplicación Web):**
     - Orígenes de JavaScript autorizados: `https://<tu-app>.vercel.app` y `http://localhost:5173`
     - Copia el Client ID → `GOOGLE_CLIENT_ID_WEB` (y también `VITE_GOOGLE_CLIENT_ID` en Vercel y `googleServerClientId` en Flutter).
   - **Cliente 2 (Android):**
     - Nombre del paquete: `com.example.peaje_ia_movil` (el que definas en `movil/android/app/build.gradle`)
     - Huella SHA-1 (obtén la de debug/release con `cd movil/android && ./gradlew signingReport`).
     - Copia el Client ID → `GOOGLE_CLIENT_ID_ANDROID`.

---

## Paso 3: Gemini API Key Gratuita (para el Agente Conversacional)
> **Nota sobre Google AI Pro:** El plan Pro de Gemini es para el chat web; para la API necesitas una key de **Google AI Studio**, que tiene **tier gratuito** y se crea en 10 segundos con tu misma cuenta Google.
1. Entra a https://aistudio.google.com/apikey
2. Clic en **Create API key** → cópiala como `GEMINI_API_KEY`.
3. *(Opcional)* Si en algún momento no hay cuota, el agente cuenta con respaldo determinista directo contra PostgreSQL que cumple igual los 4 estados y sugerencias OCR.

---

## Paso 4: Entrenar M2 y M3 y Levantar Inferencia en RunPod
1. Sube `entrenamiento/01_preparar_datasets_y_entrenar_M2_M3.ipynb` a tu Pod de RunPod.
2. Coloca tu `ROBOFLOW_API_KEY` (de https://app.roboflow.com/settings/api) y sube tus fotos de `imgs/` en `/workspace/peaje_train/fotos_propias/auto/` (y las de minibus/bus en sus carpetas).
3. Ejecuta el notebook → generará `m2_vehiculos_seg.pt` y `m3_llantas_pose.pt` con sus métricas **mAP50 / mAP50-95** (guarda capturas para el informe técnico).
4. Sube `inferencia/app.py` y `inferencia/servidor_inferencia_runpod.ipynb` a `/workspace/inferencia/` en tu Pod (con puerto HTTP **8000** expuesto en la configuración del Pod).
5. Ejecuta el notebook de inferencia → tu `INFERENCE_URL` quedará en `https://<POD_ID>-8000.proxy.runpod.net`.

---

## Paso 5: Desplegar Backend (Render) y Frontend (Vercel)
1. Sube esta carpeta `lab3` a un repositorio GitHub (verifica que NO haya ningún `.env`).
2. **Backend en Render (https://render.com):**
   - New → **Web Service** → conecta tu repo → Root Directory: `web/backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Agrega las variables de entorno de `web/backend/.env.example`.
   - Verifica `https://<tu-backend>.onrender.com/docs` (Swagger listo!).
3. **Frontend en Vercel (https://vercel.com):**
   - Add New Project → conecta tu repo → Root Directory: `web/frontend`
   - Variables de entorno: `VITE_API_URL=https://<tu-backend>.onrender.com` y `VITE_GOOGLE_CLIENT_ID=<tu_web_client_id>`.
   - Deploy → obtienes tu subdominio HTTPS `https://<tu-app>.vercel.app`.
   - Agrega esa URL en `ALLOWED_ORIGINS` de Render y en Google Cloud Console (Orígenes JS autorizados).

---

## Paso 6: Compilar la APK en Flutter
```bash
cd movil
flutter create . --platforms=android
# Verifica permisos CAMERA e INTERNET en android/app/src/main/AndroidManifest.xml
flutter pub get
flutter build apk --release \
  --dart-define=API_BASE_URL=https://<tu-backend>.onrender.com \
  --dart-define=GOOGLE_SERVER_CLIENT_ID=<tu_web_client_id>.apps.googleusercontent.com
```
El APK quedará en `movil/build/app/outputs/flutter-apk/app-release.apk`.
