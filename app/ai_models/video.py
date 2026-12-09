import cv2
import mediapipe as mp
from ultralytics import YOLO

from . import YOLO_WEIGHTS
from .errors import InputDecodeError

SAMPLE_EVERY = 30  # run YOLO on every 30th frame
MAX_SAMPLED_FRAMES = 300
MAX_SECONDS = 120

class VideoAnalyzer:
    def __init__(self):
        self.mp_pose = mp.solutions.pose
        self.mp_face = mp.solutions.face_mesh
        self.pose = self.mp_pose.Pose()
        self.face = self.mp_face.FaceMesh()
        self.yolo_model = YOLO(str(YOLO_WEIGHTS))
        
    def analyze_video(self, video_path):
        """
        Analyze video for medical conditions.

        Frames are processed as they are decoded and never kept. Pose and face
        run on every frame, YOLO on every SAMPLE_EVERY-th frame; decoding stops
        after MAX_SAMPLED_FRAMES sampled frames or MAX_SECONDS of video.
        """
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise InputDecodeError("video")
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        pose_data = []
        face_data = []
        detections = []
        frame_count = 0

        while cap.isOpened():
            if len(detections) >= MAX_SAMPLED_FRAMES or frame_count / fps >= MAX_SECONDS:
                break
            ret, frame = cap.read()
            if not ret:
                break

            # Convert to RGB for MediaPipe
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # Analyze pose
            pose_results = self.pose.process(rgb_frame)
            if pose_results.pose_landmarks:
                pose_data.append(pose_results.pose_landmarks.landmark)

            # Analyze face
            face_results = self.face.process(rgb_frame)
            if face_results.multi_face_landmarks:
                face_data.append(face_results.multi_face_landmarks[0].landmark)

            # Run YOLO on key frames
            if frame_count % SAMPLE_EVERY == 0:
                results = self.yolo_model(frame, verbose=False)
                detections.append(results[0].boxes.data.tolist())
            frame_count += 1

        cap.release()
        if frame_count == 0:
            raise InputDecodeError("video")

        analysis = {
            "pose_data": pose_data,
            "face_data": face_data,
            "detections": detections,
            "frame_count": frame_count
        }

        return analysis

    def analyze_gait(self, video_path):
        """
        Analyze walking patterns
        """
        try:
            cap = cv2.VideoCapture(video_path)
            gait_data = []
            
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                    
                # Convert to RGB for MediaPipe
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                # Analyze pose for gait
                pose_results = self.pose.process(rgb_frame)
                if pose_results.pose_landmarks:
                    gait_data.append(pose_results.pose_landmarks.landmark)
            
            cap.release()
            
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
            
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                    
                # Convert to RGB for MediaPipe
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                # Analyze face
                face_results = self.face.process(rgb_frame)
                if face_results.multi_face_landmarks:
                    facial_data.append(face_results.multi_face_landmarks[0].landmark)
            
            cap.release()
            
            return {"status": "success", "facial_patterns": facial_data}
            
        except Exception as e:
            return {"error": str(e)} 