import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    VLM_SERVER = os.getenv("VLM_SERVER")
    MODEL = os.getenv("MODEL")
    LOG_FILE = os.getenv("LOG_FILE")

    SNAPSHOT_DIR = os.getenv("SNAPSHOT_DIR", "app/snapshots")

    MAX_IMAGE_SIZE = int(os.getenv("MAX_IMAGE_SIZE", 512))
    JPEG_QUALITY = int(os.getenv("JPEG_QUALITY", 75))

    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", 5000))
    LOG_FILE = os.getenv("LOG_FILE","app/logs") 



    RTSP_SAMPLE_FPS = int(os.getenv("RTSP_SAMPLE_FPS", 1))
    RTSP_BATCH_SIZE = int(os.getenv("RTSP_BATCH_SIZE", 4))
    RTSP_RECONNECT_DELAY = int(os.getenv("RTSP_RECONNECT_DELAY", 5))
    ALERT_COOLDOWN = int(os.getenv("ALERT_COOLDOWN", 15))



    ALERT_TRIGGER_COUNT = int(
    os.getenv("ALERT_TRIGGER_COUNT", 5)
    )

    ALERT_RESOLVE_COUNT = int(
        os.getenv("ALERT_RESOLVE_COUNT", 10)
    )

settings = Settings()