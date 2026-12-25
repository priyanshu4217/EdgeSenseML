"""The HTTP interface."""
import os
from datetime import datetime, timezone

from flask import Flask, jsonify, request
from flask.json.provider import DefaultJSONProvider
from psycopg import OperationalError
from psycopg_pool import PoolTimeout
from werkzeug.exceptions import HTTPException

from api.model import Model
from api.readings import Invalid, from_csv, from_json
from api.store import Store

NOTE = ("Demonstration. The model learned from synthetic data and has not been tested on a real machine. "
        "It needs validation on real equipment before anyone relies on it.")


class Json(DefaultJSONProvider):
    sort_keys = False

    @staticmethod
    def default(value):
        return value.isoformat() if isinstance(value, datetime) else DefaultJSONProvider.default(value)


def create_app(database_url=None):
    app = Flask(__name__)
    app.json = Json(app)
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

    model = Model()
    store = Store(database_url or os.environ["DATABASE_URL"])
    store.register(model.card)

    @app.get("/api/health")
    def health():
        store.ready()
        return {"status": "ok", "model_version": model.version}

    @app.get("/api/model")
    def model_card():
        return {**model.card, "note": NOTE, "versions": store.versions()}

    @app.post("/api/predictions")
    def predict_one():
        reading, device = from_json(request.get_json())
        saved, = store.save(model.version, "device" if device else "form", model.assess([reading]), device)
        return {**saved, "note": NOTE}, 201

    @app.post("/api/predictions/file")
    def predict_file():
        if "file" not in request.files:
            raise Invalid("Choose a CSV file.")
        numbered, problems, ignored = from_csv(request.files["file"].read())
        saved = store.save(model.version, "file", model.assess([reading for _, reading in numbered])) if numbered else []
        return {
            "model_version": model.version,
            "note": NOTE,
            "results": [{"line": line, **row} for (line, _), row in zip(numbered, saved)],
            "problems": problems,
            "ignored_columns": ignored,
        }, 201 if saved else 200

    @app.get("/api/predictions")
    def predictions():
        choices = {"source": ("form", "file", "device"), "risk": ("low", "elevated", "high")}
        for name, allowed in choices.items():
            if request.args.get(name) not in (None, *allowed):
                raise Invalid(f"{name} has to be one of: {', '.join(allowed)}.")
        limit = min(max(request.args.get("limit", 50, type=int), 1), 200)
        return jsonify(store.predictions(
            request.args.get("source"), request.args.get("risk"), request.args.get("before", type=int), limit))

    @app.get("/api/devices")
    def devices():
        # The server's own time comes along, because a browser's clock may be wrong.
        return {"now": datetime.now(timezone.utc), "devices": store.devices()}

    @app.errorhandler(Invalid)
    def invalid(error):
        return {"error": str(error), "fields": error.fields}, 400

    @app.errorhandler(HTTPException)
    def http_error(error):
        messages = {413: "The file is larger than 2 MB.", 415: "Send JSON.", 400: "The request cannot be read."}
        return {"error": messages.get(error.code, error.description)}, error.code

    @app.errorhandler(OperationalError)
    @app.errorhandler(PoolTimeout)
    def database_down(error):
        app.logger.error("Database: %s", error)
        return {"error": "The database cannot be reached. Nothing was saved."}, 503

    return app
