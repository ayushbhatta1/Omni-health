import hashlib
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import torch  # noqa: F401  (fail early if torch is missing)
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    CLIPModel,
    CLIPProcessor,
    Wav2Vec2Model,
    Wav2Vec2Processor,
)
from ultralytics import YOLO

from app.ai_models import FACE_MODEL, MODELS_DIR, POSE_MODEL, YOLO_WEIGHTS

# MediaPipe Tasks models: versioned URLs on Google's model host, pinned by SHA-256
MEDIAPIPE_MODELS = [
    (POSE_MODEL, "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
     "pose_landmarker_full/float16/1/pose_landmarker_full.task",
     "5134a3aad27a58b93da0088d431f366da362b44e3ccfbe3462b3827a839011b1"),
    (FACE_MODEL, "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
     "face_landmarker/float16/1/face_landmarker.task",
     "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"),
]


def download_mediapipe_models():
    MODELS_DIR.mkdir(exist_ok=True)
    for path, url, sha256 in MEDIAPIPE_MODELS:
        print(f"Downloading MediaPipe {path.name}...")
        with urllib.request.urlopen(url, timeout=60) as resp:
            data = resp.read()
        if hashlib.sha256(data).hexdigest() != sha256:
            raise RuntimeError(f"{path.name}: SHA-256 mismatch, not saved")
        path.write_bytes(data)


def download_models():
    """
    Download all required model weights
    """
    print("Downloading model weights...")

    # Weights go to the default Hugging Face cache, which is where the analyzers
    # in app/ai_models load them from. yolov8n.pt goes to models/ in the
    # repository, where the analyzers look for it.
    # Download CLIP model
    print("Downloading CLIP model...")
    CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
    CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")

    # Download Wav2Vec2 model
    print("Downloading Wav2Vec2 model...")
    Wav2Vec2Model.from_pretrained("facebook/wav2vec2-base-960h")
    Wav2Vec2Processor.from_pretrained("facebook/wav2vec2-base-960h")

    # Download BioClinicalBERT model
    print("Downloading BioClinicalBERT model...")
    AutoModelForSequenceClassification.from_pretrained("emilyalsentzer/Bio_ClinicalBERT")
    AutoTokenizer.from_pretrained("emilyalsentzer/Bio_ClinicalBERT")

    # Download YOLOv8 model
    print("Downloading YOLOv8 model...")
    MODELS_DIR.mkdir(exist_ok=True)
    YOLO(str(YOLO_WEIGHTS))

    download_mediapipe_models()

    print("All models downloaded successfully!")

if __name__ == "__main__":
    download_models()
