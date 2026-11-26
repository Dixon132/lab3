"""Servidor unificado de inferencia (RunPod / Google Colab) — IAM-811 Control de Peaje.

Integra en un único endpoint FastAPI:
  - M1: Detección de placas (YOLOv9-t ONNX) + OCR (fast-plate-ocr ONNX)
  - M2: Segmentación de instancias de vehículos (5 clases: moto, auto, minibus, camion, bus)
  - M3: Keypoints de ruedas (5 keypoints por llanta: centro, contacto, superior, izquierda, derecha -> conteo de ejes)
  - M4 (Bonus +5): Conteo de pasajeros visibles dentro del vehículo mediante segmentación (sin reconocimiento facial)

Uso en RunPod (exponer puerto HTTP 8000):
  uvicorn app:app --host 0.0.0.0 --port 8000
"""
import base64
import os
import re
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import onnxruntime as ort
import torch
from fastapi import FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from ultralytics import YOLO

import agente_llm

try:
    from fast_plate_ocr import LicensePlateRecognizer
    HAY_FAST_OCR = True
except Exception:
    HAY_FAST_OCR = False

# ==============================================================================
# Configuración
# ==============================================================================
BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = Path(os.environ.get("MODELS_DIR", str(BASE_DIR / "modelos")))
MODELS_DIR.mkdir(parents=True, exist_ok=True)

API_TOKEN = os.environ.get("INFERENCE_API_TOKEN", "")   # obligatorio: se define como variable de entorno
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# Rutas de pesos
M1_DET_PATH = MODELS_DIR / "yolo-v9-t-384-license-plates-end2end.onnx"
M1_OCR_ONNX = MODELS_DIR / "cct_xs_v2_global.onnx"
M1_OCR_YAML = MODELS_DIR / "cct_xs_v2_global_plate_config.yaml"

M2_SEG_WEIGHTS = Path(os.environ.get("M2_WEIGHTS", str(MODELS_DIR / "m2_vehiculos_seg.pt")))
M3_POSE_WEIGHTS = Path(os.environ.get("M3_WEIGHTS", str(MODELS_DIR / "m3_llantas_pose.pt")))
M4_PASSENGERS_WEIGHTS = os.environ.get("M4_WEIGHTS", "yolo11n-seg.pt")

M1_URLS = {
    M1_DET_PATH: "https://github.com/ankandrew/open-image-models/releases/download/assets/yolo-v9-t-384-license-plates-end2end.onnx",
    M1_OCR_ONNX: "https://github.com/ankandrew/cnn-ocr-lp/releases/download/arg-plates/cct_xs_v2_global.onnx",
    M1_OCR_YAML: "https://github.com/ankandrew/cnn-ocr-lp/releases/download/arg-plates/cct_xs_v2_global_plate_config.yaml",
}

FORMATO_BOLIVIA = re.compile(r"^\d{3,4}[A-Z]{3}$")

# Normalización de clases a las 5 categorías obligatorias
NORMALIZAR_CLASE = {
    "moto": "moto", "motorcycle": "moto", "motorbike": "moto", "motocicleta": "moto",
    "auto": "auto", "car": "auto", "sedan": "auto", "taxi": "auto", "suv": "auto", "vagoneta": "auto", "auto particular": "auto",
    "minibus": "minibus", "minibús": "minibus", "van": "minibus", "minivan": "minibus", "microbus": "minibus",
    "camion": "camion", "camión": "camion", "truck": "camion", "volqueta": "camion", "cargo truck": "camion",
    "bus": "bus", "autobus": "bus", "autobús": "bus", "flota": "bus", "micro": "bus",
}

COLORES_BGR = {
    "moto": (182, 89, 155),
    "auto": (219, 152, 52),
    "minibus": (113, 204, 46),
    "camion": (18, 156, 243),
    "bus": (60, 76, 231),
}

# Keypoints de llanta (idéntico al notebook keypoints_llantas_yolo_detectron2_v3.ipynb)
KPT_NOMBRES = ["centro", "contacto", "superior", "izquierda", "derecha"]
KPT_COLORES_BGR = [
    (255, 255, 255),  # 0 centro (blanco)
    (0, 0, 255),      # 1 contacto (rojo)
    (255, 200, 0),    # 2 superior (celeste)
    (0, 255, 0),      # 3 izquierda (verde)
    (255, 0, 255),    # 4 derecha (magenta)
]
ESQUELETO = [(0, 1), (0, 2), (0, 3), (0, 4)]

UMBRAL_CONTENCION = 0.7
UMBRAL_CERCANA = 0.65
SEPARACION_EJE = 0.6


# ==============================================================================
# Descarga automática de pesos M1 (ONNX)
# ==============================================================================
def asegurar_pesos_m1():
    for path, url in M1_URLS.items():
        if not path.exists():
            print(f"[M1] Descargando {path.name}...")
            urllib.request.urlretrieve(url, str(path))


# ==============================================================================
# Motor de Inferencia Unificado
# ==============================================================================
class PeajeInferenceEngine:
    def __init__(self):
        self.lock = threading.Lock()
        self.m1_det = None
        self.m1_ocr = None
        self.m2_seg = None
        self.m2_es_propio = False
        self.m3_pose = None
        self.m3_es_propio = False
        self.m4_personas = None
        self.cargado = False

    def cargar(self):
        asegurar_pesos_m1()
        providers = ["CUDAExecutionProvider", "CPUExecutionProvider"] if DEVICE == "cuda" else ["CPUExecutionProvider"]
        try:
            self.m1_det = ort.InferenceSession(str(M1_DET_PATH), providers=providers)
        except Exception:
            self.m1_det = ort.InferenceSession(str(M1_DET_PATH), providers=["CPUExecutionProvider"])

        if HAY_FAST_OCR:
            self.m1_ocr = LicensePlateRecognizer(
                onnx_model_path=M1_OCR_ONNX,
                plate_config_path=M1_OCR_YAML,
            )

        if M2_SEG_WEIGHTS.exists():
            print(f"[M2] Cargando modelo propio de segmentación: {M2_SEG_WEIGHTS}")
            self.m2_seg = YOLO(str(M2_SEG_WEIGHTS))
            self.m2_es_propio = True
        else:
            print("[M2] Pesos propios no encontrados; usando fallback COCO yolo11s-seg.pt")
            self.m2_seg = YOLO("yolo11s-seg.pt")
            self.m2_es_propio = False

        if M3_POSE_WEIGHTS.exists():
            print(f"[M3] Cargando modelo propio de keypoints de llantas: {M3_POSE_WEIGHTS}")
            self.m3_pose = YOLO(str(M3_POSE_WEIGHTS))
            self.m3_es_propio = True
        else:
            print("[M3] Pesos propios de llantas no encontrados (entrenar M3 y colocar m3_llantas_pose.pt)")
            self.m3_pose = None
            self.m3_es_propio = False

        print(f"[M4] Cargando modelo de segmentación de pasajeros: {M4_PASSENGERS_WEIGHTS}")
        self.m4_personas = YOLO(M4_PASSENGERS_WEIGHTS)
        self.cargado = True

    # ---- M1: Placas + OCR ----
    def detectar_placas(self, img_bgr: np.ndarray, umbral: float = 0.35) -> list[dict[str, Any]]:
        lado = 384
        alto, ancho = img_bgr.shape[:2]
        escala = min(lado / alto, lado / ancho)
        nw, nh = round(ancho * escala), round(alto * escala)
        mx, my = (lado - nw) / 2, (lado - nh) / 2
        lienzo = cv2.resize(img_bgr, (nw, nh), interpolation=cv2.INTER_LINEAR)
        lienzo = cv2.copyMakeBorder(
            lienzo, round(my - 0.1), round(my + 0.1), round(mx - 0.1), round(mx + 0.1),
            cv2.BORDER_CONSTANT, value=(114, 114, 114),
        )
        entrada = (lienzo[:, :, ::-1].transpose(2, 0, 1) / 255.0).astype(np.float32)[None]
        salida = self.m1_det.run(None, {self.m1_det.get_inputs()[0].name: entrada})[0]

        placas = []
        for _, x1, y1, x2, y2, _, conf in salida:
            if conf < umbral:
                continue
            bx1 = int(max(0, (x1 - mx) / escala))
            by1 = int(max(0, (y1 - my) / escala))
            bx2 = int(min(ancho, (x2 - mx) / escala))
            by2 = int(min(alto, (y2 - my) / escala))
            if bx2 <= bx1 or by2 <= by1:
                continue

            texto_crudo, conf_ocr = "", 0.0
            if self.m1_ocr is not None:
                recorte = cv2.cvtColor(img_bgr[by1:by2, bx1:bx2], cv2.COLOR_BGR2RGB)
                pred = self.m1_ocr.run_one(recorte, return_confidence=True)
                texto_crudo = pred.plate or ""
                if pred.char_probs is not None and len(pred.char_probs) > 0:
                    conf_ocr = float(np.mean(pred.char_probs))

            limpia = re.sub(r"[^A-Z0-9]", "", texto_crudo.upper())
            placas.append({
                "placa": limpia,
                "placa_cruda": texto_crudo,
                "formato_bolivia": bool(FORMATO_BOLIVIA.match(limpia)),
                "confianza_det": round(float(conf), 4),
                "confianza_ocr": round(float(conf_ocr), 4),
                "box": [bx1, by1, bx2, by2],
            })
        placas.sort(key=lambda p: (p["formato_bolivia"], p["confianza_ocr"], p["confianza_det"]), reverse=True)
        return placas

    # ---- M2: Segmentación de vehículos ----
    def segmentar_vehiculos(self, img_bgr: np.ndarray, conf: float = 0.30) -> list[dict[str, Any]]:
        r = self.m2_seg.predict(img_bgr, conf=conf, device=DEVICE, agnostic_nms=True, verbose=False)[0]
        H, W = r.orig_shape
        dets = []
        if r.boxes is None or len(r.boxes) == 0:
            return dets
        clases = r.boxes.cls.cpu().numpy().astype(int)
        confs = r.boxes.conf.cpu().numpy()
        cajas = r.boxes.xyxy.cpu().numpy()
        polis = r.masks.xy if r.masks is not None else [np.zeros((0, 2))] * len(clases)
        for c, s, b, poly in zip(clases, confs, cajas, polis):
            raw_name = str(r.names[c]).lower().strip()
            cat = NORMALIZAR_CLASE.get(raw_name)
            if cat is None:
                continue
            mask = np.zeros((H, W), np.uint8)
            if len(poly) >= 3:
                cv2.fillPoly(mask, [poly.astype(np.int32)], 1)
            else:
                x1, y1, x2, y2 = map(int, b)
                mask[max(0, y1):min(H, y2), max(0, x1):min(W, x2)] = 1
            area = float((b[2] - b[0]) * (b[3] - b[1]))
            dets.append({
                "categoria": cat,
                "conf": round(float(s), 4),
                "box": [float(v) for v in b],
                "area": area,
                "mask": mask.astype(bool),
            })
        dets.sort(key=lambda d: d["area"], reverse=True)
        return dets

    @staticmethod
    def _elegir_vehiculo(vehiculos: list[dict], placa: dict | None) -> dict | None:
        """Vehículo principal = el que contiene la placa leída; si no hay placa, el más grande."""
        if not vehiculos:
            return None
        if placa is not None:
            px1, py1, px2, py2 = placa["box"]
            cx, cy = (px1 + px2) / 2.0, (py1 + py2) / 2.0
            parea = max(1.0, (px2 - px1) * (py2 - py1))
            candidatos = []
            for v in vehiculos:
                x1, y1, x2, y2 = v["box"]
                # La caja del vehículo debe contener la placa y ser claramente más grande que ella
                if x1 <= cx <= x2 and y1 <= cy <= y2 and v["area"] > 6 * parea:
                    candidatos.append(v)
            if candidatos:
                return max(candidatos, key=lambda v: v["conf"] * np.sqrt(v["area"]))
        grandes = [v for v in vehiculos if v["area"] > 0]
        return grandes[0] if grandes else None

    # ---- M3: Keypoints de ruedas -> conteo de ejes ----
    def detectar_llantas(self, img_bgr: np.ndarray, conf: float = 0.25) -> list[dict[str, Any]]:
        if self.m3_pose is None:
            return []
        r = self.m3_pose.predict(img_bgr, conf=conf, device=DEVICE, verbose=False)[0]
        llantas = []
        if r.keypoints is not None and r.boxes is not None and len(r.boxes) > 0:
            xy = r.keypoints.xy.cpu().numpy()
            kc = r.keypoints.conf.cpu().numpy() if r.keypoints.conf is not None else np.ones(xy.shape[:2])
            for b, s, p, c in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy(), xy, kc):
                llantas.append({
                    "conf": float(s),
                    "box": [float(v) for v in b],
                    "kps": np.concatenate([p, c[:, None]], axis=1),  # (5, 3)
                })
        return llantas

    # ---- Lógica geométrica del docente para ejes ----
    @staticmethod
    def _altura_visible(l: dict) -> float:
        return max(1.0, float(l["kps"][1, 1] - l["kps"][2, 1]))

    @staticmethod
    def _contenida(a: list[float], b: list[float]) -> float:
        x1, y1 = max(a[0], b[0]), max(a[1], b[1])
        x2, y2 = min(a[2], b[2]), min(a[3], b[3])
        inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        area = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
        return inter / area

    def _limpiar_llantas(self, llantas: list[dict]) -> list[dict]:
        orden = sorted(llantas, key=lambda l: -(l["box"][2] - l["box"][0]) * (l["box"][3] - l["box"][1]))
        res = []
        for l in orden:
            if all(self._contenida(l["box"], r["box"]) < UMBRAL_CONTENCION for r in res):
                res.append(l)
        return res

    def _analizar_ejes(self, vehiculo: dict, llantas: list[dict]) -> tuple[int | None, str, list[dict]]:
        if not llantas:
            return None, "sin_llantas", []
        x1, y1, x2, y2 = vehiculo["box"]
        # Asociar llantas cuyo centro cae dentro de la caja del vehículo (con pequeño margen)
        mx, my = (x2 - x1) * 0.08, (y2 - y1) * 0.12
        asociadas = []
        for l in llantas:
            cx, cy = float(l["kps"][0, 0]), float(l["kps"][0, 1])
            if (x1 - mx) <= cx <= (x2 + mx) and (y1 - my) <= cy <= (y2 + my):
                asociadas.append(l)
        asociadas = self._limpiar_llantas(asociadas)
        if not asociadas:
            return None, "sin_llantas", []

        hmax = max(self._altura_visible(l) for l in asociadas)
        cercanas = [l for l in asociadas if self._altura_visible(l) >= UMBRAL_CERCANA * hmax]
        proporcion = (x2 - x1) / max(1.0, y2 - y1)

        if len(cercanas) == 2 and proporcion < 1.6:
            a, b = cercanas
            angostas = all((l["kps"][4, 0] - l["kps"][3, 0]) / self._altura_visible(l) < 0.65 for l in cercanas)
            misma_altura = abs(a["kps"][1, 1] - b["kps"][1, 1]) < 0.15 * hmax
            if angostas and misma_altura:
                return None, "frontal/posterior", cercanas

        xs = sorted(float(l["kps"][0, 0]) for l in cercanas)
        diam = float(np.median([self._altura_visible(l) for l in cercanas]))
        ejes = 1 + sum(1 for a, b in zip(xs, xs[1:]) if (b - a) >= SEPARACION_EJE * diam)
        return int(ejes), "lateral", cercanas

    # ---- M4 (Bonus +5): Conteo de pasajeros dentro del vehículo por segmentación ----
    def contar_pasajeros(self, img_bgr: np.ndarray, vehiculo: dict | None, conf: float = 0.25) -> tuple[int, list[np.ndarray]]:
        if vehiculo is None or self.m4_personas is None:
            return 0, []
        r = self.m4_personas.predict(img_bgr, classes=[0], conf=conf, imgsz=960, device=DEVICE, verbose=False)[0]   # 960 px: personas pequeñas
        if r.boxes is None or len(r.boxes) == 0:
            return 0, []
        H, W = r.orig_shape
        vx1, vy1, vx2, vy2 = vehiculo["box"]
        vh = max(1.0, vy2 - vy1)
        v_mask = vehiculo["mask"]
        es_moto = vehiculo.get("categoria") == "moto"
        abierto = vehiculo.get("categoria") in ("camion", "bus")   # carrocería / bus panorámico
        candidatos = []
        cajas = r.boxes.xyxy.cpu().numpy()
        polis = r.masks.xy if r.masks is not None else [np.zeros((0, 2))] * len(cajas)
        for b, poly in zip(cajas, polis):
            px1, py1, px2, py2 = b
            p_mask = np.zeros((H, W), np.uint8)
            if len(poly) >= 3:
                cv2.fillPoly(p_mask, [poly.astype(np.int32)], 1)
            else:
                p_mask[int(py1):int(py2), int(px1):int(px2)] = 1
            p_mask = p_mask.astype(bool)
            ph = py2 - py1
            cx = (px1 + px2) / 2
            if not (vx1 <= cx <= vx2):
                continue
            solap = float((p_mask & v_mask).sum()) / max(1.0, float(p_mask.sum()))
            inter = max(0.0, min(px2, vx2) - max(px1, vx1)) * max(0.0, min(py2, vy2) - max(py1, vy1))
            ioa = inter / max(1.0, (px2 - px1) * ph)   # fracción de la caja de la persona dentro del vehículo
            if es_moto:
                # Piloto/acompañante: sentado sobre la moto. Las máscaras persona/moto se excluyen,
                # por eso se usa la caja; puede apoyar los pies en el suelo.
                if ioa >= 0.35 and py1 <= vy1 + 0.25 * vh and ph >= 0.5 * vh:
                    candidatos.append((ioa, p_mask))
                continue
            # Peatón al lado: sus pies llegan al piso del vehículo -> no es pasajero.
            if py2 >= vy2 - 0.10 * vh or ph > 1.3 * vh:
                continue
            min_alto = 0.035 * H   # tamaño mínimo relativo a la IMAGEN (la caja del vehículo puede venir inflada)
            visto_por_ventana = solap >= 0.5 and ph >= min_alto
            sentado_encima = (abierto and vy1 - 0.15 * vh <= py2 <= vy1 + 0.8 * vh
                              and ph >= min_alto and ioa >= 0.25)
            if visto_por_ventana or sentado_encima:
                candidatos.append((ioa, p_mask))
        if es_moto:
            candidatos = sorted(candidatos, key=lambda t: -t[0])[:2]   # piloto + 1 acompañante
        mascaras_pasajeros = [m for _, m in candidatos]
        return len(mascaras_pasajeros), mascaras_pasajeros

    # ---- Renderizado visual (estilo exacto del notebook del docente) ----
    def dibujar_evidencia(
        self,
        img_bgr: np.ndarray,
        vehiculo: dict | None,
        llantas: list[dict],
        placa: dict | None,
        ejes_final: int,
        pasajeros: int,
        mascaras_pasajeros: list[np.ndarray],
    ) -> str:
        out = img_bgr.copy()
        if vehiculo is not None:
            cat = vehiculo["categoria"]
            color = COLORES_BGR.get(cat, (18, 156, 243))
            capa = out.copy()
            capa[vehiculo["mask"]] = color
            out = cv2.addWeighted(capa, 0.28, out, 0.72, 0)

            for pm in mascaras_pasajeros:
                p_capa = out.copy()
                p_capa[pm] = (255, 255, 0)
                out = cv2.addWeighted(p_capa, 0.35, out, 0.65, 0)

            x1, y1, x2, y2 = map(int, vehiculo["box"])
            cv2.rectangle(out, (x1, y1), (x2, y2), color, 3)
            etiqueta = f"{cat.capitalize()} | {len(llantas)} llantas | ejes: {ejes_final}"
            if pasajeros > 0:
                etiqueta += f" | pax: {pasajeros}"
            (tw, th), _ = cv2.getTextSize(etiqueta, cv2.FONT_HERSHEY_SIMPLEX, 0.75, 2)
            cv2.rectangle(out, (x1, max(0, y1 - th - 12)), (x1 + tw + 10, max(th + 12, y1)), color, -1)
            cv2.putText(out, etiqueta, (x1 + 5, max(th + 6, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2, cv2.LINE_AA)

        # Llantas + 5 keypoints + esqueleto amarillo (idéntico a captura de referencia)
        for l in llantas:
            lx1, ly1, lx2, ly2 = map(int, l["box"])
            cv2.rectangle(out, (lx1, ly1), (lx2, ly2), (0, 220, 220), 2)
            kps = l["kps"]
            for a, b in ESQUELETO:
                if kps[a, 2] > 0.05 and kps[b, 2] > 0.05:
                    p1 = (int(kps[a, 0]), int(kps[a, 1]))
                    p2 = (int(kps[b, 0]), int(kps[b, 1]))
                    cv2.line(out, p1, p2, (0, 255, 255), 2, cv2.LINE_AA)
            for idx, (kx, ky, kc) in enumerate(kps):
                if kc > 0.05:
                    cv2.circle(out, (int(kx), int(ky)), 5, KPT_COLORES_BGR[idx], -1, cv2.LINE_AA)
                    cv2.circle(out, (int(kx), int(ky)), 5, (0, 0, 0), 1, cv2.LINE_AA)

        # Placa
        if placa is not None:
            px1, py1, px2, py2 = placa["box"]
            cv2.rectangle(out, (px1, py1), (px2, py2), (0, 220, 0), 3)
            cv2.putText(
                out, placa["placa"] or "?", (px1, max(26, py1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.85, (0, 220, 0), 2, cv2.LINE_AA,
            )

        ok, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 82])
        if not ok:
            return ""
        return "data:image/jpeg;base64," + base64.b64encode(buf).decode("utf-8")

    # ---- Inferencia completa M1 + M2 + M3 + M4 ----
    def inferir_completo(self, img_bytes: bytes) -> dict[str, Any]:
        img_bgr = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
        if img_bgr is None:
            raise ValueError("No se pudo decodificar la imagen JPEG/PNG.")

        t_total = time.perf_counter()
        with self.lock:
            t1 = time.perf_counter()
            placas = self.detectar_placas(img_bgr)
            ms_m1 = round((time.perf_counter() - t1) * 1000, 1)

            t2 = time.perf_counter()
            vehiculos = self.segmentar_vehiculos(img_bgr)
            ms_m2 = round((time.perf_counter() - t2) * 1000, 1)

            t3 = time.perf_counter()
            llantas_all = self.detectar_llantas(img_bgr)
            ms_m3 = round((time.perf_counter() - t3) * 1000, 1)

            placa_ppal = placas[0] if placas else None
            vehiculo_ppal = self._elegir_vehiculo(vehiculos, placa_ppal)

            if vehiculo_ppal is not None:
                ejes_raw, vista, llantas_cercanas = self._analizar_ejes(vehiculo_ppal, llantas_all)
                categoria = vehiculo_ppal["categoria"]
                conf_cat = vehiculo_ppal["conf"]
            else:
                # Sin vehículo segmentado: los ejes se estiman igual con las llantas visibles
                if llantas_all:
                    bx = np.array([l["box"] for l in llantas_all])
                    pseudo = {"box": [bx[:, 0].min(), bx[:, 1].min() - (bx[:, 3] - bx[:, 1]).max() * 2, bx[:, 2].max(), bx[:, 3].max()]}
                    ejes_raw, vista, llantas_cercanas = self._analizar_ejes(pseudo, llantas_all)
                else:
                    ejes_raw, vista, llantas_cercanas = None, "sin_vehiculo", []
                categoria = ""
                conf_cat = 0.0

            # Ejes por defecto si la vista es frontal/posterior o no hay llantas visibles
            ejes_final = ejes_raw if (ejes_raw is not None and ejes_raw >= 2) else 2

            t4 = time.perf_counter()
            pasajeros, mascaras_pax = self.contar_pasajeros(img_bgr, vehiculo_ppal)
            ms_m4 = round((time.perf_counter() - t4) * 1000, 1)

            anotada_b64 = self.dibujar_evidencia(
                img_bgr, vehiculo_ppal, llantas_cercanas, placa_ppal, ejes_final, pasajeros, mascaras_pax
            )

        latencia_ms = round((time.perf_counter() - t_total) * 1000, 1)
        return {
            "placa": placa_ppal["placa"] if placa_ppal else "",
            "placa_cruda": placa_ppal["placa_cruda"] if placa_ppal else "",
            "confianza": placa_ppal["confianza_ocr"] if placa_ppal else 0.0,
            "formato_bolivia": placa_ppal["formato_bolivia"] if placa_ppal else False,
            "categoria": categoria,
            "confianza_categoria": conf_cat,
            "vehiculo_detectado": vehiculo_ppal is not None,
            "ejes": ejes_final,
            "ejes_detectados_raw": ejes_raw,
            "llantas_visibles": len(llantas_cercanas),
            "vista": vista,
            "pasajeros": pasajeros,
            "latencia_ms": latencia_ms,
            "desglose_ms": {"m1_placa_ocr": ms_m1, "m2_segmentacion": ms_m2, "m3_keypoints": ms_m3, "m4_pasajeros": ms_m4},
            "vehiculos_detectados": len(vehiculos),
            "placas_detectadas": placas,
            "imagen_anotada_b64": anotada_b64,
        }

    # ---- Solo M1 + OCR (para consultas por imagen del agente) ----
    def inferir_solo_placa(self, img_bytes: bytes) -> dict[str, Any]:
        img_bgr = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
        if img_bgr is None:
            raise ValueError("No se pudo decodificar la imagen.")
        t0 = time.perf_counter()
        with self.lock:
            placas = self.detectar_placas(img_bgr)
        p = placas[0] if placas else None
        return {
            "placa": p["placa"] if p else "",
            "placa_cruda": p["placa_cruda"] if p else "",
            "confianza": p["confianza_ocr"] if p else 0.0,
            "formato_bolivia": p["formato_bolivia"] if p else False,
            "latencia_ms": round((time.perf_counter() - t0) * 1000, 1),
        }


# ==============================================================================
# Aplicación FastAPI
# ==============================================================================
engine = PeajeInferenceEngine()
app = FastAPI(title="IAM-811 Endpoint de Inferencia — Control de Peaje", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event():
    engine.cargar()


def _validar_token(x_api_token: str | None):
    if not API_TOKEN or x_api_token != API_TOKEN:
        raise HTTPException(status_code=401, detail="X-API-Token inválido")


@app.get("/health")
def health():
    return {
        "estado": "ok" if engine.cargado else "cargando",
        "dispositivo": DEVICE,
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
        "modelos": {
            "m1_placas_ocr": "yolov9-t-384 + fast-plate-ocr",
            "m2_segmentacion": "propio (5 clases)" if engine.m2_es_propio else "fallback COCO",
            "m3_keypoints_ruedas": "propio (5 kpts)" if engine.m3_es_propio else "pendiente_pesos",
            "m4_pasajeros": M4_PASSENGERS_WEIGHTS,
        },
        "agente_llm": agente_llm.estado_llm(),
    }


@app.post("/agente/redactar")
async def agente_redactar(request: Request, x_api_token: str | None = Header(default=None)):
    """Recibe {pregunta, datos, respuesta_base} del backend (datos = UNA consulta a la BD) y redacta con el LLM."""
    _validar_token(x_api_token)
    body = await request.json()
    datos = body.get("datos") or {}
    base = body.get("respuesta_base") or ""
    if not isinstance(datos, dict):
        raise HTTPException(status_code=400, detail="'datos' debe ser un objeto JSON")
    if datos.get("modo") == "conversacion":   # mensaje sin placa: saludo, ayuda o tema ajeno
        return await run_in_threadpool(agente_llm.conversar, str(body.get("pregunta") or ""), base)
    return await run_in_threadpool(agente_llm.redactar, str(body.get("pregunta") or ""), datos, base)


@app.post("/infer")
async def infer(
    request: Request,
    file: UploadFile | None = File(default=None),
    x_api_token: str | None = Header(default=None),
):
    _validar_token(x_api_token)
    datos = await file.read() if file is not None else await request.body()
    if not datos:
        raise HTTPException(status_code=400, detail="Imagen vacía")
    try:
        return await run_in_threadpool(engine.inferir_completo, datos)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/infer/placa")
async def infer_placa(
    request: Request,
    file: UploadFile | None = File(default=None),
    x_api_token: str | None = Header(default=None),
):
    _validar_token(x_api_token)
    datos = await file.read() if file is not None else await request.body()
    if not datos:
        raise HTTPException(status_code=400, detail="Imagen vacía")
    try:
        return await run_in_threadpool(engine.inferir_solo_placa, datos)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
