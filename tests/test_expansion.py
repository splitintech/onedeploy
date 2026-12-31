"""Read-only qualification contracts, including an actual loopback HTTP transport."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import socket
from threading import Thread
from urllib.parse import urlsplit

import pytest

from onedeploy.autodeploy.capabilities import provider_capabilities
from onedeploy.autodeploy.expansion import QUALIFICATIONS, qualification
from onedeploy.autodeploy import native_observation
from onedeploy.errors import OnedeployError

_CONNECT = socket.socket.connect


@pytest.mark.parametrize("provider", sorted(QUALIFICATIONS))
def test_all_expansion_rows(provider, tmp_path):
    worksheet = QUALIFICATIONS[provider]
    for filename in worksheet.files:
        candidate = tmp_path / filename
        candidate.parent.mkdir(parents=True, exist_ok=True)
        candidate.write_text("private marker or executable input")
    report = qualification(provider, path=tmp_path, observe=True)
    assert report["strategy"] == provider_capabilities(provider)["strategy"]
    assert report["owner"] and report["qualification_gate"]
    assert not report["execution_authorized"] and not report["live_qualified"] and not report["mutation_performed"]
    assert "private marker" not in json.dumps(report)
    if report["status"] == "held":
        assert report["hold"] and report["observation"] == {"state": "not_requested"}
    else:
        assert report["local"]["signals"] == list(worksheet.files)
        assert report["required_fields"] == report["missing_fields"]
        expected = "input_required" if provider_capabilities(provider)["readiness_interface"] == "native_read_only" else "transport_unqualified"
        assert report["observation"]["state"] == expected
        if provider in {"coder", "devpod"}:
            assert report["status"] == "workspace_lifecycle_only"


@pytest.mark.parametrize("provider,targets", [
    ("fly", ["app=valid", "app=two"]),
    ("fly", ["image=unsafe:latest"]),
    ("fly", ["app=--option"]),
    ("skypilot", ["task_file=../escape.yaml"]),
    ("replicate", ["visibility=internal"]),
    ("replicate", ["model_version=" + "a" * 40]),
    ("cloudflare", ["compatibility_date=2025-02-29"]),
    ("koyeb", ["source_kind=image", "branch=main"]),
    ("vercel", ["account=sample", "token=synthetic-private"]),
])
def test_inputs_fail_closed(provider, targets):
    with pytest.raises(OnedeployError) as caught:
        qualification(provider, values=targets)
    assert caught.value.code == "invalid_config"


def test_koyeb_sources_have_distinct_requirements():
    git_report = qualification("koyeb", values=["source_kind=git"])
    image_report = qualification("koyeb", values=["source_kind=image"])
    assert {"revision", "repository", "branch"} <= set(git_report["missing_fields"])
    assert "image" in image_report["missing_fields"] and "revision" not in image_report["missing_fields"]


def test_local_evidence_skips_symlinks(tmp_path):
    outside = tmp_path / "private.yaml"
    outside.write_text("PRIVATE")
    checkout = tmp_path / "project"
    checkout.mkdir()
    (checkout / "task.yaml").symlink_to(outside)
    report = qualification("skypilot", path=checkout, values=["task_file=task.yaml"])
    assert report["local"]["signals"] == [] and report["local"]["selected_files"] == {"task_file": False}


@pytest.fixture
def provider_http(monkeypatch):
    requests = []
    responses = {}
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append((self.command, self.path, self.headers.get("Authorization")))
            code, body = responses[urlsplit(self.path).path]
            self.send_response(code)
            if code == 302:
                self.send_header("Location", "/unexpected")
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def log_message(self, *_):
            pass

    try:
        http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    except PermissionError:
        pytest.skip("This sandbox disallows a local HTTP listener")
    worker = Thread(target=http.serve_forever, daemon=True)
    worker.start()
    builder = native_observation.Request

    def connect_loopback(client, address):
        assert address == ("127.0.0.1", http.server_port)
        return _CONNECT(client, address)

    def local_request(url, *args, **kwargs):
        parsed = urlsplit(url)
        assert parsed.scheme == "https"
        assert parsed.hostname in {"api.vercel.com", "api.render.com", "api.cloudflare.com", "api.replicate.com"}
        suffix = f"?{parsed.query}" if parsed.query else ""
        return builder(f"http://127.0.0.1:{http.server_port}{parsed.path}{suffix}", *args, **kwargs)

    monkeypatch.setattr(native_observation, "Request", local_request)
    monkeypatch.setattr(socket.socket, "connect", connect_loopback)
    monkeypatch.setenv("VERCEL_TOKEN", "test-read-only-token")
    monkeypatch.setenv("RENDER_API_KEY", "test-read-only-token")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "test-read-only-token")
    monkeypatch.setenv("REPLICATE_API_TOKEN", "test-read-only-token")
    try:
        yield requests, responses
    finally:
        http.shutdown()
        http.server_close()
        worker.join()


def test_vercel_native_reads_match_exact_target_and_revision(provider_http):
    requests, responses = provider_http
    sha = "1" * 40
    responses["/v9/projects/prj_test"] = (200, {
        "accountId": "team_test", "id": "prj_test",
        "link": {"type": "github", "org": "test", "repo": "widget", "productionBranch": "main",
                 "gitCredentialId": "remote-private-value"},
    })
    record = {"ownerId": "team_test", "projectId": "prj_test", "target": None, "uid": "dpl_test",
              "readyState": "READY", "meta": {"githubCommitSha": sha, "githubCommitRef": "feature"}}
    responses["/v7/deployments"] = (200, {"deployments": [
        record, {**record, "uid": "dpl_prod", "target": "production"},
        {**record, "uid": "dpl_other", "meta": {"githubCommitSha": "2" * 40, "githubCommitRef": "feature"}},
    ]})
    args = ["account=team_test", "project=prj_test", "repository=test/widget", "branch=feature",
            f"revision={sha}", "environment=preview"]
    assert qualification("vercel", values=args)["observation"]["state"] == "not_requested"
    assert not requests
    result = qualification("vercel", values=args, observe=True)
    evidence = result["observation"]
    assert evidence["state"] == "observed" and evidence["native_trigger"] == "unverified"
    assert evidence["deployments"] == [{"deployment_id": "dpl_test", "provider_state": "READY"}]
    assert "remote-private-value" not in json.dumps(result)
    assert evidence["install_additional_trigger"] is False
    assert [method for method, _, _ in requests] == ["GET", "GET"]
    assert f"sha={sha}" in requests[1][1] and all("teamId=team_test" in path for _, path, _ in requests)
    assert {token for _, _, token in requests} == {"Bearer test-read-only-token"}

    responses["/v7/deployments"] = (200, {"deployments": [{**record, "projectId": "prj_wrong"}]})
    assert qualification("vercel", values=args, observe=True)["observation"]["state"] == "target_mismatch"


def test_render_observes_checks_and_exact_revision_without_following_redirects(provider_http):
    requests, responses = provider_http
    sha = "2" * 40
    service = {"id": "srv_test", "ownerId": "tea_test", "repo": "https://github.com/test/widget.git",
               "branch": "main", "autoDeployTrigger": "checksPass"}
    responses["/v1/services/srv_test"] = (200, service)
    responses["/v1/services/srv_test/deploys"] = (200, [
        {"deploy": {"id": "dep_test", "status": "live", "commit": {"id": sha, "message": "secret commit message"}}},
        {"deploy": {"id": "dep_other", "status": "live", "commit": {"id": "3" * 40}}}
    ])
    args = ["account=tea_test", "service=srv_test", "repository=test/widget", "branch=main", f"revision={sha}"]
    observation = qualification("render", values=args, observe=True)["observation"]
    assert observation["native_trigger"] == "checksPass"
    assert observation["approval_or_ci_gates"] == "unverified"
    assert observation["deployments"] == [{"deployment_id": "dep_test", "provider_state": "live"}]
    assert "secret commit message" not in json.dumps(observation)

    for code, state in ((401, "authentication_failed"), (403, "permission_denied"), (302, "provider_unavailable")):
        requests.clear()
        responses["/v1/services/srv_test"] = (code, {})
        assert qualification("render", values=args, observe=True)["observation"]["state"] == state
        assert len(requests) == 1

    responses["/v1/services/srv_test"] = (200, {**service, "branch": "wrong"})
    requests.clear()
    assert qualification("render", values=args, observe=True)["observation"]["state"] == "branch_mismatch"
    assert len(requests) == 1


def test_cloudflare_workers_records_build_receipt_but_holds_pages(provider_http):
    requests, responses = provider_http
    path = '/client/v4/accounts/acct/builds/workers/worker-tag'
    sha = "3" * 40
    responses[path] = (200, {"result": {
        "git_repository": {"provider_type": "github", "provider_account_name": "test", "repo_name": "widget", "branch": "main"},
        "previews_enabled": True, "production_settings": {"environment_variables": {"VALUE": "PRIVATE"}},
    }})
    responses[path + "/builds"] = (200, {"result": [{
        "build_uuid": "test-build", "build_outcome": "success",
        "build_trigger_metadata": {"branch": "feature", "commit_hash": sha},
    }]})
    args = ["account=acct", "environment=preview", "compatibility_date=2026-01-01", "repository=test/widget",
            "branch=feature", f"revision={sha}"]
    assert qualification("cloudflare", values=[*args, "workflow=pages"], observe=True)["observation"]["state"] == "transport_unqualified"
    assert not requests
    result = qualification("cloudflare", values=[*args, "workflow=workers", "worker_tag=worker-tag"], observe=True)
    assert result["observation"]["builds"] == [{"build_id": "test-build", "provider_state": "success"}]
    assert "PRIVATE" not in json.dumps(result)
    assert [method for method, _, _ in requests] == ["GET", "GET"]


def test_replicate_version_and_visibility_are_exact(provider_http):
    requests, responses = provider_http
    version = "e" * 64
    path = "/v1/models/test/widget"
    model = {"owner": "test", "name": "widget", "visibility": "private", "default_example": "private value"}
    responses[path] = (200, model)
    record = {"id": version, "openapi_schema": {"components": {"schemas": {
        "Input": {"type": "object", "description": "private value"}, "Output": {"type": "string"}
    }}}}
    responses[path + "/versions/" + version] = (200, record)
    args = ["owner=test", "model=widget", "visibility=private", f"model_version={version}"]
    observation = qualification("replicate", values=args, observe=True)["observation"]
    assert observation["model_version"] == version and observation["visibility"] == "private"
    assert observation["input_schema"] == observation["output_schema"] == "present"
    assert observation["inference"] == "unverified" and "private value" not in json.dumps(observation)
    assert requests == [("GET", path, "Bearer test-read-only-token"),
                        ("GET", path + "/versions/" + version, "Bearer test-read-only-token")]
    responses[path + "/versions/" + version] = (200, {**record, "id": "f" * 64})
    assert qualification("replicate", values=args, observe=True)["observation"]["state"] == "source_mismatch"
    for field, value, expected in (("visibility", "public", "visibility_mismatch"),
                                   ("owner", "other", "target_mismatch"), ("name", "other", "target_mismatch")):
        requests.clear()
        responses[path] = (200, {**model, field: value})
        assert qualification("replicate", values=args, observe=True)["observation"]["state"] == expected
        assert len(requests) == 1
