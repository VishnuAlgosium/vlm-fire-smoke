from app.main import create_app
from app.core.config import settings

app = create_app()

if __name__ == "__main__":

    print(
        f"🚀 Fire/Smoke Detection Server running "
        f"on {settings.HOST}:{settings.PORT}"
    )

    app.run(
        host=settings.HOST,
        port=settings.PORT
    )