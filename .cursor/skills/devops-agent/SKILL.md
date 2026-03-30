---
name: devops-agent
description: >-
  End-to-end service creation and feature development agent. Scaffolds a new AKS
  service via Port self-service, overlays the SDD template from etoro-sdd-template-api,
  runs API discovery via Claude Code CLI, executes the full speckit pipeline
  (specify -> plan -> tasks -> implement), and verifies with real local HTTP calls.
  Use when the user wants to create a new service and develop a feature end-to-end,
  or says "devops agent", "scaffold and develop", "new service with SDD", or
  "create service and implement feature".
---

# Devops Agent — Scaffold + SDD Pipeline

End-to-end automation: AKS scaffold -> SDD template overlay -> API discovery -> speckit pipeline -> dev verification -> QA with real HTTP calls.

All speckit stages and discovery run via **Claude Code CLI** (`claude` binary). Infrastructure actions run through the `scaffold-aks-service` skill and Port self-service.

---

## Input Parsing

Extract from the user's prompt:

| Parameter | Required | Example |
|-----------|----------|---------|
| **team** | Yes | `infra`, `onboarding`, `trading` |
| **serviceName** | Yes | `Order Management Api` |
| **featureDescription** | Yes | `Create an API that manages user portfolios...` |
| **serviceID** | No (derived) | `order-mgmt` (max 13 chars) |
| **cloneDir** | No (asked) | `~/Documents/Repos/` |

If `team` is missing from the prompt, ask:

```
Which team should be selected for this service?
Options: infra, onboarding, trading
```

If `serviceName` is missing, ask:

```
What is the full service name? (e.g., "Order Management Api")
```

If `featureDescription` is missing, ask:

```
Describe the feature this service should implement.
```

### Derived Values

- `service_name_kebab` = serviceName words joined with hyphens, lowercase, with `-api` suffix if not present
- `repoName` = same as `service_name_kebab`
- `service_name_template` = PascalCase dot-separated (e.g., `Order.Management.Api`)
- `pascalName` = `service_name_template` without trailing `.Api` (e.g., `Order.Management`)
- `dllName` = `{pascalName}.Api.dll`
- `serviceID` = first 13 chars of kebab name without `-api` suffix

---

## Resume Support

If the user re-invokes this skill, check for a progress file at `{clonePath}/.devops-agent-progress.json`. If it exists:

1. Read the progress file
2. Display current status
3. Ask: "Resume from where you left off?"
4. If yes, skip completed phases and continue from the earliest incomplete phase

After each phase completes, update the progress file:

```json
{
  "repoName": "{repoName}",
  "clonePath": "{clonePath}",
  "team": "{team}",
  "pascalName": "{pascalName}",
  "featureDescription": "{featureDescription}",
  "phases": {
    "scaffold": "complete",
    "sdd_overlay": "complete",
    "discovery": "complete",
    "speckit_specify": "in_progress",
    "speckit_plan": "pending",
    "speckit_tasks": "pending",
    "speckit_implement": "pending",
    "dev_verification": "pending",
    "qa_verification": "pending"
  }
}
```

---

## Phase 1: AKS Scaffold

Delegate to the existing `scaffold-aks-service` skill to create the GitHub repo, provision Azure infrastructure, and onboard CICD.

### 1.1 Read and follow the scaffold skill

Read `~/.cursor/skills/scaffold-aks-service/SKILL.md` and execute its phases with these constraints:

- Execute **Phase 1** (Load Defaults + Collect Inputs) fully
- Execute **Phase 2** (Scaffold New Repo via Port) fully
- Execute **Phase 3** (Clone and Configure) fully — capture `clonePath` and `repoName`
- Execute **Phase 4** up to and including **Step 4.3** (Wait for L2 CI dev deploy)
- **STOP after Step 4.3** — do NOT merge the PR, do NOT deploy to INT/STG/PROD

### 1.2 Capture outputs for later phases

Store these values for all subsequent phases:

| Variable | Source | Example |
|----------|--------|---------|
| `repoName` | scaffold Phase 1.4 | `order-management-api` |
| `clonePath` | scaffold Phase 3.1 | `~/Documents/Repos/order-management-api` |
| `service_name_template` | scaffold Phase 1.4 | `Order.Management.Api` |
| `pascalName` | scaffold Phase 1.4 | `Order.Management` |
| `dllName` | scaffold Phase 1.4 | `Order.Management.Api.dll` |

### 1.3 Verify scaffold completion

Before proceeding to Phase 2, confirm:

```bash
cd {clonePath}
test -d .github && echo "CICD: OK" || echo "CICD: MISSING"
test -d charts && echo "Helm: OK" || echo "Helm: MISSING"
dotnet build 2>&1 | tail -5
```

All three checks must pass. If not, troubleshoot before continuing.

---

## Phase 2: SDD Template Overlay

Overlay the spec-driven development template from `etoro-sdd-template-api` onto the scaffolded repo. The scaffold provides DevOps infrastructure (`.github/`, `charts/`, Helm values). The SDD template provides the full .NET project structure with team-specific patterns, speckit workflow, AI agents, and skills.

### 2.1 Copy SDD infrastructure and source code

The scaffold created a basic .NET project, Helm charts, and CICD config. The SDD template provides a richer .NET source structure with Clean Architecture layers, team patterns, and bootstrap code. Replace the scaffold's basic source with the template's source, but **preserve** the scaffold's `.github/` and `charts/` directories (they contain Terraform outputs and Helm values specific to this service).

```bash
SDD_TEMPLATE=~/etoro-sdd-template-api
TARGET={clonePath}

# --- Preserve scaffold DevOps artifacts ---
# Back up .github/ and charts/ (generated by scaffold with real infra values)
cp -r "$TARGET/.github" "/tmp/.github-backup-$$"
cp -r "$TARGET/charts" "/tmp/charts-backup-$$"

# --- Remove scaffold's basic .NET source (will be replaced by SDD template) ---
# Keep .git/, .github/, charts/ — remove everything else
find "$TARGET" -maxdepth 1 \
  ! -name '.git' ! -name '.github' ! -name 'charts' ! -name '.' \
  -exec rm -rf {} + 2>/dev/null || true

# --- Copy SDD template (complete project structure) ---
# Copy everything except .git from the SDD template
rsync -a --exclude='.git' "$SDD_TEMPLATE/" "$TARGET/"

# --- Restore scaffold DevOps artifacts ---
rm -rf "$TARGET/.github" "$TARGET/charts"
cp -r "/tmp/.github-backup-$$" "$TARGET/.github"
cp -r "/tmp/charts-backup-$$" "$TARGET/charts"
rm -rf "/tmp/.github-backup-$$" "/tmp/charts-backup-$$"
```

### 2.2 Run team selection

Materialize the template for the user's team. This is a one-time destructive operation that copies team-specific skills, agents, constitution, and code patterns, then removes the `teams/` directory.

```bash
cd {clonePath}
make select-team TEAM={team}
```

Verify:

```bash
test ! -d "{clonePath}/teams" && echo "Team selection: OK" || echo "FAIL: teams/ still exists"
```

If `teams/` still exists, the script failed. Read the error output and troubleshoot.

### 2.3 Run service rename

Replace the template placeholder namespace (`eToro.Infra.Template.Backend`) with the service's actual name. This renames all directories, `.csproj` files, `.sln` file, and all source code namespaces:

```bash
cd {clonePath}
make rename-service NAME={pascalName}
```

After rename, verify no placeholders remain:

```bash
rg "eToro.Infra.Template.Backend" {clonePath} --type cs --type xml -l 2>/dev/null
rg "eToro.Infra.Template.Backend" {clonePath} -g "*.sln" -l 2>/dev/null
```

If any files still contain the placeholder, the rename was incomplete — re-run or fix manually.

### 2.4 Re-fix .github/config.yaml paths

The scaffold's `.github/config.yaml` already has correct paths for the renamed project. Verify they match after the rename:

```bash
cd {clonePath}
cat .github/config.yaml | grep -E "app_path|dockerfile_entry_point|unittests_path"
```

Expected values:

```yaml
app_path: {pascalName}.Api/{pascalName}.Api.csproj
dockerfile_entry_point: {dllName}
unittests_path: {pascalName}.Tests.Component/
```

If they don't match, fix them.

### 2.5 Verify build after overlay

```bash
cd {clonePath}
dotnet restore
dotnet build
```

If build fails, check these common issues:

| Problem | Fix |
|---------|-----|
| Missing NuGet packages | Run `dotnet restore` — the team's NuGets are configured by `select-team` |
| Namespace conflicts | Verify `rename-service` completed — check for leftover `eToro.Infra.Template.Backend` references |
| Missing project references | Verify `.sln` file includes all renamed projects |
| Duplicate types | Remove any `bin/` and `obj/` dirs: `find . -name bin -o -name obj | xargs rm -rf` then rebuild |

### 2.6 Commit the SDD overlay

```bash
cd {clonePath}
git add -A
git commit -m "feat: overlay SDD template with {team} team configuration"
```

---

## Phase 3: API Discovery (Pre-Product)

Before running `speckit.specify`, use Claude Code CLI with the api-discovery MCP to research existing eToro APIs and endpoints relevant to the feature. This context feeds into the product specification.

### 3.1 Configure Claude Code MCP access

Create or update `.claude/settings.local.json` in the target repo with the api-discovery MCP server configuration. Read the team's MCP config from the team materialization if available, otherwise use the default:

```bash
cd {clonePath}

cat > .claude/settings.local.json << 'SETTINGS_EOF'
{
  "permissions": {
    "allow": [
      "Read",
      "Write",
      "Edit",
      "Bash",
      "Grep",
      "Glob",
      "mcp__api-discovery__etoro-service-api-discovery",
      "mcp__api-discovery__etoro-get-all-apis",
      "mcp__api-discovery__etoro-get-all-domains",
      "mcp__api-discovery__etoro-get-all-events",
      "mcp__api-discovery__etoro-get-apis-by-domain",
      "mcp__api-discovery__etoro-get-apis-by-repository",
      "mcp__api-discovery__etoro-get-event-by-id",
      "mcp__api-discovery__etoro-get-events-by-domain",
      "mcp__api-discovery__etoro-get-events-by-repository",
      "mcp__api-discovery__etoro-service-event-discovery"
    ]
  },
  "mcpServers": {
    "api-discovery": {
      "type": "url",
      "url": "http://int-etoro-services-mcp.dev.local/sse"
    }
  }
}
SETTINGS_EOF
```

### 3.2 Run API discovery via Claude Code CLI

Run a Claude Code CLI call to discover relevant APIs and endpoints. Change to the generated service folder first (Claude Code uses cwd as its project root):

```bash
cd {clonePath} && claude -p --output-format text \
  "You are researching existing eToro APIs for a new service.

The user wants to build: {featureDescription}

Your task:
1. Use the api-discovery MCP tools to search for APIs relevant to this feature.
   - Call etoro-service-api-discovery with the feature description
   - Call etoro-get-all-domains to understand the domain landscape
   - Call etoro-service-event-discovery to find relevant events
2. For each discovered API, note:
   - Endpoint paths, HTTP methods, parameters
   - Request/response schemas
   - Authentication requirements
   - Base URLs for Integration environment
3. Write your findings to specs/discovery-context.md with this structure:

# API Discovery Context

## Relevant APIs
[For each API: name, base URL, endpoints, schemas]

## Relevant Events
[Service bus topics/queues this service might publish to or subscribe from]

## Integration Recommendations
[Which APIs this service should call, suggested provider patterns]

## Authentication Notes
[STS tokens, AppSecret, or other auth methods needed]

Be thorough — this context will drive the product specification and implementation plan."
```

Background this call with `block_until_ms: 0`. Monitor the terminal file for completion. Expected duration: 2-5 minutes.

### 3.3 Verify discovery output

```bash
test -f "{clonePath}/specs/discovery-context.md" && echo "Discovery: OK" || echo "Discovery: MISSING"
```

If the file was not created, the MCP server may be unreachable. This is non-blocking — proceed to Phase 4 without discovery context and note the gap.

---

## Phase 4: Speckit Pipeline via Claude Code CLI

Run the full speckit workflow through sequential Claude Code CLI calls. Each stage runs in a fresh CLI context targeting the generated service folder.

### CLI Template

All speckit stages use this pattern (cd into the project first — Claude Code uses cwd as project root):

```bash
cd {clonePath} && claude -p --output-format text "{PROMPT}"
```

Background each call with `block_until_ms: 0`. Monitor the terminal file. Poll with exponential backoff: 30s, 60s, 120s, 240s (cap at 5 min per poll). Look for `exit_code` footer to detect completion. If a step takes longer than 20 minutes with no new output, kill and retry once.

### Step 4.1: speckit.specify

```
PROMPT: "Read and follow the instructions in .claude/commands/speckit.specify.md. The feature description is: {featureDescription}"
```

If `specs/discovery-context.md` exists from Phase 3, append to the prompt:

```
PROMPT += " Also read specs/discovery-context.md for context on existing APIs this service should integrate with."
```

**Verify**: `specs/*/spec.md` exists after completion.

**GATE — User must approve spec before continuing.**

Read `specs/*/spec.md` and present it to the user:

```
Spec created at: specs/{feature}/spec.md

[Show first 100 lines or key sections]

Review the specification. Reply 'approved' to continue, or provide feedback for revisions.
```

If the user provides feedback, run speckit.specify again with the feedback as additional context. Repeat until approved.

### Step 4.2: speckit.clarify

```
PROMPT: "Read and follow the instructions in .claude/commands/speckit.clarify.md"
```

**Verify**: `spec.md` was updated (check file modification timestamp or diff).

### Step 4.3: speckit.plan

```
PROMPT: "Read and follow the instructions in .claude/commands/speckit.plan.md"
```

**Verify**: `specs/*/plan.md` exists. Also check for `research.md`, `data-model.md`.

**GATE — User must approve plan before continuing.**

Read `specs/*/plan.md` and present it to the user:

```
Plan created at: specs/{feature}/plan.md

[Show architecture overview and phase breakdown]

Review the implementation plan. Reply 'approved' to continue, or provide feedback for revisions.
```

### Step 4.4: speckit.tasks

```
PROMPT: "Read and follow the instructions in .claude/commands/speckit.tasks.md"
```

**Verify**: `specs/*/tasks.md` exists.

### Step 4.5: speckit.analyze

```
PROMPT: "Read and follow the instructions in .claude/commands/speckit.analyze.md"
```

**Verify**: CLI exits successfully (exit code 0).

### Step 4.6: speckit.implement (Per Phase)

#### 4.6a Discover phases

Read `specs/*/tasks.md` and extract all phase headers:

```bash
grep -E "^## Phase [0-9]+" "{clonePath}/specs/*/tasks.md"
```

#### 4.6b Implement each phase

For **each phase N** discovered, run a separate CLI call:

```
PROMPT: "Read and follow the instructions in .claude/commands/speckit.implement.md. Implement ONLY Phase {N}: {phase_title}. Previous phases are already complete."
```

Run phases **sequentially**. After each phase completes:

1. Verify the build:

```bash
cd {clonePath} && dotnet build
```

2. If build fails, retry the implement step for that phase once. If it still fails, stop and ask the user.

3. Update progress file: `speckit_implement.phase{N}: "complete"`

---

## Phase 5: Dev Local Verification

After all implementation phases complete, run full local verification with the service running.

### 5.1 Build and test

```bash
cd {clonePath}
dotnet build
dotnet test --filter "Category=ComponentTests"
```

Both commands must succeed. If component tests fail, run a Claude Code CLI fix cycle:

```bash
cd {clonePath} && claude -p --output-format text \
  "Component tests are failing. Run 'dotnet test --filter Category=ComponentTests' to see failures.
   Fix all failing tests. Ensure dotnet build and all component tests pass."
```

Retry up to 3 times. If still failing after 3 attempts, report failures to the user.

### 5.2 Start the service locally

```bash
cd {clonePath}
dotnet run --project {pascalName}.Api --urls "http://localhost:5000" &
SERVICE_PID=$!
sleep 8
```

Wait for startup. Verify the process is running:

```bash
kill -0 $SERVICE_PID 2>/dev/null && echo "Service running (PID: $SERVICE_PID)" || echo "Service failed to start"
```

If the service fails to start, check the output for errors. Common issues:

| Problem | Fix |
|---------|-----|
| Port in use | Kill existing process on port 5000 or use a different port |
| KeyVault/etcd connection | Service needs local dev config fallbacks — check `appsettings.Development.json` |
| Missing DLLs | Run `dotnet build` first |

### 5.3 Verify health endpoints

```bash
curl -sf http://localhost:5000/api/healthcheck && echo "Healthcheck: OK" || echo "Healthcheck: FAIL"
curl -sf http://localhost:5000/api/liveness && echo "Liveness: OK" || echo "Liveness: FAIL"
```

### 5.4 Verify Swagger/OpenAPI

```bash
curl -sf http://localhost:5000/swagger/v1/swagger.json | python3 -c "
import sys, json
spec = json.load(sys.stdin)
paths = list(spec.get('paths', {}).keys())
print(f'Swagger: OK ({len(paths)} endpoints)')
for p in paths:
    methods = list(spec['paths'][p].keys())
    print(f'  {\" | \".join(m.upper() for m in methods)} {p}')
"
```

### 5.5 Test feature endpoints

Parse `specs/*/spec.md` to identify the feature-specific endpoints, then test each one:

```bash
cd {clonePath} && claude -p --output-format text \
  "The service is running at http://localhost:5000.

Read specs/*/spec.md and specs/*/plan.md to understand which API endpoints were implemented.

For each endpoint:
1. Construct a valid request (use curl)
2. Send the request to http://localhost:5000
3. Verify the response status code and body structure
4. Test with at least one invalid input to verify error handling

Write your results to specs/*/dev-verification.md with:
- Endpoint tested
- Request sent (curl command)
- Response received (status + body)
- PASS/FAIL verdict per endpoint

If any endpoint fails, note the issue but continue testing all endpoints."
```

### 5.6 Stop the service

```bash
kill $SERVICE_PID 2>/dev/null
wait $SERVICE_PID 2>/dev/null
echo "Service stopped"
```

### 5.7 Commit verification artifacts

```bash
cd {clonePath}
git add specs/*/dev-verification.md
git commit -m "docs: add dev verification results" 2>/dev/null || true
```

---

## Phase 6: QA with Real HTTP Calls

QA runs the service locally and performs thorough testing with real HTTP requests. This is NOT mocked — the QA agent makes actual calls to the running service.

### 6.1 Start the service

```bash
cd {clonePath}
dotnet run --project {pascalName}.Api --urls "http://localhost:5000" &
SERVICE_PID=$!
sleep 8

# Verify running
curl -sf http://localhost:5000/api/healthcheck > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo "FATAL: Service failed to start. Cannot proceed with QA."
    kill $SERVICE_PID 2>/dev/null
    exit 1
fi
echo "Service started for QA (PID: $SERVICE_PID)"
```

### 6.2 Run QA via Claude Code CLI

```bash
cd {clonePath} && claude -p --output-format text \
  "You are the QA agent. The service is running at http://localhost:5000.

READ these files for context:
- specs/*/spec.md (feature specification with acceptance criteria)
- specs/*/plan.md (implementation plan with endpoint definitions)
- specs/*/tasks.md (task breakdown)
- specs/*/dev-verification.md (dev's own test results, if exists)

YOUR TASK — thorough QA testing with REAL HTTP calls:

1. HEALTH CHECK VALIDATION
   curl -s http://localhost:5000/api/healthcheck
   curl -s http://localhost:5000/api/liveness
   Verify both return 200 with expected response bodies.

2. SWAGGER VALIDATION
   curl -s http://localhost:5000/swagger/v1/swagger.json
   Verify all expected endpoints from the spec are present.
   Verify request/response schemas match the spec.

3. FUNCTIONAL TESTING — for EACH endpoint in the spec:
   a. Happy path: valid request with correct parameters
   b. Invalid input: malformed request body, missing required fields
   c. Edge cases: empty strings, very long inputs, special characters
   d. Not found: request non-existent resources (expect 404)
   e. Method not allowed: wrong HTTP method (expect 405)

4. ACCEPTANCE CRITERIA VERIFICATION
   Cross-reference each acceptance criterion from spec.md against actual behavior.
   Each criterion must have a concrete test with evidence (request + response).

5. GENERATE QA REPORT at specs/*/qa-report.md:

# QA Report — {feature name}

## Summary
- Total tests: N
- Passed: N
- Failed: N
- Verdict: PASS / FAIL

## Health Checks
| Endpoint | Status | Response | Verdict |
|----------|--------|----------|---------|
| /api/healthcheck | 200 | {...} | PASS |
| /api/liveness | 200 | {...} | PASS |

## Swagger Validation
- Expected endpoints: [list]
- Found endpoints: [list]
- Missing: [list or 'none']
- Extra: [list or 'none']

## Functional Tests
### [Endpoint: METHOD /path]
| Test Case | Request | Expected | Actual | Verdict |
|-----------|---------|----------|--------|---------|
| Happy path | curl ... | 200 + body | 200 + body | PASS |
| Missing field | curl ... | 400 | 400 | PASS |
| ...

## Acceptance Criteria
| Criterion | Test Evidence | Verdict |
|-----------|--------------|---------|
| Users can... | curl request + response | PASS |

## Bugs Found
[If any — numbered BUG-1, BUG-2, etc. with reproduction steps]

CRITICAL RULES:
- Every test MUST use actual curl commands against http://localhost:5000
- Every result MUST include the actual response received
- Do NOT assume anything passes — verify with real requests
- If a curl command fails, that IS the test result
- Be thorough: test boundaries, nulls, empties, duplicates"
```

Background this call with `block_until_ms: 0`. Monitor the terminal file. Expected duration: 5-15 minutes.

### 6.3 Evaluate QA results

After the QA CLI call completes:

1. Read `specs/*/qa-report.md`
2. Check the verdict

**If PASS:**

```bash
kill $SERVICE_PID 2>/dev/null
cd {clonePath}
git add specs/*/qa-report.md
git commit -m "docs: add QA report — all tests passed"
```

Proceed to Phase 7 (Summary).

**If FAIL:**

Extract bug reports from the QA report and enter the fix loop.

### 6.4 Bug fix loop (max 3 iterations)

For each iteration:

1. Stop the service: `kill $SERVICE_PID 2>/dev/null`

2. Run dev fix via Claude Code CLI:

```bash
cd {clonePath} && claude -p --output-format text \
  "QA found bugs. Read the QA report at specs/*/qa-report.md.

Fix ALL bugs listed in the 'Bugs Found' section.
After fixing:
1. Run 'dotnet build' — must succeed
2. Run 'dotnet test --filter Category=ComponentTests' — must pass
3. Do NOT start the service — QA will re-test after you finish.

Focus on minimal, targeted fixes. Do not refactor unrelated code."
```

3. Restart the service and re-run QA (Step 6.1 + 6.2)

4. If still FAIL after 3 iterations, report remaining bugs to the user:

```
QA found persistent bugs after 3 fix attempts:
[List bugs]

Please review and fix manually, or provide guidance for the next fix attempt.
```

---

## Phase 7: Post-Pipeline Summary

After all phases complete (or after max fix attempts in QA), present a summary:

```
=== Devops Agent — Pipeline Complete ===

Repository:     https://github.com/eToro/{repoName}
Clone Path:     {clonePath}
Team:           {team}
Feature:        {featureDescription}

Infrastructure:
  - AKS Scaffold: complete
  - Dev Environment: deployed (via L2 CI)
  - Helm Charts: configured
  - KeyVault + etcd: provisioned

SDD Artifacts:
  - Spec:           specs/{feature}/spec.md
  - Plan:           specs/{feature}/plan.md
  - Tasks:          specs/{feature}/tasks.md
  - Discovery:      specs/{feature}/discovery-context.md

Verification:
  - Build:          {pass/fail}
  - Component Tests: {pass/fail}
  - Dev Verification: specs/{feature}/dev-verification.md
  - QA Report:       specs/{feature}/qa-report.md
  - QA Verdict:      {PASS/FAIL}

Next Steps:
  1. Review QA report and fix any remaining issues
  2. Merge the scaffold PR to trigger stable tag creation
  3. Deploy to INT/STG via Port L3 actions
  4. Add Redis/ServiceBus via modify-aks-service-iac if needed
```

Update progress file with final status.

---

## Error Handling

| Error | Phase | Action |
|-------|-------|--------|
| Scaffold Port action fails | 1 | Retry once via `track_action_run`, then ask user |
| SDD template copy fails | 2 | Verify `~/etoro-sdd-template-api` exists, re-clone if needed |
| `make select-team` fails | 2 | Verify team ID, check `teams.json` exists |
| `make rename-service` fails | 2 | Check for locked files, verify name format |
| API discovery MCP unreachable | 3 | Non-blocking — proceed without discovery context |
| `claude` CLI not found | 3-6 | Check PATH includes `~/.local/bin`, verify `claude auth status` |
| `claude` CLI exits non-zero | 4 | Read terminal output, retry once |
| `dotnet build` fails after implement | 4.6 | Re-run implement for that phase, then ask user |
| Service fails to start locally | 5-6 | Check port conflicts, verify `appsettings.Development.json` |
| QA bugs persist after 3 fixes | 6 | Report to user with bug details |
| Hung CLI process (>20 min) | 3-6 | Kill PID from terminal file header, retry once |

---

## Prerequisites

Before running this skill, verify:

```bash
# GitHub CLI
gh --version 2>/dev/null || echo "GH_MISSING"

# Azure CLI
az --version 2>/dev/null | head -1 || echo "AZ_MISSING"

# .NET SDK
dotnet --version 2>/dev/null || echo "DOTNET_MISSING"

# Claude Code CLI
claude --version 2>/dev/null || echo "CLAUDE_MISSING"

# Claude auth
claude auth status 2>/dev/null || echo "CLAUDE_NOT_AUTHENTICATED"

# SDD template available
test -d ~/etoro-sdd-template-api && echo "SDD_TEMPLATE: OK" || echo "SDD_TEMPLATE: MISSING"

# GNU Make
make --version 2>/dev/null | head -1 || echo "MAKE_MISSING"
```

All checks must pass. If `SDD_TEMPLATE: MISSING`, clone it:

```bash
gh repo clone eToro/etoro-sdd-template-api ~/etoro-sdd-template-api
```

---

## Additional Resources

- AKS scaffold skill: `~/.cursor/skills/scaffold-aks-service/SKILL.md`
- SDD template: `~/etoro-sdd-template-api`
- Speckit commands: `.claude/commands/speckit.*.md` (in the generated repo)
- API discovery MCP: `user-api-discovery` server
- Port MCP: `user-port-eu` server
- Claude Code CLI: `~/.local/bin/claude`
