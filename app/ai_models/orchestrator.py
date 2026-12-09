from typing import Dict, List, Union
from functools import cached_property
import importlib
import logging
import threading

from .errors import ModelUnavailableError

logger = logging.getLogger("omni_health")
_load_failures_logged = set()


def _load(modality: str, module: str, cls: str):
    """Import an analyzer on first use. Any failure to import or load (missing
    packages or weights, incompatible versions, corrupt files) means the modality
    is unavailable on this machine, not that the input was bad."""
    try:
        return getattr(importlib.import_module(module, __package__), cls)()
    except Exception as exc:
        if modality not in _load_failures_logged:
            _load_failures_logged.add(modality)
            # Type only, logged once per modality: messages can hold local paths
            logger.error("Could not load the %s model: %s", modality, type(exc).__name__)
        raise ModelUnavailableError(modality) from exc


class AIOrchestrator:
    """Load a modality's dependencies and weights when it is first requested."""

    def __init__(self):
        # One lock per analyzer, so concurrent first requests load each model once
        self._load_locks = {name: threading.Lock() for name in
                            ("vision_analyzer", "audio_analyzer", "video_analyzer", "text_analyzer")}

    def _load_once(self, attr: str, modality: str, module: str, cls: str):
        with self._load_locks[attr]:
            if attr in self.__dict__:  # another thread loaded it while we waited
                return self.__dict__[attr]
            return _load(modality, module, cls)

    @cached_property
    def vision_analyzer(self):
        return self._load_once("vision_analyzer", "image", ".vision", "VisionAnalyzer")

    @cached_property
    def audio_analyzer(self):
        return self._load_once("audio_analyzer", "audio", ".audio", "AudioAnalyzer")

    @cached_property
    def video_analyzer(self):
        return self._load_once("video_analyzer", "video", ".video", "VideoAnalyzer")

    @cached_property
    def text_analyzer(self):
        return self._load_once("text_analyzer", "text", ".text", "TextAnalyzer")

    def analyze_input(self, 
                     text: str = None,
                     image_path: str = None,
                     audio_path: str = None,
                     video_path: str = None) -> Dict:
        """
        Analyze all provided inputs and generate a comprehensive medical assessment.

        Errors propagate: InputDecodeError means a file could not be decoded (422),
        ModelUnavailableError a missing model (503), anything else is a bug (500).
        """
        results = {
            "text_analysis": None,
            "vision_analysis": None,
            "audio_analysis": None,
            "video_analysis": None,
            "differential_diagnosis": [],
            "confidence_scores": {},
            "recommendations": []
        }
        
        # Analyze text if provided
        if text:
            text_results = self.text_analyzer.analyze_symptoms(text)
            results["text_analysis"] = text_results
            
        # Analyze image if provided
        if image_path:
            vision_results = self.vision_analyzer.analyze_image(image_path)
            results["vision_analysis"] = vision_results
            
        # Analyze audio if provided
        if audio_path:
            audio_results = self.audio_analyzer.analyze_audio(audio_path)
            results["audio_analysis"] = audio_results
            
        # Analyze video if provided
        if video_path:
            video_results = self.video_analyzer.analyze_video(video_path)
            results["video_analysis"] = video_results
            
        # Generate differential diagnosis
        results["differential_diagnosis"] = self._generate_differential_diagnosis(results)
        
        # Calculate confidence scores
        results["confidence_scores"] = self._calculate_confidence_scores(results)
        
        # Generate recommendations
        results["recommendations"] = self._generate_recommendations(results)
        
        return results

    def _generate_differential_diagnosis(self, results: Dict) -> List[Dict]:
        """
        Generate differential diagnosis based on all available data
        """
        diagnoses = []
        # Add logic to combine all analyses and generate differential diagnosis
        return diagnoses
        
    def _calculate_confidence_scores(self, results: Dict) -> Dict:
        """
        Calculate confidence scores for each potential diagnosis
        """
        confidence_scores = {}
        # Add logic to calculate confidence scores
        return confidence_scores
        
    def _generate_recommendations(self, results: Dict) -> List[str]:
        """
        Generate medical recommendations based on analysis
        """
        recommendations = []
        # Add logic to generate recommendations
        return recommendations
        
    def get_follow_up_questions(self, results: Dict) -> List[str]:
        """
        Generate relevant follow-up questions based on analysis
        """
        questions = []
        # Add logic to generate follow-up questions
        return questions 