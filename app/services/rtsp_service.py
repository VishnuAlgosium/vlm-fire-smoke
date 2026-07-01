import cv2
import time
import base64
import threading
import os

from app.core.logger import logger
from app.core.config import settings
from app.services.vlm_service import detect_fire_smoke


class RTSPStreamHandler:

    def __init__(self, stream_id, rtsp_url):

        self.stream_id = stream_id
        self.rtsp_url = rtsp_url

        self.cap = None

        self.running = False

        self.latest_frame = None

        self.frame_lock = threading.Lock()


        self.capture_thread = None
        self.inference_thread = None

        self.alert_active = False

        self.positive_count = 0

        self.negative_count = 0

    # ---------------------------------------------------------
    # START
    # ---------------------------------------------------------

    def start(self):

        if self.running:
            return

        self.running = True

        self.capture_thread = threading.Thread(
            target=self.capture_loop,
            daemon=True
        )

        self.inference_thread = threading.Thread(
            target=self.inference_loop,
            daemon=True
        )

        self.capture_thread.start()
        self.inference_thread.start()

        logger.info(f"RTSP stream started: {self.stream_id}")

    # ---------------------------------------------------------
    # STOP
    # ---------------------------------------------------------

    def stop(self):

        self.running = False

        if self.cap:
            self.cap.release()

        logger.info(f"RTSP stream stopped: {self.stream_id}")

    # ---------------------------------------------------------
    # CAPTURE LOOP
    # ---------------------------------------------------------

    def connect(self):

        logger.info(f"Connecting RTSP: {self.rtsp_url}")

        self.cap = cv2.VideoCapture(
            self.rtsp_url,
            cv2.CAP_FFMPEG
        )

        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    def capture_loop(self):

        while self.running:

            try:

                if self.cap is None or not self.cap.isOpened():

                    self.connect()

                    time.sleep(2)

                ret, frame = self.cap.read()

                if not ret:

                    logger.warning(
                        f"RTSP disconnected: {self.stream_id}"
                    )

                    self.cap.release()

                    time.sleep(
                        settings.RTSP_RECONNECT_DELAY
                    )

                    continue

                with self.frame_lock:
                    self.latest_frame = frame

            except Exception as e:

                logger.exception(
                    f"Capture error: {e}"
                )

                time.sleep(2)

    # ---------------------------------------------------------
    # FRAME TO BASE64
    # ---------------------------------------------------------

    def frame_to_base64(self, frame):

        _, buffer = cv2.imencode(".jpg", frame)

        return base64.b64encode(
            buffer
        ).decode("utf-8")

    # ---------------------------------------------------------
    # INFERENCE LOOP
    # ---------------------------------------------------------

    def inference_loop(self):

        while self.running:

            try:

                frames_b64 = []
                raw_frames = []

                for _ in range(settings.RTSP_BATCH_SIZE):

                    with self.frame_lock:

                        if self.latest_frame is None:
                            continue

                        frame = self.latest_frame.copy()


                    raw_frames.append(frame)

                    frames_b64.append(
                        self.frame_to_base64(frame)
                    )

                    time.sleep(
                        1 / settings.RTSP_SAMPLE_FPS
                    )

                if len(frames_b64) == 0:
                    continue

                start = time.time()

                result = detect_fire_smoke(frames_b64)

                duration = round(
                    time.time() - start,
                    2
                )

                logger.info(
                    f"[{self.stream_id}] "
                    f"fire={result['fire']} "
                    f"smoke={result['smoke']} "
                    f"time={duration}s"
                )

                # -----------------------------------------
                # ALERT LOGIC
                # -----------------------------------------

                current_time = time.time()

                # -----------------------------------------
                # ALERT STATE LOGIC
                # -----------------------------------------

                detection = (
                    result["fire"]
                    or result["smoke"]
                )

                # -------------------------------------------------
                # POSITIVE DETECTION
                # -------------------------------------------------

                if detection:

                    self.positive_count += 1

                    self.positive_count = min(
                        self.positive_count,
                        settings.ALERT_TRIGGER_COUNT
                    )

                    self.negative_count = 0

                    logger.info(
                        f"[{self.stream_id}] "
                        f"positive_count={self.positive_count}"
                    )

                    # ---------------------------------------------
                    # TRIGGER ALERT
                    # ---------------------------------------------

                    if (
                        not self.alert_active
                        and
                        self.positive_count
                        >= settings.ALERT_TRIGGER_COUNT
                    ):

                        self.alert_active = True

                        self.send_alert(result, raw_frames[-1])

                        logger.warning(
                            f"🚨 ALERT TRIGGERED "
                            f"[{self.stream_id}]"
                        )

                # -------------------------------------------------
                # NEGATIVE DETECTION
                # -------------------------------------------------

                else:

                    self.negative_count += 1

                    self.negative_count = min(
                        self.negative_count,
                        settings.ALERT_RESOLVE_COUNT
                    )


                    self.positive_count = 0

                    logger.info(
                        f"[{self.stream_id}] "
                        f"negative_count={self.negative_count}"
                    )

                    # ---------------------------------------------
                    # RESOLVE ALERT
                    # ---------------------------------------------

                    if (
                        self.alert_active
                        and
                        self.negative_count
                        >= settings.ALERT_RESOLVE_COUNT
                    ):

                        self.alert_active = False

                        self.resolve_alert()

                        logger.info(
                            f"✅ ALERT RESOLVED "
                            f"[{self.stream_id}]"
                        )

            except Exception as e:

                logger.exception(
                    f"Inference error: {e}"
                )

                time.sleep(2)

    # ---------------------------------------------------------
    # ALERT
    # ---------------------------------------------------------

    def send_alert(self, result, frame=None):

        logger.warning(
            f"🚨 ALERT [{self.stream_id}] "
            f"fire={result['fire']} "
            f"smoke={result['smoke']}"
        )

        if frame is not None:

            os.makedirs(settings.SNAPSHOT_DIR, exist_ok=True)

            filename = (
                f"{self.stream_id}_"
                f"{time.strftime('%Y%m%d_%H%M%S')}.jpg"
            )

            path = os.path.join(settings.SNAPSHOT_DIR, filename)

            cv2.imwrite(path, frame)

            logger.info(f"Snapshot saved: {path}")

            # Kafka / webhook / DB insert here


    def resolve_alert(self):

        logger.info(
            f"✅ RESOLVED [{self.stream_id}]"
        )

        # Resolve API
        # requests.post(...)