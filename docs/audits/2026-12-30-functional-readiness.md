# onedeploy functional readiness audit

30 December 2026 · Reviewed `main` at [343e63bad6](https://github.com/splitintech/onedeploy/commit/343e63bad61ea890670ef18ce15846ab9dc7fd82).

**Three general provider adapters are implemented. Agent CLI verified. Account-backed deployment across all three remains unqualified.**

OneDeploy runs in the user's environment and invokes provider-native tooling. The public agent interface is a shell-executable JSON CLI. The workload runs on the selected vendor. A hosted OneDeploy agent account or built-in MCP server is outside the shipped interface.

## User workflows and backend coverage

| Workflow | Evidence at this revision | Remaining boundary |
| --- | --- | --- |
| Agent connection | An agent with shell execution can run `onedeploy discover`, `resolve`, `inspect`, `config validate`, `plan`, `deploy`, `status` and `logs`. JSON envelopes distinguish missing inputs and unsupported capabilities. | Provide the checkout, local CLI, provider authentication and a trusted approval path. An MCP-only client needs a host-provided integration. |
| Common commands | The same `discover --provider … --path … --json` call ran on one Dockerfile service. Railway and Daytona each returned `input_required`. Modal returned `unsupported_capability`, even though the envelope was successful. | Parse the result status and inspect eligible workload profiles. A successful discovery command does not mean the project is deployable. |
| Execution and recovery | The three adapters implement provider-specific plans. Execution uses an inspected plan and `deploy --plan … --approve-plan …`. Status, readiness, log collection and recovery depend on the provider and transport. | An authorised account, exact target, approval, deployed revision, runtime health probe and cleanup receipt per vendor are still needed for a cross-vendor acceptance claim. |
| AutoDeploy | The machine-readable registry listed 20 providers. Three had `existing_general_adapter` set. Daytona also has a separate GPU AutoDeploy engineering preview. | A registry strategy, an importer or a vendor's native Git integration does not supply a OneDeploy backend adapter. |

## Provider parity

| Provider | Accepted workload profiles | Execution boundary |
| --- | --- | --- |
| Railway | `docker-http`, `asgi`, `worker` | Railway CLI selects the exact project, environment and service. |
| Daytona | `docker-http`, `asgi`, `model` | Daytona CLI or the explicit SDK bridge selects a sandbox target. Secrets, logs and probes depend on the transport. |
| Modal | `asgi` | Uses a qualifying Python entry point and a Modal profile/workspace. An arbitrary Docker service cannot be substituted. |

An agent can start with `onedeploy discover --provider railway --path ./service --json`. For a supported candidate it supplies typed answers and resolves a profile, then inspects and validates it. After account inspection, an operator reviews the plan ID. Only the approved plan can enter the deployment step. The same verbs preserve review and receipts while each adapter chooses its own executable, flags and supported effects.

## All 20 registry entries

| Registry ID | Strategy declared in source | Executable scope at this revision |
| --- | --- | --- |
| railway | native delegate | General deployment adapter |
| fly | orchestrated adapter | No general deployment adapter |
| vercel | native delegate | No general deployment adapter |
| replicate | orchestrated adapter | No general deployment adapter |
| skypilot | orchestrated adapter | No general deployment adapter |
| defang | orchestrated adapter | No general deployment adapter |
| render | native delegate | No general deployment adapter |
| heroku | native delegate | No general deployment adapter |
| serverless_aws | orchestrated adapter | No general deployment adapter |
| cloud_run | native delegate | No general deployment adapter |
| aether | held | No general deployment adapter |
| daytona | orchestrated adapter | General adapter and GPU AutoDeploy preview |
| modal | orchestrated adapter | General deployment adapter |
| e2b | orchestrated adapter | No general deployment adapter |
| coder | not service deployment | No general deployment adapter |
| devpod | not service deployment | No general deployment adapter |
| gitpod_ona | held | No general deployment adapter |
| cloudflare | native delegate | No general deployment adapter |
| deno | held | No general deployment adapter |
| koyeb | native delegate | No general deployment adapter |

A native-delegation strategy describes how a future integration could use vendor automation. A held entry requires clarification of a provider or product generation. Coder and DevPod are workspace-oriented. The registry supplies no live-account qualification for these rows.

## Verification record

| Check | Entry point | Observed result |
| --- | --- | --- |
| adapter-suite | `python -m pytest -q tests/test_agent_discovery_cli.py tests/test_providers.py tests/test_daytona_cli.py …` | Passed · 334 passed |
| cli-help | `python -m onedeploy --help` | Passed |
| One service, three providers | JSON CLI discovery and AutoDeploy capability inventory | Passed · 20 entries, three general adapters, two input requests and one unsupported workload |

GitHub reported **success** on the reviewed commit.

- [test (3.11)](https://github.com/splitintech/onedeploy/actions/runs/51585385261/job/159437381279) — success.
- [test (3.12)](https://github.com/splitintech/onedeploy/actions/runs/51585385261/job/159437380566) — success.
- [test (3.13)](https://github.com/splitintech/onedeploy/actions/runs/51585385261/job/159437381226) — success.

## Distribution and hosted evidence

GitHub listed no published release for this repository at the time of review. The source revision is identified above.

| Exact package checked | Registry response |
| --- | --- |
| [onedeploy@0.2.0a1](https://pypi.org/pypi/onedeploy/0.2.0a1/json) | HTTP 404 · version unavailable from the public registry |

The [public engineering page](https://www.splitin.net/engineering/open-internal-tools/onedeploy) returned HTTP 200 with Vercel’s `react-request-ssr` response header and a heading in the original HTML. This checks the product page. The workflow results above describe the executable itself.

## Acceptance still open

Qualify one disposable workload for each supported profile and vendor. Record the installed transport version, target, inspected plan, immutable receipt, application response, recovery and cleanup. Track the other 17 providers individually.

## Reviewed source

- [docs/AGENT_CLI.md](https://github.com/splitintech/onedeploy/blob/343e63bad61ea890670ef18ce15846ab9dc7fd82/docs/AGENT_CLI.md)
- [onedeploy/providers/adapters.py](https://github.com/splitintech/onedeploy/blob/343e63bad61ea890670ef18ce15846ab9dc7fd82/onedeploy/providers/adapters.py)
- [onedeploy/autodeploy/capabilities.py](https://github.com/splitintech/onedeploy/blob/343e63bad61ea890670ef18ce15846ab9dc7fd82/onedeploy/autodeploy/capabilities.py)
- [docs/IMPLEMENTATION_STATUS.md](https://github.com/splitintech/onedeploy/blob/343e63bad61ea890670ef18ce15846ab9dc7fd82/docs/IMPLEMENTATION_STATUS.md)
- [docs/AUTODEPLOY_ACCEPTANCE.md](https://github.com/splitintech/onedeploy/blob/343e63bad61ea890670ef18ce15846ab9dc7fd82/docs/AUTODEPLOY_ACCEPTANCE.md)
- [docs/PROVIDER_EXPANSION_PLAN.md](https://github.com/splitintech/onedeploy/blob/343e63bad61ea890670ef18ce15846ab9dc7fd82/docs/PROVIDER_EXPANSION_PLAN.md)
- [tests/test_agent_discovery_cli.py](https://github.com/splitintech/onedeploy/blob/343e63bad61ea890670ef18ce15846ab9dc7fd82/tests/test_agent_discovery_cli.py)
