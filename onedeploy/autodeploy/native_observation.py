"""Read existing native Git settings; never creates hooks or starts a deploy."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .expansion import ATOM


MAX_RESPONSE = 1024 * 1024
HISTORY_LIMIT = 10


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class _ObservationError(Exception):
    pass


def _get(url, token, *, headers=None, **params):
    if params:
        url += "?" + urlencode(params)
    request = Request(url, headers={"Accept": "application/json", **(headers or {}), "Authorization": "Bearer " + token}, method="GET")
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=10) as response:
            value = response.read(MAX_RESPONSE + 1)
        if len(value) > MAX_RESPONSE:
            raise _ObservationError("response_unverified")
        return json.loads(value)
    except HTTPError as error:
        state = {401: "authentication_failed", 403: "permission_denied", 404: "target_unverified",
                 429: "rate_limited"}.get(error.code, "provider_unavailable")
        error.close()
        raise _ObservationError(state) from None
    except (URLError, OSError):
        raise _ObservationError("provider_unavailable") from None
    except (ValueError, RecursionError):
        raise _ObservationError("response_unverified") from None


def _object(value):
    if not isinstance(value, dict):
        raise _ObservationError("response_unverified")
    return value


def _array(value):
    if not isinstance(value, list) or len(value) > HISTORY_LIMIT:
        raise _ObservationError("response_unverified")
    return value


def _receipt(identifier, state, states):
    if isinstance(identifier, str) and ATOM.fullmatch(identifier):
        return {"deployment_id": identifier, "provider_state": state if isinstance(state, str) and state in states else "unverified"}
    raise _ObservationError("response_unverified")


def _vercel(target, token):
    base = "https://api.vercel.com"
    account, project = target["account"], target["project"]
    selected = _object(_get(f"{base}/v9/projects/{project}", token, teamId=account))
    if (selected.get("id"), selected.get("accountId")) != (project, account):
        raise _ObservationError("target_mismatch")
    link = selected.get("link")
    if link is None:
        return {"state": "unverified", "git_link": "unverified"}
    link = _object(link)
    repository = target["repository"].lower()
    if link.get("type") != "github" or f"{link.get('org')}/{link.get('repo')}".lower() != repository:
        raise _ObservationError("repository_mismatch")
    expected_is_production = target["environment"] == "production"
    production_branch = link.get("productionBranch")
    if not isinstance(production_branch, str) or not production_branch:
        raise _ObservationError("response_unverified")
    if (production_branch == target["branch"]) != expected_is_production:
        raise _ObservationError("environment_mismatch")
    results = _object(_get(f"{base}/v7/deployments", token, teamId=account, projectId=project,
                           branch=target["branch"], sha=target["revision"], limit=HISTORY_LIMIT))
    matches = []
    for raw_record in _array(results.get("deployments")):
        record = _object(raw_record)
        if (record.get("ownerId"), record.get("projectId")) != (account, project):
            raise _ObservationError("target_mismatch")
        if record.get("target") not in {None, "production", "preview"}:
            continue
        if (record.get("target") == "production") != expected_is_production:
            continue
        git_source = _object(record.get("gitSource") or {})
        meta = _object(record.get("meta") or {})
        if (git_source.get("sha", meta.get("githubCommitSha")), git_source.get("ref", meta.get("githubCommitRef"))) != (
            target["revision"], target["branch"]
        ):
            continue
        # A Git link and matching revision do not prove the trigger that created it.
        matches.append(_receipt(record.get("uid"), record.get("readyState"), {"BUILDING", "READY", "ERROR", "QUEUED", "CANCELED", "INITIALIZING"}))
    return {"state": "observed", "git_link": "linked", "native_trigger": "unverified",
            "approval_or_ci_gates": "unverified", "deployments": matches}


def _render(target, token):
    endpoint = f"https://api.render.com/v1/services/{target['service']}"
    service = _object(_get(endpoint, token))
    if (service.get("id"), service.get("ownerId")) != (target["service"], target["account"]):
        raise _ObservationError("target_mismatch")
    repo = service.get("repo")
    expected = "https://github.com/" + target["repository"].lower()
    if not isinstance(repo, str) or repo.removesuffix(".git").lower() != expected:
        raise _ObservationError("repository_mismatch")
    if service.get("branch") != target["branch"]:
        raise _ObservationError("branch_mismatch")
    trigger = service.get("autoDeployTrigger")
    if trigger not in {"commit", "checksPass", "off"}:
        trigger = {"yes": "commit", "no": "off"}.get(service.get("autoDeploy"), "unverified")
    matches = []
    for item in _array(_get(f"{endpoint}/deploys", token, limit=HISTORY_LIMIT)):
        record = _object(_object(item).get("deploy"))
        commit = _object(record.get("commit") or {})
        if commit.get("id") == target["revision"]:
            matches.append(_receipt(record.get("id"), record.get("status"), {"created", "build_in_progress",
                "update_in_progress", "live", "deactivated", "build_failed", "update_failed", "canceled", "pre_deploy_in_progress", "pre_deploy_failed"}))
    return {"state": "observed", "git_link": "linked", "native_trigger": trigger,
            "approval_or_ci_gates": "unverified", "deployments": matches}


def _cloudflare(target, token):
    endpoint = (f"https://api.cloudflare.com/client/v4/accounts/{target['account']}"
                f"/builds/workers/{target['worker_tag']}")
    config = _object(_object(_get(endpoint, token)).get("result"))
    repo = _object(config.get("git_repository"))
    if repo.get("provider_type") != "github" or f"{repo.get('provider_account_name')}/{repo.get('repo_name')}".lower() != target["repository"].lower():
        raise _ObservationError("repository_mismatch")
    if not isinstance(repo.get("branch"), str) or not repo["branch"]:
        raise _ObservationError("response_unverified")
    production = target["environment"] == "production"
    if (target["branch"] == repo["branch"]) != production:
        raise _ObservationError("environment_mismatch")
    if not production and config.get("previews_enabled") is not True:
        raise _ObservationError("preview_unverified")
    history = _object(_get(f"{endpoint}/builds", token)).get("result")
    if not isinstance(history, list):
        raise _ObservationError("response_unverified")
    builds = []
    for item in history[:HISTORY_LIMIT]:
        item = _object(item)
        metadata = _object(item.get("build_trigger_metadata") or {})
        if (metadata.get("branch"), metadata.get("commit_hash")) == (target["branch"], target["revision"]):
            receipt = _receipt(item.get("build_uuid"), item.get("build_outcome"), {"success", "failure", "cancelled", "skipped"})
            builds.append({"build_id": receipt["deployment_id"], "provider_state": receipt["provider_state"]})
    return {"state": "observed", "git_link": "linked", "native_trigger": "unverified",
            "approval_or_ci_gates": "unverified", "builds": builds}


def _replicate(target, token):
    path = f"https://api.replicate.com/v1/models/{target['owner']}/{target['model']}"
    model = _object(_get(path, token))
    if (model.get("owner"), model.get("name")) != (target["owner"], target["model"]):
        raise _ObservationError("target_mismatch")
    if model.get("visibility") != target["visibility"]:
        raise _ObservationError("visibility_mismatch")
    record = _object(_get(f"{path}/versions/{target['model_version']}", token))
    if record.get("id") != target["model_version"]:
        raise _ObservationError("source_mismatch")
    schema = _object(record.get("openapi_schema") or {})
    components = _object(schema.get("components") or {})
    schemas = _object(components.get("schemas") or {})
    return {"state": "observed", "model_version": target["model_version"], "visibility": target["visibility"],
            "input_schema": "present" if isinstance(schemas.get("Input"), dict) and schemas["Input"] else "unverified",
            "output_schema": "present" if isinstance(schemas.get("Output"), dict) and schemas["Output"] else "unverified",
            "inference": "unverified"}


OBSERVERS = {
    "vercel": ("VERCEL_TOKEN", "projects/v9+deployments/v7", _vercel),
    "render": ("RENDER_API_KEY", "services/v1", _render),
    "cloudflare": ("CLOUDFLARE_API_TOKEN", "workers-builds/v4", _cloudflare),
    "replicate": ("REPLICATE_API_TOKEN", "models+versions/v1", _replicate),
}


def observe_native(provider, target, missing):
    if provider in {"cloud_run", "heroku", "fly"}:
        from .native_extra import OBSERVERS as extra_observers
        probe = extra_observers[provider]
    else:
        probe = OBSERVERS.get(provider)
    if probe is None or (provider == "cloudflare" and target.get("workflow") == "pages"):
        base = {"install_additional_trigger": False, "transport": None}
        return {**base, "state": "transport_unqualified"}
    credential, transport, observe = probe
    base = {"install_additional_trigger": False, "transport": transport}
    if missing:
        return {**base, "state": "input_required"}
    token = os.environ.get(credential, "")
    token_body = token.removeprefix("FlyV1 ") if provider == "fly" else token
    if not token_body or not token_body.isascii() or not all(33 <= ord(char) <= 126 for char in token_body):
        return {**base, "state": "authentication_required", "credential_environment": credential}
    try:
        return {**base, **observe(target, token),
                **({"revision": target["revision"]} if "revision" in target else {}), "history_limit": HISTORY_LIMIT}
    except (_ObservationError, TypeError) as error:
        return {**base, "state": str(error) if isinstance(error, _ObservationError) else "response_unverified"}
