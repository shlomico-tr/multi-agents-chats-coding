---
name: devops-discovery
description: >-
  Run API discovery via Claude Code CLI with the api-discovery MCP to research
  existing eToro APIs and endpoints relevant to the feature. Writes findings
  to discovery-context.md. Used during discovery_in_progress stage.
---

# DevOps API Discovery Stage

Research existing eToro APIs and endpoints before product specification begins.

## Prerequisites

The SDD setup stage must have completed. `clonePath`, `team`, and `featureDescription` must be available from workflow context.

## Steps

### 1. Configure Claude Code MCP Access

Create or update `.claude/settings.local.json` in the target repo:

```bash
cd {clonePath}
mkdir -p .claude

cat > .claude/settings.local.json << 'SETTINGS_EOF'
{
  "permissions": {
    "allow": [
      "Read", "Write", "Edit", "Bash", "Grep", "Glob",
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

### 2. Run API Discovery via Claude Code CLI

```bash
cd {clonePath} && claude -p "You are an API researcher for eToro.

Feature to implement: {featureDescription}
Team: {team}

Use the api-discovery MCP tools to:
1. Call etoro-get-all-domains to understand the domain landscape
2. Call etoro-get-apis-by-domain for relevant domains
3. Call etoro-service-api-discovery for specific service endpoints
4. Call etoro-get-events-by-domain for event-driven integration points

Write a file called discovery-context.md in the project root with:
- Relevant existing APIs and their endpoints
- Event streams the new service should consume or produce
- Integration points and dependencies
- Suggested API contract patterns based on existing services

Be thorough — this context feeds directly into the product specification."
```

### 3. Verify Output

```bash
test -f {clonePath}/discovery-context.md && echo "Discovery: OK" || echo "Discovery: MISSING"
```

## Output

Return the contents of `discovery-context.md` (or a summary if too long).
