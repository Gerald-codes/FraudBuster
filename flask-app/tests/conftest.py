"""
Test setup: generate the gRPC stubs into a temp dir and import the gateway
with Redis and every downstream service mocked out. No Docker needed.
"""
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "flask-app"


@pytest.fixture(scope="session", autouse=True)
def _generated_protos(tmp_path_factory):
    out = tmp_path_factory.mktemp("protos")
    protos = sorted((ROOT / "protos").glob("*.proto"))
    subprocess.run(
        [sys.executable, "-m", "grpc_tools.protoc", f"-I{ROOT / 'protos'}",
         f"--python_out={out}", f"--grpc_python_out={out}", *map(str, protos)],
        check=True,
    )
    sys.path[:0] = [str(out), str(APP_DIR)]
    yield


@pytest.fixture
def gateway(_generated_protos, monkeypatch):
    import app_grpc

    cache = {}
    monkeypatch.setattr(app_grpc, "get_from_cache", lambda k: cache.get(k))
    monkeypatch.setattr(app_grpc, "set_in_cache", lambda k, v: cache.__setitem__(k, __import__("json").dumps(v)))
    monkeypatch.setattr(app_grpc, "get_recent_products", lambda: [
        {**__import__("json").loads(v), "url": k} for k, v in cache.items()
    ])
    monkeypatch.setattr(app_grpc, "get_from_database", lambda asin: None)
    monkeypatch.setattr(app_grpc, "save_analysis_to_db", lambda *a: {"success": True, "reviews_saved": 2})
    app_grpc.app.config["TESTING"] = True
    app_grpc._test_cache = cache
    return app_grpc
