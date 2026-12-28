from pathlib import Path

# Local weights live in <repo>/models (gitignored), never in the working directory,
# so a file planted in whatever directory the server starts from can't be loaded.
MODELS_DIR = Path(__file__).resolve().parents[2] / "models"
YOLO_WEIGHTS = MODELS_DIR / "yolov8n.pt"
# MediaPipe Tasks models, fetched by scripts/download_models.py
POSE_MODEL = MODELS_DIR / "pose_landmarker_full.task"
FACE_MODEL = MODELS_DIR / "face_landmarker.task"

# TODO(model pinning): pass revision="<commit sha>" and use_safetensors=True to every
# from_pretrained call once the Hub can be checked. huggingface.co was unreachable
# when this was written, so neither the commit hashes nor which repos publish
# safetensors weights could be verified; use_safetensors=True on a repo without
# them would make the modality fail to load.
