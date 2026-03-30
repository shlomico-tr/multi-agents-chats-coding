---
name: devops-scaffold
description: >-
  Scaffold a new AKS service via Port self-service. Creates GitHub repo,
  provisions Azure infrastructure, and onboards CICD up to dev environment.
  Used by the workflow engine during scaffold_in_progress stage.
---

# DevOps Scaffold Stage

Scaffold a new AKS microservice by delegating to the `scaffold-aks-service` skill.

## Input

The workflow description contains the service parameters:

| Parameter | Required | Example |
|-----------|----------|---------|
| **team** | Yes | `infra`, `onboarding`, `trading` |
| **serviceName** | Yes | `Order Management Api` |
| **featureDescription** | Yes | `Create an API that manages user portfolios...` |

### Derived Values

- `service_name_kebab` = serviceName words joined with hyphens, lowercase, with `-api` suffix
- `repoName` = same as `service_name_kebab`
- `service_name_template` = PascalCase dot-separated (e.g., `Order.Management.Api`)
- `pascalName` = `service_name_template` without trailing `.Api`
- `dllName` = `{pascalName}.Api.dll`
- `serviceID` = first 13 chars of kebab name without `-api` suffix

## Execution

1. Read and follow `~/.cursor/skills/scaffold-aks-service/SKILL.md`
2. Execute **Phase 1** (Load Defaults + Collect Inputs) fully
3. Execute **Phase 2** (Scaffold New Repo via Port) fully
4. Execute **Phase 3** (Clone and Configure) fully — capture `clonePath` and `repoName`
5. Execute **Phase 4** up to and including **Step 4.3** (Wait for L2 CI dev deploy)
6. **STOP after Step 4.3** — do NOT merge PR, do NOT deploy to INT/STG/PROD

## Verification

```bash
cd {clonePath}
test -d .github && echo "CICD: OK" || echo "CICD: MISSING"
test -d charts && echo "Helm: OK" || echo "Helm: MISSING"
dotnet build 2>&1 | tail -5
```

All checks must pass before advancing.

## Output

Return a JSON object with the captured values:

```json
{
  "repoName": "{repoName}",
  "clonePath": "{clonePath}",
  "service_name_template": "{service_name_template}",
  "pascalName": "{pascalName}",
  "dllName": "{dllName}",
  "team": "{team}",
  "featureDescription": "{featureDescription}"
}
```
