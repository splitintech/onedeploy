# onedeploy implementation and acceptance plan

30 December 2026 · Proposed work · [Functional readiness audit](https://github.com/splitintech/onedeploy/blob/75e3035cbc8014997c14da559c33afe36188a9e1/docs/audits/2026-12-30-functional-readiness.md) · [Planning baseline](https://github.com/splitintech/onedeploy/commit/75e3035cbc8014997c14da559c33afe36188a9e1).

The execution record below follows the original seven gates, including the stages that still require an operator and an isolated account.

**Starting point.** Three general provider adapters are implemented. Agent CLI verified. Account-backed deployment across all three remains unqualified.

**Accountable roles.** Core CLI maintainer for the shared contract, one maintainer per provider transport, and a deployment operator for each real qualification account.

**Prepare before starting.** Prepare clean Docker HTTP, Python ASGI and worker/model fixtures, an MCP-only client if that integration is desired, three isolated provider targets, and agreed resource limits for any cloud trials.

## Remaining audit items

| Audited workflow | Open work recorded in the audit | Steps |
| --- | --- | --- |
| Agent connection | Provide the checkout, local CLI, provider authentication and a trusted approval path. An MCP-only client needs a host-provided integration. | 1, 2, 7 |
| Common commands | Parse the result status and inspect eligible workload profiles. A successful discovery command does not mean the project is deployable. | 1, 3, 4 |
| Execution and recovery | An authorised account, exact target, approval, deployed revision, runtime health probe and cleanup receipt per vendor are still needed for a cross-vendor acceptance claim. | 3, 4, 5 |
| AutoDeploy | A registry strategy, an importer or a vendor's native Git integration does not supply a OneDeploy backend adapter. | 5, 6, 7 |

The public version queries returned [onedeploy@0.2.0a1](https://pypi.org/pypi/onedeploy/0.2.0a1/json) (HTTP 404). The release steps below use those results as the starting point.

## Implementation sequence

### 1. Freeze what the common commands guarantee

Define the expected JSON transcripts for discover, resolve, inspect, config validate, plan, deploy, status, logs and recovery. Reproduce the common Dockerfile result on all three providers. Include unsupported profiles, missing answers, account/target mismatch and a stale plan ID.

**Acceptance.** The same shell command and schema work for all three. A machine can distinguish input_required, unsupported_capability, planned, approved, executed and healthy.

### 2. Qualify the agent installation and approval handoff

Build a wheel and sdist and install the CLI on a clean supported Python version. Have a real shell-capable agent discover and resolve a fixture, collect typed answers, inspect the plan and present the exact target and plan ID for separate approval. Exercise rejection and expired plans. Publish the alpha version or document source-only setup until the public package exists.

**Acceptance.** A new agent host can complete a preview without vendor credentials, and an inspected plan requires the correct approval before execution. The stated public install method works from a fresh environment.

### 3. Close the three general adapters independently

Run the existing-adapter matrix below. Use the same workload where the profiles overlap and separate fixtures for provider-specific profiles. Verify installed transport version, account and target, bound source, remote inspection, application readiness, credential-dependent checks and deployment receipts.

**Acceptance.** For each supported provider/profile, evidence links one plan ID to the actual deployed revision, application response and cleanup. Unsupported combinations have a precise machine-readable outcome.

### 4. Exercise recovery where execution can be ambiguous

Interrupt the CLI after a provider accepts a deployment, repeat status/log retrieval, reconcile the exact resource, then produce a separately reviewed recovery or rollback plan. Revoke an expired credential and test a failed health check. Compare provider-specific storage, secrets and log limits.

**Acceptance.** No uncertain write is automatically duplicated. The operator can find the affected revision, recover the last known-good workload and account for resources and charges.

### 5. Qualify the Daytona GPU AutoDeploy preview

Separate the controller/lease path from ordinary sandbox deployment. Select a permitted region/GPU, immutable model volume and spending limit. Run cold and warm jobs, failover while work is leased, drain a candidate, roll back, scale to zero and check remaining storage charges.

**Acceptance.** The account shows the expected GPU/model output, endpoint identity, latency, fenced job completion, resource deletion and reconciled cost. Readiness claims identify the exact runtime and scope.

### 6. Implement registry expansion by strategy

Execute the 17 individually scoped entries below. Start with providers whose native Git operation can be observed and whose revision identity can be reconciled. Implement new adapters only where there is a supported workload and no suitable existing integration. Pin each official transport and run its own contract, sandbox and recovery gates before making it executable.

**Acceptance.** Each registry row names a strategy, supported workload, evidence and owner. A held or workspace-only row returns an accurate blocked or distinct-workflow result.

### 7. Decide MCP-only access and release supported interfaces

Shell-backed agents can already use the JSON CLI. If supporting MCP-only clients is an approved product goal, implement a thin adapter over the same schemas for discovery, planning and status. Route mutations through the same separate plan approval and result ledger. Test one actual MCP client. Otherwise document the shell-host requirement and retain that decision in the capability table.

**Acceptance.** Published installation and agent setup instructions reproduce the shipped path. MCP is advertised only if a real client completes that path with the same authorization and recovery guarantees.

## Qualification of the three existing general adapters

Use one small ASGI fixture as the common workload where all three qualify, then exercise every additional supported profile. Run the same receipt contract for preview, reviewed apply, application-level readback, recovery and cleanup. Capture the implementation’s provider-specific differences as expected results.

| Adapter | Workloads and transport to exercise | Proof before promotion |
| --- | --- | --- |
| Railway | `docker-http`, `asgi` and `worker` through Railway CLI. Bind project, environment and service. Separate existing volume/resource attachment from new resource creation. | Match the deployment to the reviewed source and exact service. Observe an HTTP response or worker completion as appropriate, recover a prior revision, and reconcile resources and charges. |
| Daytona | `docker-http`, `asgi` and `model` with the supported CLI and explicit SDK paths. Verify snapshot/image identity, permissioned environment injection, ingress, volume lifecycle and each transport’s log/probe limitations. | Record sandbox, process, application/model response and mount behavior, then exercise lost responses and confirm cleanup. The GPU AutoDeploy trial has its own step 5 gate. |
| Modal | `asgi` through a supported Python entry point, selected profile and workspace. Confirm source trust, authentication, named endpoint and real application response. | Bind a deployment/revision receipt to the actual ASGI result. Verify that a Docker-only project fails before mutation, and that rollback/redeploy targets the intended workspace. |

## Delivery decisions for all 17 additional registry entries

Process each row in order within its own workstream. First qualify the provider identity, pinned transport and least-privilege target. Then implement read-only discovery and an explicit plan before exposing an approved mutation. Add fixture conformance, one authorised live trial for the claimed workload, failure/reconciliation and cleanup. Keep the registry entry planned or held until its proof exists. Native Git delegation requires observation of the existing integration and prevention of duplicate triggers. The [expansion design](https://github.com/splitintech/onedeploy/blob/343e63bad61ea890670ef18ce15846ab9dc7fd82/docs/PROVIDER_EXPANSION_PLAN.md) gives provider-specific context.

| Registry ID | First implementation increment | Proof or decision that closes this row |
| --- | --- | --- |
| `fly` | Bind organisation, app, machine/region and image/source. Plan one-time app provisioning independently from repeat deployment and optional volumes/databases. | Deploy one disposable service revision, verify health and rollback or replacement, then account for all machines and volumes. |
| `vercel` | Detect a linked team/project and Git integration. Plan a preview with bound build inputs and environment. Model production promotion or alias changes as a separate approval. | Observe the correct preview deployment and HTTP response, then demonstrate controlled promotion/rollback with a test alias and no duplicate builds. |
| `replicate` | Define a Cog model source, model/version identity, I/O schema and publication visibility. Keep model-version publishing distinct from dedicated deployment settings and prediction billing. | An authorised synthetic prediction on the reviewed model version returns the expected schema. Record deployment settings, cost and retirement behavior. |
| `skypilot` | Discover cloud, region, task specification, cluster ownership and resource ceiling. Separate batch task execution from long-running serving support. | A disposable task has a known cluster/job ID, result and confirmed teardown. Serving remains a distinct capability until a real endpoint is qualified. |
| `defang` | Resolve the Compose project, stack, target account and Playground versus user cloud. Preview resource and role changes before implementing the selected transport. | The intended stack starts its service, reports the expected endpoint and can be updated and removed with reconciled resources. |
| `render` | Observe native Git deploys or an explicitly selected existing service. Bind the commit or image and record the service/deploy IDs. Handle new-service creation separately. | A matching revision goes healthy exactly once and its prior revision remains recoverable. A wrong service/branch is rejected. |
| `heroku` | Discover app, pipeline and process type. Where container delivery is required, journal push and release as separate operations. Observe native Git delivery when already configured. | The operator can distinguish a pushed image from the released app, prove the running revision and recover from an interruption between the two. |
| `serverless_aws` | Bind account, stage and region. Surface the generated stack changes, roles, event triggers, secrets references, storage and deletion policy in the plan. | A synthetic authorised invocation returns the expected result on the intended stack. Rollback/cleanup accounts separately for persistent resources. |
| `cloud_run` | Observe the selected project, region, service and existing trigger. Bind build/image and revision IDs. Plan identity, ingress and traffic changes explicitly. | A preview revision serves the expected response, traffic can return to the prior revision and no extra trigger is installed. |
| `aether` | Keep held while the product owner identifies the exact vendor, product generation, official noninteractive interface, workload and target. Write a versioned worksheet before designing an adapter. | A documented product decision and non-mutating identity probe justify a named implementation, or the row is formally retained/retired as held. |
| `e2b` | Define versioned sandbox/template identity, timeout, ownership and job/output contract. Keep sandbox startup distinct from persistent public hosting. | A bounded test run returns its intended result, handles a lost response and reaches confirmed termination. Only the qualified sandbox workload is advertised. |
| `coder` | Model organisation, template version, workspace lifecycle and parameters in a separate workspace contract. Expose cost and persistent volume effects. | An authorised operator can plan, create, inspect and retire a disposable workspace. Its result is reported through the workspace lifecycle contract. |
| `devpod` | Pin repository revision, devcontainer and selected backend/context. Review lifecycle hooks and opt-in credential forwarding as part of the workspace plan. | The chosen backend starts the intended workspace, preserves only approved state and confirms cleanup. No application-serving flag is implied. |
| `gitpod_ona` | Keep held until the target product generation is chosen. Document its supported CLI/API, identity, quota, repository binding and workspace lifecycle independently of the legacy generation. | Native read-only discovery and a disposable workspace result qualify that specific generation, or the hold is retained with its reason. |
| `cloudflare` | Narrow scope to Workers or a separately selected Pages workflow. Observe native builds and bind account, environment, compatibility date, routes and declared resources. | The preview returns the expected workload response, routing changes have separate approval and rollback restores the prior worker/route. |
| `deno` | Keep held pending a verified current Deno Deploy product and CLI/API contract. Document migration from Classic separately and define supported application inputs. | A pinned current-generation preview and invocation prove the exact scope before promotion. Unsupported/legacy inputs get a typed result. |
| `koyeb` | Observe a linked Git deployment or bind an immutable container digest, app/service, region, routing and sizing. Separate service creation from revision updates. | The selected revision becomes healthy, rolls back where supported and all disposable compute is confirmed removed. |

## Verification

- Run agent, provider and transport contracts in the locked environment. `python -m pytest -q tests/test_agent_discovery_cli.py tests/test_providers.py tests/test_daytona_cli.py tests/test_transport_selection.py`.
- Exercise registry behavior and controller transitions. `python -m pytest -q tests/test_autodeploy_capabilities.py tests/test_autodeploy_controller.py`.
- Inspect the documented discovery envelope against a prepared disposable fixture. `onedeploy discover --provider railway --path ./service --json`.

## Recovery and handoff

Leave the previous deployment intact until the new revision passes the application probe. Hold ambiguous or unpaid cleanup in the local ledger, identify the exact resource before another mutation, and disable a failing adapter while keeping offline discovery usable.

## Execution record

| Step | Delivered and exercised | Remaining acceptance gate |
| --- | --- | --- |
| 1. Common contract | One versioned shell envelope across `discover`, `resolve`, `inspect`, `config validate`, `plan`, `deploy`, `status`, `logs`, `resume` and `rollback`. Docker-only discovery reports `input_required` on Railway and Daytona and `unsupported_capability` on Modal. A plan reports `planned`; execution emits `approved` on stderr; local and live receipts distinguish `executed`, `healthy` and `uncertain`. | Preview and local receipt phases describe collected evidence. Provider status cannot substitute for a fresh application probe. |
| 2. Installation and approval | Installed the wheel and sdist in separate Python 3.12 environments, then ran the JSON CLI outside the checkout. The wheel also passed an MCP client smoke test. The exact PyPI version returned 404, so source checkout remains the public install path. The subprocess suite covered a wrong approval and expiry before provider access. Remote-inspected plans are valid for 15 minutes. | Public package publication requires a maintainer release. The operator or host policy supplies trusted approval. |
| 3. Three adapters | Executable emulators ran the actual OneDeploy CLI, adapter parsers and journal for Railway Docker HTTP/ASGI/worker, Daytona CLI Docker HTTP/ASGI/model and Modal ASGI. Verified the pinned local transport versions for Railway 5.71.0, Daytona CLI/SDK 0.226.0 and Modal 1.6.2, with non-mutating identity observations from the supported CLIs. Railway's attached existing-project stream does not carry a deployment ID. The adapter now uses the pinned detached receipt and correlates it against explicit service status. | Link each real reviewed plan to a synthetic workload response, provider resource/revision, logs if supported, and account cleanup. The trial requires three authorized disposable targets, access and cost limits. |
| 4. Ambiguity and recovery | The Railway stand-in accepted one revision and dropped its response. Replaying apply hit the journal fence, repeated reads returned the exact scoped service, and operator-confirmed completion produced no deploy plan. Separate recovery and rollback plans still require fresh approval. Revoked identity and unhealthy Daytona probe outcomes have dedicated subprocess cases. | Provider-native interruption and cleanup receipts require the scoped live targets. Storage, log and ingress behavior varies by transport. |
| 5. Daytona GPU preview | Exercised the local controller, worker and queue contracts. Timeout and cancellation share the provider-operation lock so a late inference result cannot submit a second termination while reconciliation is stopping its worker. | An approved GPU type and region, immutable model volume, isolated SDK 0.231.0 session and spending limit are needed. Cold and warm latency, model output, failover, drain, rollback, scale-to-zero and residual storage charges require a provider-backed run. |
| 6. Expansion | Every additional entry is addressable with an executable read-only worksheet or explicit hold. Official GET observers cover seven providers independently of the existing general deploy adapters. | Remote reads do not activate or qualify an additional adapter. New deploy, promotion, rollback and cleanup remain separately reviewed per row. |
| 7. Agent access | Shell execution remains the trusted approval and mutation interface. The optional official Python SDK stdio bridge completed discovery, typed resolution, offline planning and local receipt reads through a real MCP `ClientSession`. The host selects one project root and an optional receipt directory. | The bridge supports host-launched stdio. Remote/hosted MCP and mutation tools are outside that interface. |

The Textual wizard now serializes discovery results and candidate changes. It mounts an entire group of questions before exposing its fields or enabling actions that read them. A Compose regression pauses discovery rendering, changes the candidate during the pause, and verifies that the dependency and storage questions finish mounting before resolution and planning. The forced overlap reproduces the race on the baseline. The Compose and runtime-reference workflows each passed six repeated runs, all 42 wizard and terminal tests passed, and the complete local Python 3.12 suite passed all 815 tests. The controller regression now forces a timeout during a held controller lock and verifies that the next tick terminates the worker once without replaying the job.

In authenticated Railway readback, installed OneDeploy produced an inspected plan against an explicitly linked existing service and environment. Its reported deployment identifier ended in `666b8d43` and its `SUCCESS` status matched the pinned Railway 5.71.0 CLI. The official Modal 1.6.2 CLI retrieved the linked deployed app at version 6. The official Daytona 0.226.0 CLI retrieved the exact linked sandbox and reported `stopped`, desired state `stopped`, and `recoverable=false`. The Modal and Daytona evidence comes from the provider-native CLIs. These inspections did not change cloud resources. Provider apply, workload response, rollback, and billing or cleanup receipts remain separate trials.

### Expansion outcomes

Run `onedeploy autodeploy qualification --provider ID --json` to obtain the current strategy, workload, accountable role, exact target fields and acceptance gate. `--path` checks provider-specific file signals and Git HEAD locally. Pass reviewed nonsecret identifiers with repeated `--target FIELD=VALUE` flags. `--observe` opts into the documented provider reads when the exact target and the specified local credential are available. HTTP requests use fixed official API hosts, bounded responses, scoped target checks and allowlisted output. Native settings that the provider response does not prove remain `unverified`.

| Provider | Delivered evidence | Operator gate |
| --- | --- | --- |
| `fly` | Machines API v1 reads one app, organization and region and matches machine image digest. Fixture-tested. [App API](https://fly.io/docs/machines/api/apps-resource/), [Machines API](https://fly.io/docs/machines/api/machines-resource/) | Disposable app, actual response, replacement and volume accounting. |
| `vercel` | Projects v9 and Deployments v7 match team, project, GitHub repo, branch, environment and revision. Authenticated official GETs found the READY deployment for `www.splitin.net` at `1acb3bc045445b8b88c566311b1a207a504fcf05`. [Project API](https://vercel.com/docs/rest-api/projects/find-a-project-by-id-or-name), [Deployments API](https://vercel.com/docs/rest-api/deployments/list-deployments) | Native trigger ownership, preview qualification, promotion/rollback with a test alias and billing. |
| `replicate` | Models v1 reads the exact owner, model, visibility and 64-character version, with structural evidence for input/output schemas. Loopback HTTP tested. [Replicate API](https://replicate.com/docs/reference/http/#models.versions.get) | Approved model/IO/licensing and prediction cost, publication, and retirement. |
| `skypilot` | Typed cloud, region, task, cluster, revision and lifetime, with explicit task-file evidence. `transport_unqualified` for provider reads. | Reviewed cloud task and job identity, output, teardown and budget. |
| `defang` | Compose selection and separate Playground or own-cloud account/stack worksheet. `transport_unqualified` for provider reads. | Review stack roles and resource diff, then qualify update and teardown. |
| `render` | Services v1 matches owner, GitHub repo and branch and projects bounded commit receipts with the observed native trigger setting. Loopback HTTP tested. [Service API](https://api-docs.render.com/reference/retrieve-service), [Deployments API](https://api-docs.render.com/reference/list-deploys) | Scoped live service, synthetic probe, restore previous release and demonstrate single delivery. |
| `heroku` | Platform API v3 verifies app, account, pipeline, exact release, process type and slug commit. Fixture-tested. [Platform API](https://devcenter.heroku.com/articles/platform-api-reference#release-info) | Native Git ownership and safe recovery between container push and release. |
| `serverless_aws` | Stack target fields and Serverless file signals with separate role, event and persistent resource review. `transport_unqualified` for provider reads. | Separate AWS IAM/stage credentials, invoke the synthetic workload and reconcile retained resources. |
| `cloud_run` | Cloud Run Admin v2 binds the project/region/service and latest ready revision's ingress image digest, with separately observed traffic. Fixture-tested. [Cloud Run Admin API](https://docs.cloud.google.com/run/docs/reference/rest/v2/projects.locations.services) | Identify the Cloud Build or external trigger and qualify preview/traffic restoration. |
| `aether` | `held` for unresolved vendor, generation and official noninteractive interface. | Product owner decision and verified identity probe. |
| `e2b` | Sandbox template version, owner, timeout and entrypoint worksheet. `transport_unqualified` for provider reads. | Bounded sandbox job and termination across a lost response. |
| `coder` | `workspace_lifecycle_only` with organization, template version and workspace identity. | Dedicated workspace policy, parameters, persistent volume and teardown. |
| `devpod` | `workspace_lifecycle_only` with devcontainer signal, exact checkout revision and selected backend/context. | Hooks, forwarded credentials, retained state and cleanup review. |
| `gitpod_ona` | `held` pending product generation and current interface. | Identify the supported workspace contract and quota for that generation. |
| `cloudflare` | Workers Builds v4 checks GitHub repo, production or preview branch and matching build receipt. Pages reports `transport_unqualified`. Loopback HTTP tested. [Workers Builds API](https://developers.cloudflare.com/workers/ci-cd/builds/api-reference/) | Live worker version/traffic and readiness, route review and rollback; Pages requires a separate contract. |
| `deno` | `held` until the current Deploy product and CLI/API are qualified. | Current preview invocation and separate migration decision for Classic. |
| `koyeb` | Git SHA and image digest have distinct required fields with account/app/service/region binding in the worksheet. `transport_unqualified` for provider reads. | Review linked Git behavior, bind a live deployment/receipt and account for service deletion and runtime charges. |

## Source and test references

- [docs/AGENT_CLI.md](https://github.com/splitintech/onedeploy/blob/75e3035cbc8014997c14da559c33afe36188a9e1/docs/AGENT_CLI.md)
- [onedeploy/providers/adapters.py](https://github.com/splitintech/onedeploy/blob/75e3035cbc8014997c14da559c33afe36188a9e1/onedeploy/providers/adapters.py)
- [onedeploy/autodeploy/capabilities.py](https://github.com/splitintech/onedeploy/blob/75e3035cbc8014997c14da559c33afe36188a9e1/onedeploy/autodeploy/capabilities.py)
- [docs/IMPLEMENTATION_STATUS.md](https://github.com/splitintech/onedeploy/blob/75e3035cbc8014997c14da559c33afe36188a9e1/docs/IMPLEMENTATION_STATUS.md)
- [docs/AUTODEPLOY_ACCEPTANCE.md](https://github.com/splitintech/onedeploy/blob/75e3035cbc8014997c14da559c33afe36188a9e1/docs/AUTODEPLOY_ACCEPTANCE.md)
- [docs/PROVIDER_EXPANSION_PLAN.md](https://github.com/splitintech/onedeploy/blob/75e3035cbc8014997c14da559c33afe36188a9e1/docs/PROVIDER_EXPANSION_PLAN.md)
- [tests/test_agent_discovery_cli.py](https://github.com/splitintech/onedeploy/blob/75e3035cbc8014997c14da559c33afe36188a9e1/tests/test_agent_discovery_cli.py)
