# Guion del video demostración (8–12 min)

**Antes de grabar (preparación):**
- RunPod encendido y el servidor respondiendo en `/health`. Ten abiertas la consola de RunPod y el notebook con el servidor corriendo.
- Web abierta en el PC con tu cuenta admin. El celular con el APK nuevo, con sesión de operador.
- Una cuenta de Google **NO** autorizada a mano, para mostrar el rechazo.
- En el celular o en otra pantalla, fotos impresas o en monitor de:
  - (a) un auto con placa **registrada con saldo**;
  - (b) una placa **no registrada**;
  - (c) un camión **de costado** (ejes);
  - (d) un vehículo con **varios pasajeros** (moto con 2 o camioneta con gente atrás).
  - Mejor si son vehículos reales en la calle.
- En la BD: una placa registrada **sin pasos**, para el estado 2 del agente.
- Grabación: OBS con pantalla dividida (web a la izquierda, celular a la derecha con scrcpy o cámara).

| Min | Escena | Qué mostrar | Qué decir (idea) |
|---|---|---|---|
| 0:00–1:00 | Presentación | Tu cara o tu nombre, y el diagrama de arquitectura del README | "Soy Diego Alex Quispe, entrega individual. App Flutter → backend FastAPI en Render → inferencia en RunPod con 4 modelos. Supabase como base de datos, SSE para el tiempo real, Vercel para la web." |
| 1:00–2:00 | Login web | Entra con Google en la web y llega al panel. Luego intenta con la cuenta no autorizada y muestra **"Acceso denegado"**. | "Solo entran las cuentas de la lista blanca; hay roles admin y operador." |
| 2:00–2:45 | Login app y roles | Login con Google en la app. En la web, página de usuarios/vehículos: muestra que el admin gestiona vehículos y tarifas y el operador no. | "El backend valida el token de Google y emite un JWT propio en cada petición." |
| 2:45–3:30 | Inferencia en la nube | Consola de RunPod con el pod corriendo, `/health` en el navegador, `/docs` del endpoint y una petición en vivo a `/infer` (JSON con placa, confianza, categoría, ejes, pasajeros, latencia). | "Los 4 modelos se sirven en un único endpoint en RunPod (GPU RTX PRO 4000). La URL está en la variable INFERENCE_URL." |
| 3:30–5:30 | **Caseta + tiempo real** (pantalla dividida) | En la app: Modo Caseta → Video 2 FPS apuntando al auto (a). En la app se ve la placa, la categoría, los ejes, la tarifa y el estado. **Al mismo tiempo** el panel web muestra el paso nuevo **sin recargar**, con imagen de evidencia y recaudación subiendo. Repite con el camión de costado (c) para que se vean 3 o más ejes y la tarifa de pesado. | "La app envía frames a 2 FPS; el mismo vehículo en 45 s no se cobra dos veces." |
| 5:30–6:15 | Alerta en tiempo real | Apunta a la placa no registrada (b). En la web aparece la **alerta al instante**. Ve a Alertas y márcala como atendida. | "Se genera alerta por placa no registrada o sin saldo." |
| 6:15–6:45 | Pasajeros (bonus) | Imagen (d): evidencia con máscaras de personas y "pax: N". Muestra que el campo pasajeros sale en el panel. | "M4 cuenta solo a quienes están en el vehículo; descarta peatones. No hay reconocimiento facial." |
| 6:45–8:45 | **Agente: 4 estados** | En el Chat web (o Modo Consulta de la app): 1) texto de una placa con pasos → **Registrada y con paso**; 2) placa registrada sin pasos → **Registrada sin paso**; 3) **foto** de la placa no registrada que ya pasó → **Identificada no registrada**; 4) placa inventada → **No existe**; 5) placa con error OCR (O por 0) → **"¿Quisiste decir…?"**; 6) foto sin placa → pide otra imagen. Haz al menos una consulta por **imagen desde la app**. | "Normaliza la placa, valida el formato boliviano y solo responde con datos de la BD." |
| 8:45–9:30 | Páginas web | Vehículos (CRUD: crea o edita uno), Pasos (historial con evidencia), Estado (inferencia OK), Swagger del backend `/docs`. | "Todas las rutas, salvo /auth/google, exigen token." |
| 9:30–10:30 | Métricas y conclusiones | Una diapositiva o tabla con las métricas (ver informe). | "M2: Mask mAP50 0.867 y 94 % en test no visto (45/48). OCR 94 % en placas de La Paz. M3: ejes correctos en vista lateral. M4: 57 % exacto, 89 % en motos. Latencia ~0.4–0.7 s por frame en inferencia. Problemas: desbalance de clases y etiquetas sucias en M2; solución: etiquetas con YOLOE e imágenes curadas balanceadas." |
| 10:30–11:00 | Entornos (bonus) | Salida de `diagnostico_entorno.py` en el pod, más `requirements.txt` y `environment.yml`. | "Versiones fijadas por servicio." |
