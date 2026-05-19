import json
import requests

from app.core.config import settings
from app.services.image_service import resize_frame


def detect_fire_smoke(frames_b64):

    content = []

    for b64 in frames_b64:

        resized = resize_frame(b64)

        content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/jpeg;base64,{resized}"
            }
        })

    content.append({
        "type": "text",
        "text": (
            'Analyze ALL these frames. '
            'Reply ONLY with this JSON, nothing else: '
            '{"fire": true or false, "smoke": true or false}'
        )
    })

    response = requests.post(
        f"{settings.VLM_SERVER}/v1/chat/completions",
        headers={"Content-Type": "application/json"},
        json={
            "model": settings.MODEL,
            "messages": [
                {
                    "role": "user",
                    "content": content
                }
            ],
            "max_tokens": 50,
            "temperature": 0.1,
            "chat_template_kwargs": {
                "enable_thinking": False
            }
        },
        timeout=120
    )

    response.raise_for_status()

    result = response.json()

    return json.loads(
        result["choices"][0]["message"]["content"]
    )