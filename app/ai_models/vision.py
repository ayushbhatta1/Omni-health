import threading

import torch
import torchvision
from PIL import Image, UnidentifiedImageError
import numpy as np
from transformers import CLIPProcessor, CLIPModel
from ultralytics import YOLO

from . import YOLO_WEIGHTS
from .errors import InputDecodeError

# Only the formats the API accepts, so no other PIL decoder is reachable
IMAGE_FORMATS = ["PNG", "JPEG", "GIF"]

class VisionAnalyzer:
    def __init__(self):
        self.clip_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
        self.clip_processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
        self.yolo_model = YOLO(str(YOLO_WEIGHTS))
        self._yolo_lock = threading.Lock()  # the model is shared across request threads
        
    def analyze_image(self, image_path):
        """
        Analyze medical images for abnormalities and conditions
        """
        # Load and preprocess image
        try:
            image = Image.open(image_path, formats=IMAGE_FORMATS)
            image.load()
        except (UnidentifiedImageError, ValueError, OSError) as exc:
            raise InputDecodeError("image") from exc
        
        # Run CLIP analysis for general medical conditions
        inputs = self.clip_processor(images=image, return_tensors="pt")
        image_features = self.clip_model.get_image_features(**inputs)
        
        # Run YOLO for object detection and segmentation
        with self._yolo_lock:
            results = self.yolo_model(image, verbose=False)
        
        # Combine results
        analysis = {
            "features": image_features.detach().numpy().tolist(),
            "detections": results[0].boxes.data.tolist(),
            "segmentation": results[0].masks.data.tolist() if results[0].masks else None
        }
        
        return analysis

    def detect_skin_conditions(self, image_path):
        """
        Specialized analysis for skin conditions
        """
        try:
            image = Image.open(image_path, formats=IMAGE_FORMATS)
            # Add specialized skin condition detection logic
            return {"status": "success", "conditions": []}
        except Exception as e:
            return {"error": str(e)}
            
    def analyze_medical_imaging(self, image_path, modality="xray"):
        """
        Analyze medical imaging (X-ray, MRI, CT)
        """
        try:
            image = Image.open(image_path, formats=IMAGE_FORMATS)
            # Add specialized medical imaging analysis logic
            return {"status": "success", "findings": []}
        except Exception as e:
            return {"error": str(e)} 