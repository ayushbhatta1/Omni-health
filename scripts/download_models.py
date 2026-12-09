import os
import torch
from transformers import CLIPProcessor, CLIPModel, Wav2Vec2Processor, Wav2Vec2Model, AutoTokenizer, AutoModelForSequenceClassification
from ultralytics import YOLO

def download_models():
    """
    Download all required model weights
    """
    print("Downloading model weights...")
    
    # Weights go to the default Hugging Face cache, which is where the analyzers
    # in app/ai_models load them from. Run from the repository root so that
    # yolov8n.pt lands where the analyzers look for it.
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
    YOLO('yolov8n.pt')
    
    print("All models downloaded successfully!")

if __name__ == "__main__":
    download_models() 