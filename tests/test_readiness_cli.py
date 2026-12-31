"""Run the real CLI and adapters through official-shaped executable stand-ins."""
from datetime import datetime, timedelta, timezone
import json
import os
import subprocess
import sys

from jsonschema import validate
import pytest
import yaml

from onedeploy import core
from onedeploy.cli import machine_schema


CLI_EMULATOR = """
import json
from pathlib import Path
import sys

args = sys.argv[1:]
provider = Path(sys.argv[0]).name
resource = Path(SIM_ROOT) / (provider + "-resource.json")
failure = Path(SIM_ROOT) / "lost-response"
revoked = Path(SIM_ROOT) / "revoked"
versions = {"daytona": "0.226.0", "railway": "5.71.0", "modal": "1.6.2"}
current = json.loads(resource.read_text()) if resource.exists() else {"count": 0, "tag": ""}
ident = "revoked" if revoked.exists() else "account"
release = str(current["count"] + 1)

def write(tag=""):
    updated = {"count": current["count"] + 1, "tag": tag}
    resource.write_text(json.dumps(updated))
    if failure.exists():
        sys.exit(1)

if args == ["--version"]:
    print(provider + " " + versions[provider])
    sys.exit()
if provider == "railway":
    if args[0] == "whoami":
        out = {"email": ident + "@example.invalid", "name": "Synthetic", "workspaces": [{"id": "workspace", "name": "Synthetic"}]}
    elif args[0] == "status":
        out = {"id": "project", "services": [{"id": "service"}], "environments": [
            {"id": "staging", "serviceInstances": [{"serviceId": "service", "environmentId": "staging",
               "latestDeployment": {"id": "revision-" + release, "status": "SUCCESS"}}]}
        ]}
    elif args[0] == "logs":
        print('{"message": "synthetic service log"}')
        sys.exit()
    elif args[0] == "up":
        assert "--detach" in args and "--ci" not in args
        assert Path("Dockerfile").is_file()
        write()
        out = {"deploymentId": "revision-" + str(current["count"] + 2), "logsUrl": "https://example.invalid/log?token=private"}
    else:
        sys.exit(2)
elif provider == "modal":
    if args[:2] == ["profile", "list"]:
        out = [{"name": "simulation", "workspace": ident, "active": True}]
    elif args[:2] == ["app", "info"]:
        out = {"app_id": "ap-test", "description": "test-app", "environment_name": "staging",
               "lifecycle": {"state": "deployed", "version": int(release)}}
    elif args[:2] == ["app", "history"]:
        out = [{"version": "v" + release, "tag": current["tag"]}]
    elif args[:2] == ["app", "logs"]:
        print("synthetic service log")
        sys.exit()
    elif args[0] == "deploy":
        assert Path(args[1]).is_file()
        write(args[args.index("--tag") + 1])
        out = {}
    else:
        sys.exit(2)
else:
    sandbox = {"id": "sb-test", "name": "test-sandbox", "state": "started" if current["count"] else "stopped",
               "organizationId": "account", "public": False, "autoStopInterval": 15, "autoDestroyAt": EXPIRY}
    if args[:2] == ["organization", "members"]:
        out = [{"organizationId": ident, "email": "private@example.invalid"}]
    elif args[0] == "list":
        out = {"items": [sandbox], "nextCursor": None}
    elif args[0] == "info":
        out = sandbox
    elif args[0] == "start":
        write()
        out = {}
    elif args[0] == "exec":
        out = [200, 503] if (Path(SIM_ROOT) / "unhealthy").exists() else [200, 200]
    else:
        sys.exit(2)
print(json.dumps(out))
"""


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    bins = tmp_path / "bin"
    bins.mkdir()
    expiry = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
    for provider in ("railway", "modal", "daytona"):
        command = bins / provider
        command.write_text(f"#!{sys.executable}\nSIM_ROOT = {str(tmp_path)!r}\nEXPIRY = {expiry!r}\n" + CLI_EMULATOR)
        command.chmod(0o700)
    monkeypatch.setenv("PATH", str(bins) + os.pathsep + os.environ["PATH"])
    project = tmp_path / "project"
    project.mkdir()
    (project / "Dockerfile").write_text('FROM scratch\nEXPOSE 8000\nCMD ["demo"]\n')
    (project / "modal_app.py").write_text('import modal\napp = modal.App("test-app")\n')
    receipts = tmp_path / "receipts"
    receipts.mkdir(mode=0o700)

    def run(*args, expected=0):
        command = subprocess.run([sys.executable, "-m", "onedeploy", *map(str, args), "--json"],
                                 capture_output=True, text=True, timeout=20, check=False)
        value = json.loads(command.stdout)
        validate(value, machine_schema("result"))
        assert command.returncode == expected, (command.stderr, value)
        return value, command.stderr

    return project, receipts, run


def manifest(project, provider, profile, unhealthy=False):
    target = {"account": "account"}
    source = {"path": "."}
    runtime = {}
    if provider == "railway":
        target.update(account="account@example.invalid", project="project", environment="staging", service="service")
    elif provider == "modal":
        target.update(environment="staging", app="test-app", mode="existing")
        source.update(entrypoint="modal_app.py", trust_code=True)
    else:
        target.update(sandbox="test-sandbox", mode="existing")
        runtime.update(port=8000, health_path="/healthy", ready_path="/ready")
        if unhealthy:
            (project.parent / "unhealthy").touch()
    value = {"version": 1, "name": "test-app", "provider": provider, "profile": profile, "source": source,
             "target": target, "runtime": runtime}
    path = project / "onedeploy.yaml"
    path.write_text(yaml.safe_dump(value))
    return path


def test_same_discovery_command_with_docker_only_input(workspace):
    project, _, cli = workspace
    for provider, status in (("railway", "input_required"), ("daytona", "input_required"), ("modal", "unsupported_capability")):
        output, _ = cli("discover", "--provider", provider, "--path", project / "Dockerfile")
        validate(output["result"], machine_schema("discovery"))
        assert output["result"]["status"] == status


@pytest.mark.parametrize(("provider", "profile", "phase"), [
    ("railway", "docker-http", "executed"), ("railway", "asgi", "executed"), ("railway", "worker", "executed"),
    ("modal", "asgi", "executed"), ("daytona", "docker-http", "healthy"),
    ("daytona", "asgi", "healthy"), ("daytona", "model", "healthy"),
    ("daytona", "docker-http", "executed"),
])
def test_same_apply_and_status_contract(workspace, provider, profile, phase):
    project, receipts, cli = workspace
    path = manifest(project, provider, profile, unhealthy=phase == "executed")
    assert cli("config", "validate", "--manifest", path)[0]["result"]["valid"]
    assert cli("inspect", "--manifest", path)[0]["result"]["remote_inspected"] is False
    reviewed = project.parent / "reviewed.json"
    plan = cli("plan", "--manifest", path, "--allow-dirty", "--inspect-remote", "--out", reviewed)[0]["result"]
    assert plan["phase"] == "planned" and plan["expires_at"] - plan["issued_at"] == 900
    account = "account@example.invalid" if provider == "railway" else "account"
    assert plan["manifest"]["target"]["account"] == account and plan["remote_preconditions"]["transport"]["version"]
    assert cli("deploy", "--plan", reviewed, "--approve-plan", "declined", expected=4)[0]["error"]["code"] == "approval_required"
    writes = project.parent / f"{provider}-resource.json"
    assert not writes.exists()
    receipt, stderr = cli("deploy", "--plan", reviewed, "--approve-plan", plan["id"], "--state-dir", receipts)
    assert "example.invalid/log" not in json.dumps(receipt)
    assert json.loads(writes.read_text())["count"] == 1
    assert any(json.loads(line)["phase"] == "approved" for line in stderr.splitlines())
    assert receipt["result"]["phase"] == phase
    status, _ = cli("status", "--deployment", plan["id"], "--state-dir", receipts)
    assert status["result"]["phase"] == phase
    assert status["result"]["layers"]["deployment_observed"] is True
    if provider == "daytona":
        assert cli("logs", "--deployment", plan["id"], "--state-dir", receipts, expected=3)[0]["error"]["code"] == "unsupported"
    else:
        assert "synthetic service log" in json.dumps(cli("logs", "--deployment", plan["id"], "--state-dir", receipts)[0])
    (project.parent / "revoked").touch()
    assert cli("status", "--deployment", plan["id"], "--state-dir", receipts, expected=5)[0]["error"]["code"] == "authentication_failed"
    assert cli("status", "--deployment", plan["id"], "--state-dir", receipts, "--local-only")[0]["result"]["phase"] == phase


def test_expired_plan_id_fails_without_transport(workspace):
    project, _, cli = workspace
    path = manifest(project, "railway", "docker-http")
    reviewed = project.parent / "expired.json"
    plan = core.make_plan(path, allow_dirty=True, inspect_remote=True)
    core._stamp_plan(plan, plan["issued_at"] - core.PLAN_APPROVAL_SECONDS)
    core.save_plan(plan, reviewed)
    # Even a provider identity check would now return a different error.
    (project.parent / "revoked").touch()
    error = cli("deploy", "--plan", reviewed, "--approve-plan", plan["id"], expected=9)[0]["error"]
    assert error["code"] == "stale_plan" and not error["mutation_possible"]


def test_lost_provider_response_never_replays_and_completion_never_proposes_redeploy(workspace):
    project, receipts, cli = workspace
    reviewed = project.parent / "reviewed.json"
    path = manifest(project, "railway", "docker-http")
    plan = cli("plan", "--manifest", path, "--allow-dirty", "--inspect-remote", "--out", reviewed)[0]["result"]
    (project.parent / "lost-response").touch()
    for _ in range(2):
        error = cli("deploy", "--plan", reviewed, "--approve-plan", plan["id"], "--state-dir", receipts, expected=7)[0]["error"]
        assert error["code"] == "uncertain" and error["mutation_possible"]
    writes = project.parent / "railway-resource.json"
    assert json.loads(writes.read_text())["count"] == 1
    for _ in range(2):
        assert cli("status", "--deployment", plan["id"], "--state-dir", receipts)[0]["result"]["phase"] == "uncertain"
        assert "synthetic service log" in json.dumps(cli("logs", "--deployment", plan["id"], "--state-dir", receipts)[0])
    evidence = cli("resume", "--deployment", plan["id"], "--state-dir", receipts)[0]["result"]
    assert evidence["state"] == "reconciliation_required" and evidence["plan"] is None
    result = cli("resume", "--deployment", plan["id"], "--state-dir", receipts,
                 "--resolve-with-observation", evidence["observation_id"], "--outcome", "operator-confirmed-completed")[0]["result"]
    assert result["state"] == "operator_resolved" and not result["mutation_performed"] and result["plan"] is None
    assert json.loads(writes.read_text())["count"] == 1
