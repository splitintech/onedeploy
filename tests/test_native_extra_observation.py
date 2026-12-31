import json
import pytest

from onedeploy.autodeploy import native_extra as native
from onedeploy.autodeploy.expansion import qualification
from onedeploy.autodeploy.native_observation import _ObservationError


DIGEST = "sha256:" + "a" * 64
IMAGE = "registry.example/sample/app@" + DIGEST
SHA = "b" * 40


@pytest.fixture
def responses(monkeypatch):
    routes, requests = {}, []

    def get(url, token, **params):
        assert token == "fixture"
        requests.append((url, params))
        return routes[url]

    monkeypatch.setattr(native, "_get", get)
    for credential, _, _ in native.OBSERVERS.values():
        monkeypatch.setenv(credential, "fixture")
    return routes, requests


def observe(provider, target):
    report = qualification(provider, values=[f"{key}={value}" for key, value in target.items()], observe=True)
    assert not report["mutation_performed"]
    return report["observation"]


def test_fly_limits_observation_to_the_selected_organisation_region_and_image(responses):
    routes, calls = responses
    url = "https://api.machines.dev/v1/apps/sample"
    target = dict(app="sample", organization="org", image=IMAGE, region="iad")
    routes[url] = {"name": "sample", "organization": {"slug": "org"}}
    machine = {
        "id": "m1",
        "region": "iad",
        "state": "started",
        "image_ref": {"registry": "registry.example", "repository": "sample/app", "digest": DIGEST},
        "config": {"env": {"private": "private-marker"}},
    }
    routes[url + "/machines"] = [machine, {**machine, "id": "m2", "image_ref": {}}]
    result = observe("fly", target)
    assert calls[-1][1] == {"region": "iad"}
    assert result["deployments"] == [{"deployment_id": "m1", "provider_state": "started"}]
    assert "private-marker" not in json.dumps(result)
    target["organization"] = "other"
    with pytest.raises(_ObservationError, match="target_mismatch"):
        native._fly(target, "fixture")
    assert calls[-1][0] == url


def test_cloud_run_keeps_serving_revision_traffic_and_health_distinct(responses):
    routes, _ = responses
    service = "projects/p/locations/us-central1/services/web"
    api = "https://run.googleapis.com/v2/"
    revision = service + "/revisions/web-12"
    target = dict(project="p", region="us-central1", service="web", image=IMAGE)
    routes[api + service] = {
        "name": service,
        "latestReadyRevision": revision,
        "terminalCondition": {"state": "CONDITION_SUCCEEDED"},
        "trafficStatuses": [{"revision": "web-11", "percent": 80}, {"revision": "web-12", "percent": 20}],
    }
    routes[api + revision] = {
        "name": revision,
        "containers": [
            {"image": IMAGE, "ports": [{"containerPort": 8080}]},
            {"image": "sidecar", "env": [{"value": "private-marker"}]},
        ],
    }
    result = observe("cloud_run", target)
    assert result["deployments"] == [
        {"deployment_id": "web-12", "provider_state": "CONDITION_SUCCEEDED", "traffic_percent": 20}
    ]
    assert result["application_health"] == "unverified"
    assert "private-marker" not in json.dumps(result)
    routes[api + revision]["containers"].reverse()
    routes[api + revision]["containers"][0]["image"] = IMAGE
    routes[api + revision]["containers"][1]["image"] = "different"
    assert native._cloud_run(target, "fixture")["deployments"] == []


def test_cloud_run_reconciliation_waits_and_checks_revision_parent(responses):
    routes, calls = responses
    resource = "projects/p/locations/r/services/s"
    url = "https://run.googleapis.com/v2/" + resource
    target = dict(project="p", region="r", service="s", image=IMAGE)
    routes[url] = {"name": resource, "reconciling": True, "latestReadyRevision": "s-2"}
    assert native._cloud_run(target, "fixture")["reconciliation"] == "pending"
    assert len(calls) == 1
    routes[url].update(reconciling=False, latestReadyRevision="projects/another/revisions/private")
    with pytest.raises(_ObservationError, match="response_unverified"):
        native._cloud_run(target, "fixture")
    assert len(calls) == 2


def test_heroku_observes_exact_pipeline_release_slug_and_process(responses):
    routes, calls = responses
    path = "https://api.heroku.com/apps/sample"
    target = dict(
        account="team", app="sample", pipeline="p1", release="v12", process_type="web", revision=SHA
    )
    routes[path] = {"id": "app-id", "name": "sample", "team": {"id": "team"}}
    routes[path + "/pipeline-couplings"] = {"app": {"id": "app-id"}, "pipeline": {"id": "p1"}}
    routes[path + "/releases/12"] = {
        "id": "r12",
        "version": 12,
        "app": {"id": "app-id"},
        "status": "succeeded",
        "artifacts": [{"type": "slug", "id": "slug-id"}],
    }
    routes[path + "/slugs/slug-id"] = {
        "id": "slug-id",
        "commit": SHA,
        "process_types": {"web": "private command"},
    }
    result = observe("heroku", target)
    assert result["deployments"] == [{"deployment_id": "r12", "provider_state": "succeeded"}]
    assert result["release_version"] == 12 and "private command" not in json.dumps(result)
    assert all(opts["headers"]["Accept"] == "application/vnd.heroku+json; version=3" for _, opts in calls)
    assert native._heroku({**target, "process_type": "worker"}, "fixture")["deployments"] == []
    assert native._heroku({**target, "revision": "c" * 40}, "fixture")["deployments"] == []
    routes[path + "/releases/12"].update(artifacts=[])
    assert native._heroku(target, "fixture")["source_binding"] == "release_source_unverified"
    with pytest.raises(_ObservationError, match="target_mismatch"):
        native._heroku({**target, "pipeline": "other"}, "fixture")
    assert calls[-1][0] == path + "/pipeline-couplings"
