import csv
import cv2

import base64
import tempfile
from fastapi import UploadFile, File, Form
import os
import time
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core.config import settings
from app.core.logger import logger
from app.services.vlm_service import detect_fire_smoke
from app.streams.manager import StreamManager


api = APIRouter()


# ---------- Request / Response Models ----------

class DetectRequest(BaseModel):
    frames: List[str]
    client_id: Optional[str] = "unknown"


class DetectResponse(BaseModel):
    fire: bool
    smoke: bool
    duration_seconds: float
    client_id: str


class StreamStartRequest(BaseModel):
    stream_id: str
    rtsp_url: str


class StreamStopRequest(BaseModel):
    stream_id: str


# ---------- Routes ----------

@api.post("/detect", response_model=DetectResponse, tags=["Detection"])
def detect(body: DetectRequest):
    """
    Detect fire and smoke from a list of base64 encoded JPEG frames.
    """
    start = time.time()

    logger.info(f"{len(body.frames)} frames received from {body.client_id}")

    try:

        result = detect_fire_smoke(body.frames)

        duration = round(time.time() - start, 3)

        logger.info(
            f"fire={result['fire']} "
            f"smoke={result['smoke']} "
            f"time={duration}s"
        )

        return DetectResponse(
            fire=result["fire"],
            smoke=result["smoke"],
            duration_seconds=duration,
            client_id=body.client_id
        )

    except Exception as e:

        logger.exception("Detection failed")

        raise HTTPException(status_code=500, detail=str(e))


@api.get("/health", tags=["General"])
def health():
    """
    Health check — confirms the server is running.
    """
    return {"status": "ok"}


@api.get("/stats", tags=["General"])
def stats():
    """
    Returns the last 10 rows of GPU/CPU stats from tegrastats.
    """
    try:

        with open(settings.LOG_FILE, "r") as f:
            rows = list(csv.DictReader(f))

        return {"stats": rows[-10:]}

    except Exception:

        raise HTTPException(status_code=404, detail="No stats yet")


@api.post("/stream/start", tags=["Streams"])
def start_stream(body: StreamStartRequest):
    """
    Start an RTSP stream by providing a stream_id and rtsp_url.
    """
    success = StreamManager.start_stream(body.stream_id, body.rtsp_url)

    if not success:
        raise HTTPException(status_code=400, detail="Stream already exists")

    return {
        "message": "Stream started",
        "stream_id": body.stream_id
    }


@api.post("/stream/stop", tags=["Streams"])
def stop_stream(body: StreamStopRequest):
    """
    Stop an active RTSP stream by stream_id.
    """
    success = StreamManager.stop_stream(body.stream_id)

    if not success:
        raise HTTPException(status_code=404, detail="Invalid stream_id")

    return {"message": "Stream stopped"}


@api.get("/stream/list", tags=["Streams"])
def list_streams():
    """
    List all currently active RTSP stream IDs.
    """
    return {"streams": StreamManager.get_streams()}


@api.get("/snapshots", tags=["Snapshots"])
def list_snapshots(stream_id: Optional[str] = None):
    """
    List all saved fire/smoke snapshots.
    Optionally filter by stream_id query param.
    Example: /snapshots?stream_id=cam_1
    """
    try:

        files = os.listdir(settings.SNAPSHOT_DIR)

        files = [f for f in files if f.endswith(".jpg")]

        if stream_id:
            files = [f for f in files if f.startswith(stream_id)]

        files.sort(reverse=True)

        snapshots = [
            {
                "filename": f,
                "stream_id": f.split("_")[0],
                "timestamp": "_".join(f.replace(".jpg", "").split("_")[1:]),
                "url": f"/snapshots/{f}"
            }
            for f in files
        ]

        return {
            "total": len(snapshots),
            "snapshots": snapshots
        }

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))


@api.get("/snapshots/{filename}", tags=["Snapshots"])
def get_snapshot(filename: str):
    """
    Download or display a specific snapshot by filename.
    Example: /snapshots/cam_1_20260701_110515.jpg
    """
    path = os.path.join(settings.SNAPSHOT_DIR, filename)

    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Snapshot not found")

    return FileResponse(
        path=path,
        media_type="image/jpeg",
        filename=filename
    )


@api.post("/video/analyze", tags=["Video"])
async def analyze_video(
    stream_id: str = Form(...),
    video: UploadFile = File(...)
):
    """
    Analyze a video file for fire and smoke.
    Accepts a video file + stream_id.
    Returns fire/smoke result with snapshot URLs if detected.
    """
    # Save uploaded video to a temp file
    suffix = os.path.splitext(video.filename)[-1] or ".mp4"

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await video.read())
        tmp_path = tmp.name

    try:

        cap = cv2.VideoCapture(tmp_path)

        if not cap.isOpened():
            raise HTTPException(status_code=400, detail="Could not open video file")

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS) or 1

        # Sample 1 frame every second
        sample_interval = max(1, int(fps))

        fire_detected = False
        smoke_detected = False
        fire_snapshot_url = None
        smoke_snapshot_url = None

        frame_idx = 0

        logger.info(f"[{stream_id}] Video analysis started — {total_frames} frames @ {fps}fps")

        while True:

            ret, frame = cap.read()

            if not ret:
                break

            # Only process every N frames
            if frame_idx % sample_interval != 0:
                frame_idx += 1
                continue

            # Encode frame to base64
            _, buffer = cv2.imencode(".jpg", frame)
            b64 = base64.b64encode(buffer).decode("utf-8")

            try:
                result = detect_fire_smoke([b64])
            except Exception as e:
                logger.warning(f"[{stream_id}] Frame {frame_idx} inference failed: {e}")
                frame_idx += 1
                continue

            os.makedirs(settings.SNAPSHOT_DIR, exist_ok=True)

            # Save fire snapshot (first occurrence only)
            if result["fire"] and not fire_detected:
                fire_detected = True
                filename = f"{stream_id}_fire_{time.strftime('%Y%m%d_%H%M%S')}.jpg"
                path = os.path.join(settings.SNAPSHOT_DIR, filename)
                cv2.imwrite(path, frame)
                fire_snapshot_url = f"/snapshots/{filename}"
                logger.info(f"[{stream_id}] Fire snapshot saved: {path}")

            # Save smoke snapshot (first occurrence only)
            if result["smoke"] and not smoke_detected:
                smoke_detected = True
                filename = f"{stream_id}_smoke_{time.strftime('%Y%m%d_%H%M%S')}.jpg"
                path = os.path.join(settings.SNAPSHOT_DIR, filename)
                cv2.imwrite(path, frame)
                smoke_snapshot_url = f"/snapshots/{filename}"
                logger.info(f"[{stream_id}] Smoke snapshot saved: {path}")

            # Stop early if both detected
            if fire_detected and smoke_detected:
                logger.info(f"[{stream_id}] Both detected — stopping early")
                break

            frame_idx += 1

        cap.release()

        logger.info(
            f"[{stream_id}] Video analysis done — "
            f"fire={fire_detected} smoke={smoke_detected}"
        )

        return {
            "stream_id": stream_id,
            "fire": fire_detected,
            "smoke": smoke_detected,
            "fire_snapshot_url": fire_snapshot_url,
            "smoke_snapshot_url": smoke_snapshot_url,
            "frames_analyzed": frame_idx // sample_interval
        }

    finally:
        os.unlink(tmp_path)  # clean up temp file