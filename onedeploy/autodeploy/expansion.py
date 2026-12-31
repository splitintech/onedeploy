"""Non-executable planning and non-mutating observations for expansion providers."""
from dataclasses import dataclass
from pathlib import Path
import re

from onedeploy import core
from onedeploy.errors import OnedeployError
from .capabilities import provider_capabilities


@dataclass(frozen=True)
class Qualification:
    owner: str
    inputs: tuple[str, ...]
    files: tuple[str, ...]
    review: tuple[str, ...]
    proof: str


QUALIFICATIONS = {
    "fly": Qualification(
        "Fly service operator", ("organization", "app", "region", "image"), ("fly.toml", "Dockerfile"),
        ("Separate app provisioning from ordinary updates.", "Review machine sizing and any volume or database separately."),
        "Match a healthy disposable machine to the image digest, restore a prior revision and account for its volumes."),
    "vercel": Qualification(
        "Vercel team project operator", ("account", "project", "repository", "branch", "revision", "environment"),
        ("vercel.json", ".vercel/project.json", "package.json"),
        ("Observe the linked project and existing Git delivery.", "Treat preview builds, production promotion and aliases separately."),
        "Match a Git preview to the exact commit, probe its HTTP response and qualify rollback using a test alias."),
    "replicate": Qualification(
        "Replicate model publisher", ("owner", "model", "model_version", "visibility"), ("cog.yaml",),
        ("Review the Cog input/output schema and model license.", "Separate version publication, dedicated capacity and prediction billing."),
        "Run an approved synthetic prediction against the exact published version and record cost and retirement."),
    "skypilot": Qualification(
        "SkyPilot compute operator", ("cloud", "region", "cluster", "task_file", "revision", "max_runtime_minutes"),
        ("sky.yaml", "task.yaml"),
        ("Review resource limits and exact cluster ownership.", "Keep serving and batch jobs separate."),
        "Record the task result, cluster and job IDs, and confirmed teardown on the approved cloud."),
    "defang": Qualification(
        "Defang stack operator", ("account", "stack", "location", "compose_file", "revision"),
        ("compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml"),
        ("Choose Playground or an explicitly scoped user cloud.", "Review resources and role changes alongside the Compose project."),
        "Observe the selected test stack and service endpoint, then verify update, removal and resource accounting."),
    "render": Qualification(
        "Render service operator", ("account", "service", "repository", "branch", "revision"),
        ("render.yaml", "Dockerfile"),
        ("Observe Git delivery on the exact service before designing any trigger.", "Treat creation as a separate workflow."),
        "Correlate one deployment with the approved Git revision, probe it and recover a prior revision."),
    "heroku": Qualification(
        "Heroku app operator", ("account", "app", "pipeline", "process_type", "release", "revision"),
        ("heroku.yml", "Procfile", "Dockerfile"),
        ("Observe native Git delivery when configured.", "Journal container push and application release as distinct steps."),
        "Bind the running release, reconcile interruption between push and release and prove recovery."),
    "serverless_aws": Qualification(
        "AWS stack operator", ("account", "region", "stage", "stack", "revision"), ("serverless.yml", "serverless.yaml"),
        ("Review generated stack changes, IAM roles, event sources and secret references.", "Separate persistent storage and deletion policies."),
        "Verify an authorized synthetic invocation on the exact stack, rollback and retained-resource accounting."),
    "cloud_run": Qualification(
        "Google Cloud Run service operator", ("project", "region", "service", "image"),
        ("service.yaml", "cloudbuild.yaml", "Dockerfile"),
        ("Observe the existing build trigger before proposing another.", "Review service identity, ingress policy and traffic changes."),
        "Match a preview revision to the immutable image, serve a probe and restore previous traffic."),
    "aether": Qualification(
        "Product owner", (), (), (),
        "Identify the vendor and product generation, select a workload and official noninteractive interface, and verify a read-only identity probe."),
    "e2b": Qualification(
        "E2B sandbox operator", ("owner", "template_version", "timeout_seconds", "job_entrypoint"), ("e2b.toml", "e2b.Dockerfile"),
        ("Scope template and output contract to a bounded job.", "Define timeout, ownership and lost-response reconciliation."),
        "Record the expected sandbox job output and confirmed termination after a bounded lifecycle."),
    "coder": Qualification(
        "Coder workspace operator", ("organization", "template_version", "workspace"), ("main.tf",),
        ("Review workspace parameters and persistent volume effects in a workspace lifecycle.",),
        "Plan, inspect and retire a disposable workspace on the explicitly selected template version."),
    "devpod": Qualification(
        "DevPod workspace operator", ("repository", "revision", "backend", "context"),
        (".devcontainer/devcontainer.json", "devcontainer.json"),
        ("Review devcontainer hooks and explicit credential forwarding.", "Account for persistent state on the selected backend."),
        "Start the exact repository revision, verify the selected backend and confirm workspace cleanup."),
    "gitpod_ona": Qualification(
        "Product owner and workspace operator", (), (), (),
        "Choose the Ona or legacy product generation and verify its official interface, identity, quota and disposable workspace lifecycle."),
    "cloudflare": Qualification(
        "Cloudflare account operator", ("account", "environment", "workflow", "compatibility_date", "repository", "branch", "revision"),
        ("wrangler.toml", "wrangler.json", "wrangler.jsonc"),
        ("Scope Workers separately from Pages.", "Observe native build and route state, and review declared resources before approving routing changes."),
        "Verify a preview response and restore the prior worker or route without a duplicate build."),
    "deno": Qualification(
        "Deno Deploy product owner", (), (), (),
        "Pin the current platform and CLI/API contract, verify preview invocation and keep Classic migration outside the new adapter."),
    "koyeb": Qualification(
        "Koyeb service operator", ("organization", "app", "service", "region", "source_kind"),
        ("koyeb.yaml", "Dockerfile"),
        ("Check routing and sizing on the selected service.", "Separate initial creation from immutable revision updates."),
        "Correlate deployed revision and readiness, demonstrate rollback where supported and confirm disposable compute removal."),
}


ATOM = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,126}")
PATH = re.compile(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*")
BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)*")
SHA = re.compile(r"[a-f0-9]{40}")
IMAGE = re.compile(r"[a-z0-9][a-z0-9._:/-]*@sha256:[a-f0-9]{64}")
CHOICES = {
    "visibility": {"private", "public"}, "environment": {"preview", "production"},
    "source_kind": {"git", "image"}, "workflow": {"workers", "pages"},
    "location": {"playground", "user-cloud"},
}
PATH_FIELDS = {"task_file", "compose_file", "job_entrypoint"}


def _valid_input(provider, key, value):
    if not isinstance(value, str) or len(value) > 255:
        return False
    if key in CHOICES:
        return value in CHOICES[key]
    if key == "repository":
        return re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", value) is not None and not any(
            name in {".", ".."} for name in value.split("/")
        )
    if key == "branch":
        return BRANCH.fullmatch(value) is not None and ".." not in value
    if key == "revision":
        return SHA.fullmatch(value) is not None
    if key == "model_version":
        return re.fullmatch(r"[a-f0-9]{64}", value) is not None
    if key == "release":
        return re.fullmatch(r"v[1-9][0-9]{0,9}", value) is not None
    if key == "image":
        return IMAGE.fullmatch(value) is not None
    if key in PATH_FIELDS:
        return PATH.fullmatch(value) is not None and not any(name in {".", ".."} for name in value.split("/"))
    if key == "compatibility_date":
        from datetime import date
        try:
            return date.fromisoformat(value).isoformat() == value
        except ValueError:
            return False
    if key in {"max_runtime_minutes", "timeout_seconds"}:
        return value.isascii() and value.isdecimal() and 1 <= int(value) <= (3600 if key == "timeout_seconds" else 1440)
    return ATOM.fullmatch(value) is not None


def _local_evidence(path, files, target):
    if path is None:
        return {"state": "not_requested"}
    root = core._no_symlink(path)
    if not root.is_dir():
        raise OnedeployError("invalid_config", "Expansion discovery requires an existing project directory.")
    def present(name):
        candidate = root / name
        return not any(parent.is_symlink() for parent in (candidate, *candidate.parents)) and candidate.is_file()

    signals = [name for name in files if present(name)]
    selected_files = {key: present(target[key]) for key in sorted(PATH_FIELDS & set(target))}
    commit = core._git(root, ["rev-parse", "--verify", "HEAD"], check=False)
    revision = commit.stdout.decode("ascii", "replace").strip()
    return {"state": "inspected", "signals": signals, "selected_files": selected_files,
            "head_revision": revision if commit.returncode == 0 and SHA.fullmatch(revision) else None}


def qualification(provider, *, path=None, values=(), observe=False):
    """Return a per-workload worksheet and optional account-scoped GET evidence."""
    capability = provider_capabilities(provider)
    contract = QUALIFICATIONS.get(provider)
    if contract is None:
        raise OnedeployError("unsupported_capability", "Use the existing general adapter or AutoDeploy interface for this provider.")
    required = set(contract.inputs)
    allowed = required | {"koyeb": {"repository", "branch", "revision", "image"},
                          "cloudflare": {"worker_tag"}}.get(provider, set())
    target = {}
    for value in values:
        key, separator, field = value.partition("=")
        if not separator or key in target or key not in allowed or not _valid_input(provider, key, field):
            raise OnedeployError("invalid_config", "Use each documented target field once with a valid, nonsecret value.")
        target[key] = field
    if provider == "koyeb":
        variants = {"git": {"repository", "branch", "revision"}, "image": {"image"}}
        kind = target.get("source_kind")
        if kind:
            required.update(variants[kind])
            if set(target) - required:
                raise OnedeployError("invalid_config", "Choose either an exact Git revision or an image digest for Koyeb.")
    if provider == "cloudflare" and target.get("workflow") == "workers":
        required.add("worker_tag")
    result = {
        "schema_version": 1, "provider": provider, "strategy": capability["strategy"], "workloads": capability["workloads"],
        "owner": contract.owner, "required_fields": sorted(required), "target": target,
        "missing_fields": sorted(required - set(target)), "review": list(contract.review), "qualification_gate": contract.proof,
        "execution_authorized": False, "mutation_performed": False, "live_qualified": False,
        "observation": {"state": "not_requested"},
        "next_actions": [contract.proof],
    }
    if capability["hold"]:
        result.update(status="held", hold=capability["hold"])
        return result
    result["local"] = _local_evidence(path, contract.files, target)
    result["status"] = ("workspace_lifecycle_only" if capability["strategy"] == "not_service_deployment"
                        else "input_required" if result["missing_fields"] else "qualification_required")
    revision = result["local"].get("head_revision")
    if revision and "revision" in target and revision != target["revision"]:
        result["local"]["state"] = "revision_mismatch"
    if observe:
        from .native_observation import observe_native
        result["observation"] = observe_native(provider, target, result["missing_fields"])
    return result
