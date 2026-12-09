import math
import threading

import cv2
import mediapipe as mp
from ultralytics import YOLO

from . import YOLO_WEIGHTS
from .errors import InputDecodeError

SAMPLE_EVERY = 30  # run the models on every 30th frame
MAX_SAMPLED_FRAMES = 300
MAX_SECONDS = 120
MAX_FPS = 240
DEFAULT_FPS = 30.0  # used when the container reports no usable frame rate
MAX_FRAME_LONG_SIDE, MAX_FRAME_SHORT_SIDE = 1920, 1080  # 1080p, either orientation


def _too_large(width, height) -> bool:
    return max(width, height) > MAX_FRAME_LONG_SIDE or min(width, height) > MAX_FRAME_SHORT_SIDE


def _usable_fps(fps) -> float:
    """The container's frame rate, or DEFAULT_FPS if it is missing, NaN, inf or implausible."""
    try:
        fps = float(fps)
    except (TypeError, ValueError):
        return DEFAULT_FPS
    return fps if math.isfinite(fps) and 0 < fps <= MAX_FPS else DEFAULT_FPS

class VideoAnalyzer:
    def __init__(self):
        # MediaPipe graphs keep per-stream state and are not thread-safe, so Pose and
        # FaceMesh are created per call. The YOLO model is shared, so calls are serialised.
        self.mp_pose = mp.solutions.pose
        self.mp_face = mp.solutions.face_mesh
        self.yolo_model = YOLO(str(YOLO_WEIGHTS))
        self._yolo_lock = threading.Lock()
        
    def analyze_video(self, video_path):
        """
        Analyze video for medical conditions.

        Frames are processed as they are decoded and never kept. Pose, face and
        YOLO run on every SAMPLE_EVERY-th frame; decoding stops after
        MAX_SAMPLED_FRAMES sampled frames or MAX_SECONDS of video (counted in
        frames). Only counts are returned, never raw landmarks. Videos larger
        than 1080p are refused.
        """
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise InputDecodeError("video")
        try:
            if _too_large(cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT)):
                raise InputDecodeError("video")
            with self.mp_pose.Pose() as pose, self.mp_face.FaceMesh() as face:
                return self._analyze_capture(cap, pose, face)
        finally:
            cap.release()

    def _analyze_capture(self, cap, pose, face):
        max_frames = int(MAX_SECONDS * _usable_fps(cap.get(cv2.CAP_PROP_FPS)))
        pose_frames = 0
        face_frames = 0
        detections = []
        frame_count = 0

        while cap.isOpened():
            if len(detections) >= MAX_SAMPLED_FRAMES or frame_count >= max_frames:
                break
            ret, frame = cap.read()
            if not ret:
                break
            sampled = frame_count % SAMPLE_EVERY == 0
            frame_count += 1
            if not sampled:
                continue
            shape = getattr(frame, "shape", None)
            if shape is not None and _too_large(shape[1], shape[0]):
                raise InputDecodeError("video")  # the header understated the frame size

            # Convert to RGB for MediaPipe
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            if pose.process(rgb_frame).pose_landmarks:
                pose_frames += 1
            if face.process(rgb_frame).multi_face_landmarks:
                face_frames += 1
            with self._yolo_lock:
                results = self.yolo_model(frame, verbose=False)
            detections.append(results[0].boxes.data.tolist())

        if frame_count == 0:
            raise InputDecodeError("video")

        return {
            "detections": detections,
            "frame_count": frame_count,
            "sampled_frames": len(detections),
            "pose_detected_frames": pose_frames,
            "face_detected_frames": face_frames,
        }

    def analyze_gait(self, video_path):
        """
        Analyze walking patterns
        """
        try:
            cap = cv2.VideoCapture(video_path)
            gait_data = []
            pose = self.mp_pose.Pose()

            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                    
                # Convert to RGB for MediaPipe
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                # Analyze pose for gait
                pose_results = pose.process(rgb_frame)
                if pose_results.pose_landmarks:
                    gait_data.append(pose_results.pose_landmarks.landmark)

            cap.release()
            pose.close()
            
            return {"status": "success", "gait_patterns": gait_data}
            
        except Exception as e:
            return {"error": str(e)}
            
    def analyze_facial_movements(self, video_path):
        """
        Analyze facial movements for neurological conditions
        """
        try:
            cap = cv2.VideoCapture(video_path)
            facial_data = []
            face = self.mp_face.FaceMesh()

            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                    
                # Convert to RGB for MediaPipe
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                # Analyze face
                face_results = face.process(rgb_frame)
                if face_results.multi_face_landmarks:
                    facial_data.append(face_results.multi_face_landmarks[0].landmark)

            cap.release()
            face.close()
            
            return {"status": "success", "facial_patterns": facial_data}
            
        except Exception as e:
            return {"error": str(e)} 