# LLX Agent — Deployment and Maintenance

LLX Agent provides company skills to Codex through a cloud MCP server. This guide
covers operating the service. For desktop setup, see the [employee quick start](README.md).

## Status: ✅ Live on Azure (since 2026-06-29)

| | |
|---|---|
| **Endpoint** | `https://llx-mcp.delightfuldesert-f5bbaa56.eastus.azurecontainerapps.io/mcp` |
| **Skills** | each skill is its own folder in `server/skills/` (auto-loaded); see [Skills](#skills) below |
| **Source (public GitHub)** | `Cathylixi/LLX-Agent-MCP-Implementation` |
| **Azure** | RG `LLXSolutions` · app `llx-mcp` · ACR `cafa6fd6c51facr` · env `managedEnvironment-LLXSolutions-b380` (East US) |

## Troubleshoot employee connections

The [client configuration template](codex-config.toml) connects Codex directly
over streamable HTTP. Its timeouts give Azure time to start the container from idle.

```toml
[mcp_servers.llx-skills]
url = "https://llx-mcp.delightfuldesert-f5bbaa56.eastus.azurecontainerapps.io/mcp"
bearer_token_env_var = "LLX_AGENT_TOKEN"
startup_timeout_sec = 60
tool_timeout_sec = 120
```

Some skills, including CRF annotation, may ask Codex to run local commands to
work with PDFs. For Windows permission errors such as `CreateProcessAsUserW failed:
Access is denied`, the client template documents the following approval settings.
If appropriate for the device's policy, place them at the top level of the file,
before any section headers.

```toml
approval_policy = "on-request"
approvals_reviewer = "user"
```

If Codex uses the wrong data source, check that the company [AGENTS.md](AGENTS.md)
rules are installed in the user's Codex settings folder and that the user has
started a new Codex session since updating the files.

## Skills

Each skill is its own **folder** in `server/skills/` (Claude Agent Skills
layout: `SKILL.md` + optional `*.py` code tools). `server/skill_loader.py`
auto-loads every folder at startup — **adding a skill = new folder with a
`SKILL.md`** (copy `_example/` as a template) — nothing else to edit.

Current skills:

| Folder | What it does |
|---|---|
| `describe-database` | Explains company Cosmos DB collections and inspects how a study document is stored (NL + read-only `db_list_collections` and `db_find_documents` tools) |
| `cost-estimation` | Protocol → full itemized clinical-data cost-estimate table (NL only) |
| `trial-design-generation` | Protocol → TA/TE/TV/TS/TI trial-design domains per SDTMIG v3.4 (NL only) |
| `crf-annotation` | Blank CRF → SDTM Domain/Variable mapping + annotation placement (NL + 12 code tools wrapping an embedded SDTMIG/pattern knowledge base) |

## Project layout

```
server/
  main.py        # entry point — auto-loads every skill (rarely touch)
  app.py         # the shared MCP server instance
  skill_loader.py # loads each skills/ folder's SKILL.md + *.py
  llm.py         # cloud LLM call wrapper — runs a NL skill's instructions
  skills/        # ONE FOLDER PER SKILL  ← add / edit skills here
requirements.txt   # Python dependencies
Dockerfile         # how Azure packages the server
codex-config.toml  # employee client config (points at the cloud endpoint)
AGENTS.md          # employee Codex rule — always use the cloud, never local
```

## Change a skill & redeploy

Editing GitHub does **NOT** auto-update Azure. The full loop:

1. Add or edit a file in `server/skills/`, commit, and push to GitHub.
2. Open **Azure Cloud Shell**: go to <https://portal.azure.com>, click the `>_`
   icon in the top bar, choose **Bash**.
3. Run these two commands (no local Docker / CLI needed):

```bash
az acr build --registry cafa6fd6c51facr --image llx-mcp:v8 https://github.com/Cathylixi/LLX-Agent-MCP-Implementation.git
az containerapp update --name llx-mcp --resource-group LLXSolutions --image cafa6fd6c51facr.azurecr.io/llx-mcp:v8 --set-env-vars LLX_BEARER_TOKEN_HASHES=secretref:llx-bearer-token-hashes
```

Replace `v8` in both commands with the next unused image tag.
Set up the credential secret before applying the update. See [Temporary bearer tokens](#temporary-bearer-tokens).

> **Why `update` (not `up`):** `update` only swaps the image and **keeps the
> existing ingress and secrets/env vars** (like the database `MONGO_URI`). Use it
> for all redeploys after the first one.
>
> **Why manual:** automated deployment requires an authorized Azure identity.
>
> **Tag note:** each redeploy uses a new image tag
> so there's a rollback point if a build turns out broken — check the new
> revision's status in **Container Apps → llx-mcp → Revisions and replicas**
> before assuming a deploy worked; `provisioningState: Succeeded` on the
> `containerapp update` command does NOT by itself mean the new revision came
> up healthy (it can still crash-loop and fail to become the active revision).

> **`requirements.txt` gotcha:** `mcp` is pinned to `1.28.1`. Don't remove the
> version pin — an unpinned `mcp` install once pulled in `mcp 2.0.0`, which
> restructured the package and broke `from mcp.server.fastmcp import FastMCP`
> in `app.py`, crash-looping every replica with
> `ModuleNotFoundError: No module named 'mcp.server.fastmcp'` until it was
> re-pinned.

## Connecting a database (Azure Cosmos DB)

The server can query the company database server-side and return only the results,
so employees never see the database address or password. Connected since 2026-06-29.

- **Database:** Azure Cosmos DB (MongoDB API), database `llxdocument`,
  cluster `llx-solutions-msft5`.
- **Driver:** `pymongo[srv]` in `requirements.txt` (the `+srv` URI needs dnspython).
- **Skill:** the database skill is the `describe-database` folder in
  `server/skills/` (its `tools.py` reads the connection string from the
  `MONGO_URI` env var and queries the DB server-side).

**Golden rules:** (1) the connection string is a **secret** — it lives in an
encrypted Azure secret, never in the code/GitHub; (2) expose **specific, read-only
query skills**, never a generic "run any SQL" skill.

### How it was deployed (run in Azure Cloud Shell)

```bash
# 1. build the image (includes pymongo[srv])
az acr build --registry cafa6fd6c51facr --image llx-mcp:v2 https://github.com/Cathylixi/LLX-Agent-MCP-Implementation.git

# 2. store the connection string as an encrypted secret
#    (use the connection string from the approved secret store)
az containerapp secret set --name llx-mcp --resource-group LLXSolutions --secrets mongo-uri='<CONNECTION_STRING>'

# 3. deploy the image AND wire the secret to the MONGO_URI env var
az containerapp update --name llx-mcp --resource-group LLXSolutions --image cafa6fd6c51facr.azurecr.io/llx-mcp:v2 --set-env-vars MONGO_URI=secretref:mongo-uri
```

> To change the connection string later, re-run step 2 only (then restart a
> revision). To add new DB query tools, edit the relevant skill under
> `server/skills/` and redeploy (steps 1 + 3).
>
> **If the connection times out:** check that the Container App has permitted
> network access under Cosmos DB → Networking in the Azure portal.

## Verify it's working

After deploying (or any time), check the live server with a quick MCP client:

```bash
pip install -r requirements.txt
python - <<'PY'
import asyncio
import os
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
URL = "https://llx-mcp.delightfuldesert-f5bbaa56.eastus.azurecontainerapps.io/mcp"
async def main():
    headers = {"Authorization": "Bearer " + os.environ["LLX_AGENT_TOKEN"]}
    async with streamablehttp_client(URL, headers=headers) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            print([t.name for t in (await s.list_tools()).tools])
            print((await s.call_tool("db_list_collections", {})).content[0].text)
asyncio.run(main())
PY
```

Expect it to print the available tool names and the database collections. (Or in
Codex with the `config.toml` above, just ask it to list the collections.)

## Temporary bearer tokens

Each employee gets a separate token generated with `secrets.token_urlsafe(32)`.
Send the token through the company-approved secret-sharing channel. Codex reads
it from `LLX_AGENT_TOKEN` through the `bearer_token_env_var` setting. The employee
must make the variable available to the process that launches Codex.

The Azure Container App secret `llx-bearer-token-hashes` holds a JSON object
keyed by credential ID. Each entry contains the token's lowercase SHA-256 digest
(`hashlib.sha256(token.encode("ascii")).hexdigest()`) and an `expires_at` UTC Unix
timestamp in seconds. The server reads this object from `LLX_BEARER_TOKEN_HASHES`
at startup. A missing or malformed configuration prevents startup. An empty
object denies all access.

To issue a token, add its digest and expiry to the existing object. To revoke a
token early, remove its entry. Update the Azure secret and restart all active
revisions that use it. Verify that the revoked token returns HTTP 401 and that
another valid token still works. During the first rollout, retire all revisions
that serve the old unauthenticated endpoint, including revisions with a label.

## Local development (optional)

To test changes on your own machine with synthetic data before deploying, set
`LLX_BEARER_TOKEN_HASHES` and `LLX_AGENT_TOKEN` using a disposable test token and run:

```bash
pip install -r requirements.txt
python server/main.py          # serves at http://127.0.0.1:8000/mcp
```

Point a development Codex configuration at `http://127.0.0.1:8000/mcp`, open Codex,
and try a skill using test inputs. Restart the server after each code change.
Use the cloud `llx-skills` connection for company data, as described in [AGENTS.md](AGENTS.md).
