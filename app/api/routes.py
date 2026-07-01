import csv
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