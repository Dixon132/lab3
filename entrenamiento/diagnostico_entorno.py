"""Script de diagnóstico de entorno (Python, PyTorch, CUDA, Ultralytics, ONNX, OpenCV).
Ejecutar en cada entorno de la nube (RunPod / Colab / Backend) y guardar salida como evidencia (+5 pts).
"""
import platform
import sys


def check_pkg(name: str, import_name: str | None = None):
    mod_name = import_name or name
    try:
        mod = __import__(mod_name)
        ver = getattr(mod, "__version__", "instalado")
        print(f"  [OK] {name:<22}: {ver}")
        return mod
    except Exception as e:
        print(f"  [--] {name:<22}: NO DISPONIBLE ({e})")
        return None


def main():
    print("=" * 65)
    print("DIAGNOSTICO DE ENTORNO — SISTEMA CONTROL DE PEAJE (IAM-811)")
    print("=" * 65)
    print(f"Sistema Operativo : {platform.system()} {platform.release()} ({platform.machine()})")
    print(f"Python            : {sys.version.split()[0]}")
    print(f"Ejecutable        : {sys.executable}")
    print("-" * 65)

    torch = check_pkg("torch")
    if torch is not None:
        cuda_ok = torch.cuda.is_available()
        print(f"  [GPU] CUDA disponible   : {cuda_ok}")
        print(f"  [GPU] CUDA build        : {torch.version.cuda}")
        if cuda_ok:
            print(f"  [GPU] Dispositivo       : {torch.cuda.get_device_name(0)}")
            mem_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
            print(f"  [GPU] VRAM total        : {mem_gb:.1f} GB")

    check_pkg("ultralytics")
    check_pkg("opencv-python", "cv2")
    check_pkg("onnxruntime")
    check_pkg("fast-plate-ocr", "fast_plate_ocr")
    check_pkg("easyocr")
    check_pkg("roboflow")
    check_pkg("fastapi")
    check_pkg("uvicorn")
    check_pkg("numpy")
    print("=" * 65)


if __name__ == "__main__":
    main()
