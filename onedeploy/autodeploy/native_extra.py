"""Scoped, read-only observations of already provisioned services."""

import re
from .expansion import ATOM
from .native_observation import HISTORY_LIMIT, _ObservationError, _get, _object, _receipt


def _observed(binding, deployments, **details):
    return {
        "state": "observed",
        "source_binding": binding,
        "deployments": deployments,
        "native_trigger": "unverified",
        "application_health": "unverified",
        **details,
    }


def _name(value):
    if not isinstance(value, str) or not ATOM.fullmatch(value):
        raise _ObservationError("response_unverified")
    return value


def _fly(target, token):
    path = "https://api.machines.dev/v1/apps/" + target["app"]
    app = _object(_get(path, token))
    if (
        app.get("name") != target["app"]
        or _object(app.get("organization")).get("slug") != target["organization"]
    ):
        raise _ObservationError("target_mismatch")
    machines = _get(path + "/machines", token, region=target["region"])
    if not isinstance(machines, list):
        raise _ObservationError("response_unverified")
    states = {
        "created",
        "starting",
        "started",
        "stopping",
        "stopped",
        "suspending",
        "suspended",
        "replacing",
        "destroying",
        "destroyed",
    }
    matches = []
    for entry in machines:
        machine = _object(entry)
        if machine.get("region") != target["region"]:
            raise _ObservationError("target_mismatch")
        ref = _object(machine.get("image_ref") or {})
        name = f"{ref.get('registry')}/{ref.get('repository')}"
        digest = ref.get("digest")
        references = (
            {f"{name}@{digest}", f"{name}:{ref.get('tag')}@{digest}"}
            if ref.get("tag")
            else {f"{name}@{digest}"}
        )
        if target["image"] in references:
            matches.append(_receipt(machine.get("id"), machine.get("state"), states))
    return _observed("machine_image_digest", matches[:HISTORY_LIMIT], truncated=len(matches) > HISTORY_LIMIT)


def _cloud_run(target, token):
    resource = f"projects/{target['project']}/locations/{target['region']}/services/{target['service']}"
    api = "https://run.googleapis.com/v2/"
    service = _object(_get(api + resource, token))
    if service.get("name") != resource:
        raise _ObservationError("target_mismatch")
    if service.get("reconciling") is True or not service.get("latestReadyRevision"):
        return _observed("latest_ready_revision_image", [], reconciliation="pending")
    prefix = resource + "/revisions/"
    revision = (
        _name(service["latestReadyRevision"].removeprefix(prefix))
        if isinstance(service["latestReadyRevision"], str)
        else None
    )
    if not revision:
        raise _ObservationError("response_unverified")
    full_name = prefix + revision
    record = _object(_get(api + full_name, token))
    if record.get("name") != full_name:
        raise _ObservationError("target_mismatch")
    containers = record.get("containers")
    if not isinstance(containers, list) or not containers:
        raise _ObservationError("response_unverified")
    containers = [_object(item) for item in containers]
    ingress = containers if len(containers) == 1 else [item for item in containers if item.get("ports")]
    if len(ingress) != 1:
        return _observed("ingress_container_unverified", [])
    if ingress[0].get("image") != target["image"]:
        return _observed("latest_ready_revision_image", [])
    state = _object(service.get("terminalCondition") or {}).get("state")
    receipt = _receipt(
        revision,
        state,
        {"CONDITION_SUCCEEDED", "CONDITION_FAILED", "CONDITION_PENDING", "CONDITION_RECONCILING"},
    )
    # Traffic can still point at an older revision. Read the observed split separately.
    traffic = service.get("trafficStatuses")
    if isinstance(traffic, list) and traffic:
        percentages = [
            _object(t).get("percent", 0)
            for t in traffic
            if _object(t).get("revision") in (revision, full_name)
        ]
        if all(type(p) is int and 0 <= p <= 100 for p in percentages) and sum(percentages) <= 100:
            receipt["traffic_percent"] = sum(percentages)
    return _observed("latest_ready_revision_image", [receipt])


def _heroku(target, token):
    release_version = re.fullmatch(r"v([1-9][0-9]{0,8})", target["release"])
    if not release_version:
        raise _ObservationError("target_mismatch")
    app_url = "https://api.heroku.com/apps/" + target["app"]
    headers = {"Accept": "application/vnd.heroku+json; version=3"}
    app = _object(_get(app_url, token, headers=headers))
    app_id = _name(app.get("id"))
    owner_ids = {_object(app.get(field) or {}).get("id") for field in ("owner", "team")}
    if target["app"] not in (app.get("name"), app_id) or target["account"] not in owner_ids:
        raise _ObservationError("target_mismatch")
    coupling = _object(_get(app_url + "/pipeline-couplings", token, headers=headers))
    if (
        _object(coupling.get("app")).get("id") != app_id
        or _object(coupling.get("pipeline")).get("id") != target["pipeline"]
    ):
        raise _ObservationError("target_mismatch")
    version = release_version.group(1)
    release = _object(_get(app_url + "/releases/" + version, token, headers=headers))
    if (
        _object(release.get("app")).get("id") != app_id
        or type(release.get("version")) is not int
        or release["version"] != int(version)
    ):
        raise _ObservationError("target_mismatch")
    slug = release.get("slug")
    if not slug:
        artifacts = release.get("artifacts") or []
        if not isinstance(artifacts, list):
            raise _ObservationError("response_unverified")
        slugs = [item for item in map(_object, artifacts) if item.get("type") == "slug"]
        if len(slugs) != 1:
            return _observed("release_source_unverified", [])
        slug = slugs[0]
    slug_id = _name(_object(slug).get("id"))
    slug_record = _object(_get(app_url + "/slugs/" + slug_id, token, headers=headers))
    if slug_record.get("id") != slug_id:
        raise _ObservationError("target_mismatch")
    process_types = _object(slug_record.get("process_types") or {})
    if slug_record.get("commit") != target["revision"] or target["process_type"] not in process_types:
        return _observed("release_slug_commit", [])
    receipt = _receipt(release.get("id"), release.get("status"), {"succeeded", "pending", "failed"})
    return _observed("release_slug_commit", [receipt], release_version=int(version))


OBSERVERS = {
    "cloud_run": ("GOOGLE_OAUTH_ACCESS_TOKEN", "Cloud Run Admin v2", _cloud_run),
    "heroku": ("HEROKU_API_KEY", "Platform API v3", _heroku),
    "fly": ("FLY_API_TOKEN", "Machines API v1", _fly),
}
