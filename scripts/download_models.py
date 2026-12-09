import os
import sys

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

from app.ai_models import MODELS_DIR, YOLO_WEIGHTS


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

    print("All models downloaded successfully!")

if __name__ == "__main__":
    download_models()
