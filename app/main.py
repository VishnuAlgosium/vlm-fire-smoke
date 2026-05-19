from flask import Flask

from app.api.routes import api
from app.services.tegrastats_service import start_tegrastats_logger


def create_app():

    app = Flask(__name__)

    app.register_blueprint(api)

    start_tegrastats_logger()

    return app