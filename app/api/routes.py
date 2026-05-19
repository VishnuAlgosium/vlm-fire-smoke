import csv
import time

from flask import Blueprint, jsonify, request

from app.core.config import settings
from app.core.logger import logger
from app.services.vlm_service import detect_fire_smoke
from app.streams.manager import StreamManager


api = Blueprint("api", __name__)


@api.route("/detect", methods=["POST"])
def detect():

    start = time.time()

    data = request.get_json()

    if not data or "frames" not in data:
        return jsonify({"error": "Missing frames"}), 400

    frames = data["frames"]

    client_id = data.get("client_id", "unknown")

    logger.info(
        f"{len(frames)} frames received from {client_id}"
    )

    try:

        result = detect_fire_smoke(frames)

        duration = round(time.time() - start, 3)

        logger.info(
            f"fire={result['fire']} "
            f"smoke={result['smoke']} "
            f"time={duration}s"
        )

        return jsonify({
            "fire": result["fire"],
            "smoke": result["smoke"],
            "duration_seconds": duration,
            "client_id": client_id
        })

    except Exception as e:

        logger.exception("Detection failed")

        return jsonify({
            "error": str(e)
        }), 500


@api.route("/health", methods=["GET"])
def health():

    return jsonify({
        "status": "ok"
    })


@api.route("/stats", methods=["GET"])
def stats():

    try:

        with open(settings.LOG_FILE, "r") as f:

            rows = list(csv.DictReader(f))

        return jsonify({
            "stats": rows[-10:]
        })

    except Exception:

        return jsonify({
            "error": "No stats yet"
        }), 404



@api.route("/stream/start", methods=["POST"])
def start_stream():

    data = request.get_json()

    stream_id = data.get("stream_id")
    rtsp_url = data.get("rtsp_url")

    if not stream_id or not rtsp_url:

        return jsonify({
            "error": "Missing stream_id or rtsp_url"
        }), 400

    success = StreamManager.start_stream(
        stream_id,
        rtsp_url
    )

    if not success:

        return jsonify({
            "error": "Stream already exists"
        }), 400

    return jsonify({
        "message": "Stream started",
        "stream_id": stream_id
    })



@api.route("/stream/stop", methods=["POST"])
def stop_stream():

    data = request.get_json()

    stream_id = data.get("stream_id")

    success = StreamManager.stop_stream(
        stream_id
    )

    if not success:

        return jsonify({
            "error": "Invalid stream_id"
        }), 404

    return jsonify({
        "message": "Stream stopped"
    })


@api.route("/stream/list", methods=["GET"])
def list_streams():

    return jsonify({
        "streams": StreamManager.get_streams()
    })