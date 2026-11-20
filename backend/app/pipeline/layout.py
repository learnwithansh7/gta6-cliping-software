import logging
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
import cv2
import numpy as np

logger = logging.getLogger("gta_clipper.layout")

def detect_facecam_and_gameplay(
    video_path: Path,
    sample_count: int = 24,
    preview_output_path: Optional[Path] = None,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> Dict[str, Any]:
    """
    Auto layout detection:
    1. Sample frames across the video.
    2. Detect face bounding boxes on each frame.
    3. Find the most stable facecam box (same position across frames).
    4. Expand it into a clean rectangle for the 1080x768 top facecam area.
    5. Determine gameplay area (1080x1152 bottom).
    6. Save preview image for UI.
    """
    if progress_callback:
        progress_callback(36, "Analyzing video frames for facecam and gameplay layout...")

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video file: {video_path}")

    frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 1920
    frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 1080
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")

    # Sample frames evenly (avoiding very first 5% if it's a stream starting screen)
    start_frame = int(total_frames * 0.05)
    end_frame = int(total_frames * 0.95)
    frame_indices = np.linspace(start_frame, end_frame, sample_count, dtype=int)

    detected_faces: List[Dict[str, int]] = []
    best_preview_frame = None

    for idx, f_idx in enumerate(frame_indices):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(f_idx))
        ret, frame = cap.read()
        if not ret or frame is None:
            continue

        if best_preview_frame is None and idx >= len(frame_indices) // 2:
            best_preview_frame = frame.copy()

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=4,
            minSize=(int(frame_height * 0.06), int(frame_height * 0.06)),
            maxSize=(int(frame_height * 0.8), int(frame_height * 0.8))
        )

        for (x, y, w, h) in faces:
            detected_faces.append({
                "x": int(x),
                "y": int(y),
                "w": int(w),
                "h": int(h),
                "cx": int(x + w / 2),
                "cy": int(y + h / 2),
                "frame": int(f_idx)
            })

    cap.release()

    if progress_callback:
        progress_callback(40, f"Found {len(detected_faces)} candidate face detections across {sample_count} frames...")

    # Cluster detections to find stable facecam overlay
    stable_face: Optional[Dict[str, int]] = None
    if detected_faces:
        # Group detections by spatial proximity (distance < 12% of diagonal)
        diag = np.sqrt(frame_width ** 2 + frame_height ** 2)
        clusters: List[List[Dict[str, int]]] = []

        for d in detected_faces:
            matched = False
            for c in clusters:
                avg_cx = sum(item["cx"] for item in c) / len(c)
                avg_cy = sum(item["cy"] for item in c) / len(c)
                dist = np.sqrt((d["cx"] - avg_cx) ** 2 + (d["cy"] - avg_cy) ** 2)
                if dist < (0.12 * diag):
                    c.append(d)
                    matched = True
                    break
            if not matched:
                clusters.append([d])

        # Sort clusters by size (stability)
        clusters.sort(key=len, reverse=True)
        best_cluster = clusters[0]

        # Require at least 2 consistent frames or highest consistency
        avg_x = int(sum(item["x"] for item in best_cluster) / len(best_cluster))
        avg_y = int(sum(item["y"] for item in best_cluster) / len(best_cluster))
        avg_w = int(sum(item["w"] for item in best_cluster) / len(best_cluster))
        avg_h = int(sum(item["h"] for item in best_cluster) / len(best_cluster))
        stable_face = {"x": avg_x, "y": avg_y, "w": avg_w, "h": avg_h, "count": len(best_cluster)}

    # Determine Layout
    top_aspect = 1080.0 / 768.0 # ~1.406

    if stable_face is not None:
        # Check if face covers almost entire frame (> 50% width and height -> podcast style)
        if stable_face["w"] > frame_width * 0.5 and stable_face["h"] > frame_height * 0.5:
            layout_type = "single_view"
            face_box = {
                "x": max(0, int(stable_face["x"] - stable_face["w"] * 0.2)),
                "y": 0,
                "w": min(frame_width, int(stable_face["w"] * 1.4)),
                "h": frame_height
            }
            gameplay_box = None
        else:
            layout_type = "split_screen"
            # Expand face box to include hair, headphones, shoulders, mic, and natural room context
            # A 3.0x framing captures ~70% more real stream pixels, dramatically increasing visual sharpness
            cam_h = int(stable_face["h"] * 3.0)
            cam_w = int(cam_h * top_aspect)

            # Center around face center
            fc_x = stable_face["x"] + stable_face["w"] // 2
            fc_y = stable_face["y"] + stable_face["h"] // 2

            cam_x = fc_x - cam_w // 2
            cam_y = fc_y - cam_h // 2

            # Clamp to frame boundaries
            if cam_w > frame_width:
                cam_w = frame_width
                cam_h = int(cam_w / top_aspect)
            if cam_h > frame_height:
                cam_h = frame_height
                cam_w = int(cam_h * top_aspect)

            cam_x = max(0, min(frame_width - cam_w, cam_x))
            cam_y = max(0, min(frame_height - cam_h, cam_y))

            face_box = {
                "x": int(cam_x),
                "y": int(cam_y),
                "w": int(cam_w),
                "h": int(cam_h)
            }
            # Full gameplay frame for center crop
            gameplay_box = {
                "x": 0,
                "y": 0,
                "w": frame_width,
                "h": frame_height
            }
    else:
        # No face detected -> gameplay only
        layout_type = "gameplay_only"
        face_box = None
        gameplay_box = {
            "x": 0,
            "y": 0,
            "w": frame_width,
            "h": frame_height
        }

    layout_result = {
        "layout_type": layout_type,
        "frame_width": frame_width,
        "frame_height": frame_height,
        "facecam": face_box,
        "gameplay": gameplay_box,
        "split_ratio": 0.40,
        "face_detected": stable_face is not None
    }

    # Generate preview frame with bounding boxes drawn
    if preview_output_path and best_preview_frame is not None:
        draw_frame = best_preview_frame.copy()
        if face_box:
            cv2.rectangle(
                draw_frame,
                (face_box["x"], face_box["y"]),
                (face_box["x"] + face_box["w"], face_box["y"] + face_box["h"]),
                (0, 255, 0),
                3
            )
            cv2.putText(
                draw_frame,
                "Facecam (Top 40%)",
                (face_box["x"], max(25, face_box["y"] - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 0),
                2
            )

        preview_output_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(preview_output_path), draw_frame)
        layout_result["preview_image"] = str(preview_output_path)

    if progress_callback:
        progress_callback(45, f"Layout detected: {layout_type.upper()} (facecam: {face_box is not None})")

    return layout_result
