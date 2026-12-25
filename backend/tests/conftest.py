"""The API tests use a real PostgreSQL. `docker compose run --rm test` provides it."""
import os

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from api.app import create_app
from ml.dataset import load, split

NORMAL = {"air_temperature_k": 298.1, "process_temperature_k": 308.6, "rotational_speed_rpm": 1551,
          "torque_nm": 42.8, "tool_wear_min": 0}
# Too little difference between the temperatures, and slow.
OVERHEATING = {"air_temperature_k": 302.5, "process_temperature_k": 310.4, "rotational_speed_rpm": 1320,
               "torque_nm": 55, "tool_wear_min": 100}


@pytest.fixture(scope="session")
def raw():
    return load()


@pytest.fixture(scope="session")
def train(raw):
    return split(raw)[0]


@pytest.fixture(scope="session")
def database():
    url = os.environ["TEST_DATABASE_URL"]
    name = conninfo_to_dict(url)["dbname"]
    assert name.endswith("_test"), "This database will be deleted, so its name has to end with _test."
    with psycopg.connect(make_conninfo(url, dbname="postgres"), autocommit=True) as connection:
        connection.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        connection.execute(f'CREATE DATABASE "{name}"')
    return url


@pytest.fixture(scope="session")
def app(database):
    return create_app(database)


@pytest.fixture
def client(app, database):
    with psycopg.connect(database) as connection:
        connection.execute("TRUNCATE predictions")
    return app.test_client()
