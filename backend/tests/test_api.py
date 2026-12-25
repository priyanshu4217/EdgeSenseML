import io

import psycopg
import pytest

from api.app import create_app
from ml.features import FEATURES
from tests.conftest import NORMAL, OVERHEATING


def upload(client, text):
    return client.post("/api/predictions/file", data={"file": (io.BytesIO(text.encode()), "readings.csv")})


def test_a_reading_gets_a_score_a_risk_and_a_model_version(client):
    normal = client.post("/api/predictions", json=NORMAL)
    overheating = client.post("/api/predictions", json=OVERHEATING)

    assert normal.status_code == overheating.status_code == 201
    assert normal.json["risk"] == "low"
    assert overheating.json["risk"] == "high"
    assert 0 <= normal.json["score"] < overheating.json["score"] <= 1
    assert normal.json["model_version"] == client.get("/api/model").json["version"]
    assert "synthetic data" in normal.json["note"]


def test_a_prediction_is_stored_with_its_input_and_model(client, database):
    saved = client.post("/api/predictions", json=OVERHEATING).json
    with psycopg.connect(database) as connection:
        row = connection.execute(
            f"SELECT {', '.join(FEATURES)}, score, risk, source, sha256 FROM predictions JOIN model_versions ON version = model_version "
            "WHERE id = %s", (saved["id"],)).fetchone()
    card = client.get("/api/model").json
    assert row == (*OVERHEATING.values(), saved["score"], "high", "form", card["sha256"])


def test_starting_again_keeps_the_history(client, database):
    client.post("/api/predictions", json=NORMAL)
    restarted = create_app(database).test_client()
    assert len(restarted.get("/api/predictions").json) == 1
    assert [version["predictions"] for version in restarted.get("/api/model").json["versions"]] == [1]


@pytest.mark.parametrize("name, value, expected", [
    ("torque_nm", None, "Is missing."),
    ("torque_nm", "forty", "Enter a number."),
    ("torque_nm", True, "Enter a number."),
    ("torque_nm", float("nan"), "Enter a number."),
    ("torque_nm", -1, "Has to be between 0 and 500 Nm."),
    ("air_temperature_k", 25, "Enter kelvin, not degrees Celsius: 25 °C is 298.1 K."),
])
def test_an_unusable_value_is_refused_with_a_reason(client, name, value, expected):
    response = client.post("/api/predictions", json={**NORMAL, name: value})
    assert response.status_code == 400
    assert response.json["fields"] == {name: expected}
    assert client.get("/api/predictions").json == []


@pytest.mark.parametrize("request_options", [{"json": [1, 2]}, {"data": "{", "content_type": "application/json"}, {"data": "x"}])
def test_a_broken_request_gets_an_error_in_json(client, request_options):
    response = client.post("/api/predictions", **request_options)
    assert response.status_code in (400, 415)
    assert response.json["error"]


def test_values_unlike_the_training_data_are_pointed_out(client):
    response = client.post("/api/predictions", json={**NORMAL, "air_temperature_k": 320, "process_temperature_k": 331})
    assert response.status_code == 201
    assert response.json["outside_range"] == ["air_temperature_k", "process_temperature_k"]
    assert client.post("/api/predictions", json=NORMAL).json["outside_range"] == []


def test_a_file_is_checked_row_by_row(client):
    answer = upload(client, "\ufeff" + "\n".join([
        ",".join([*FEATURES, "comment"]),
        "298.1,308.6,1551,42.8,0,fine",
        "25,35,1551,42.8,0,celsius",
        "",
        "302.5,310.4,1320,55,100,hot",
        "298.1,308.6,,abc,0,broken",
    ])).json
    assert [(row["line"], row["risk"]) for row in answer["results"]] == [(2, "low"), (5, "high")]
    assert [problem["line"] for problem in answer["problems"]] == [3, 6]
    assert answer["problems"][1]["fields"] == {"rotational_speed_rpm": "Is missing.", "torque_nm": "Enter a number."}
    assert answer["ignored_columns"] == ["comment"]
    assert [row["source"] for row in client.get("/api/predictions").json] == ["file", "file"]


@pytest.mark.parametrize("text, message", [
    ("", "Missing: Air temperature"),
    ("torque_nm\n40", "Missing: Air temperature"),
    (",".join(FEATURES), "no rows"),
    (",".join([*FEATURES, "torque_nm"]) + "\n1,2,3,4,5,6", "more than one column"),
    (",".join(FEATURES) + "\n" + "298,308,1500,40,0\n" * 10_001, "more than 10,000 rows"),
])
def test_an_unusable_file_is_refused_with_a_reason(client, text, message):
    response = upload(client, text)
    assert response.status_code == 400
    assert message in response.json["error"]
    assert client.get("/api/predictions").json == []


def test_a_file_that_is_too_large_or_not_text_is_refused(client):
    assert upload(client, "x" * 3_000_000).status_code == 413
    response = client.post("/api/predictions/file", data={"file": (io.BytesIO(b"\xff\xfe\x00\x01"), "photo.jpg")})
    assert "not a CSV file" in response.json["error"]
    assert client.post("/api/predictions/file", data={}).json["error"] == "Choose a CSV file."


def test_devices_with_their_latest_readings(client):
    for wear in range(70):
        client.post("/api/predictions", json={**NORMAL, "tool_wear_min": wear, "device": "mill-1"})
    client.post("/api/predictions", json={**OVERHEATING, "device": " mill-2 "})
    client.post("/api/predictions", json=NORMAL)

    first, second = client.get("/api/devices").json["devices"]

    assert (first["device"], second["device"]) == ("mill-1", "mill-2")
    assert [reading["tool_wear_min"] for reading in first["readings"]] == list(range(10, 70))
    assert second["readings"][0]["risk"] == "high"
    assert client.post("/api/predictions", json={**NORMAL, "device": ""}).status_code == 400


def test_the_history_can_be_filtered_and_paged(client):
    for reading in (NORMAL, OVERHEATING, NORMAL, OVERHEATING):
        client.post("/api/predictions", json=reading)
    newest = client.get("/api/predictions?risk=high&limit=1").json
    older = client.get(f"/api/predictions?risk=high&limit=1&before={newest[0]['id']}").json
    assert newest[0]["id"] > older[0]["id"]
    assert client.get("/api/predictions?source=device").json == []
    assert client.get("/api/predictions?risk=huge").status_code == 400


def test_health(client):
    assert client.get("/api/health").json["status"] == "ok"
