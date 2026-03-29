<!-- Recovered from agent transcript 37e2d3e8-52b9-4f03-808c-c167580c0344; source: file:///Users/shlomico/.cursor/plans/agent_skills_and_config_3f7de1f9.plan.md -->

---
name: Agent Skills and Config
overview: Create a `.cursor/skills/` directory with one SKILL.md per agent task (12 skills total), a `.cursor/agents/` directory with one subagent definition per workflow role (5 agents), and a `workflow-config.yaml` that centralizes all phases, agent roles, tools, and skill references in a configurable/extendable format.
todos:
  - id: create-skills-dir
    content: Create .cursor/skills/ directory structure with 12 skill subdirectories
    status: pending
  - id: skill-product-spec
    content: Write SKILL.md for product-spec-generation (spec creation from requirements)
    status: pending
  - id: skill-product-defend
    content: Write SKILL.md for product-defend-spec (defend spec in review)
    status: pending
  - id: skill-product-tasks
    content: Write SKILL.md for product-review-tasks (review task breakdown)
    status: pending
  - id: skill-architect-spec
    content: Write SKILL.md for architect-review-spec (review spec for feasibility)
    status: pending
  - id: skill-architect-plan
    content: Write SKILL.md for architect-plan-generation (create plan.md)
    status: pending
  - id: skill-architect-defend
    content: Write SKILL.md for architect-defend-plan (defend plan in review)
    status: pending
  - id: skill-architect-tasks
    content: Write SKILL.md for architect-review-tasks (review tasks for architecture)
    status: pending
  - id: skill-pm-tasks
    content: Write SKILL.md for pm-task-generation (break plan into phased tasks)
    status: pending
  - id: skill-dev-plan
    content: Write SKILL.md for dev-review-plan (review plan for implementability)
    status: pending
  - id: skill-dev-tasks
    content: Write SKILL.md for dev-review-tasks (review tasks for clarity/scope)
    status: pending
  - id: skill-dev-implement
    content: Write SKILL.md for dev-implement-task (TDD implementation via CLI)
    status: pending
  - id: skill-qa-test
    content: Write SKILL.md for qa-test-task (QA testing via CLI)
    status: pending
  - id: create-agents-dir
    content: Create .cursor/agents/ with 5 agent definition markdown files
    status: pending
  - id: agent-product
    content: Write product-agent.md subagent definition
    status: pending
  - id: agent-architect
    content: Write architect-agent.md subagent definition
    status: pending
  - id: agent-pm
    content: Write pm-agent.md subagent definition
    status: pending
  - id: agent-dev
    content: Write dev-agent.md subagent definition
    status: pending
  - id: agent-qa
    content: Write qa-agent.md subagent definition
    status: pending
  - id: workflow-yaml
    content: Write workflow-config.yaml with all phases, stages, agents, skills, tools, and transitions
    status: pending
isProject: false
---

# Agent Skills, Subagents, and Workflow Configuration

## Current State

- **5 workflow agents** are defined as Python enums/constants in `app/core/models.py` (`AgentRole`) and `app/core/agent_prompts.py` (system prompts). They are: **product**, **architect**, **pm**, **dev**, **qa**.
- Each agent performs **multiple distinct tasks** at different workflow stages (e.g. Architect reviews spec AND writes plan).
- There are no `.cursor/skills/` or `.cursor/agents/` directories in the project.
- Prompts are hardcoded strings in Python -- no structured checklists, verification criteria, or tool definitions.

## What We Will Create

### 1. Skills Directory: `.cursor/skills/` (12 skills)

Each skill gets a directory with a `SKILL.md` following the Cursor/Claude Code standard: YAML frontmatter (`name`, `description`) and a markdown body with instructions, checklists, and tool references.

**Skills mapped to agent tasks:**


| Skill Name                  | Agent     | Workflow Stage          | Purpose                                    |
| --------------------------- | --------- | ----------------------- | ------------------------------------------ |
| `product-spec-generation`   | product   | `spec_in_progress`      | Generate spec.md from project description  |
| `product-defend-spec`       | product   | `spec_under_review`     | Defend spec during Architect review        |
| `product-review-tasks`      | product   | `tasks_under_review`    | Review task breakdown for product coverage |
| `architect-review-spec`     | architect | `spec_under_review`     | Review spec for technical feasibility      |
| `architect-plan-generation` | architect | `plan_in_progress`      | Generate plan.md from approved spec        |
| `architect-defend-plan`     | architect | `plan_under_review`     | Defend plan during Dev review              |
| `architect-review-tasks`    | architect | `tasks_under_review`    | Review tasks for architecture alignment    |
| `pm-task-generation`        | pm        | `tasks_generated`       | Break plan into phased JSON tasks          |
| `dev-review-plan`           | dev       | `plan_under_review`     | Review plan for implementability           |
| `dev-review-tasks`          | dev       | `tasks_under_review`    | Review tasks for clarity and scope         |
| `dev-implement-task`        | dev       | `execution_in_progress` | Implement a task via Claude CLI (TDD)      |
| `qa-test-task`              | qa        | `ready_for_qa`          | Run QA tests via Claude CLI                |


Each SKILL.md will contain:

- **Frontmatter**: `name`, `description` (with trigger terms)
- **Context**: What artifact the agent reads, what it produces
- **Checklist**: Specific verification/quality items (e.g. Architect spec review checks: feasibility, scalability, missing technical reqs, API design gaps, data model completeness)
- **Tools**: Which tools are available (`Read`, `Write`, `Edit`, `Bash` for CLI agents; Meridian for generation agents)
- **Output Format**: Expected output structure (markdown artifact, JSON, APPROVED/FAIL keyword, etc.)
- **Workflow**: Step-by-step process including error handling

**Example structure** for `architect-review-spec`:

```
.cursor/skills/architect-review-spec/
  SKILL.md
```

```markdown
---
name: architect-review-spec
description: >-
  Review a product specification for technical feasibility, architecture concerns,
  and completeness. Use when the workflow reaches spec_under_review stage and the
  Architect agent needs to evaluate spec.md.
---

# Architect: Review Specification

## Context
- Input: `artifacts/{workflow_id}/spec.md`
- Output: Discussion messages (APPROVED or list of issues)
- Paired with: Product agent (defender)

## Review Checklist
- [ ] Technical feasibility of each functional requirement
- [ ] Scalability and performance implications identified
- [ ] Missing technical requirements or constraints
- [ ] Data model implications assessed
- [ ] API surface area reasonable
- [ ] Security considerations addressed
- [ ] Infrastructure/deployment requirements noted
- [ ] No conflicting requirements
- [ ] Non-functional requirements are measurable

## Process
1. Read the full spec.md artifact
2. Evaluate each requirement against the checklist
3. If all checks pass: respond with "APPROVED" followed by brief summary
4. If issues found: list each issue with severity and specific recommendation
5. Engage in discussion with Product agent to resolve concerns

## Tools
- Meridian LLM (text generation via proxy)
- Artifact reader (spec.md from artifacts directory)
```

### 2. Agents Directory: `.cursor/agents/` (5 subagents)

Each agent gets a `.md` file following the Cursor subagent standard: YAML frontmatter (`name`, `description`) and a markdown body that serves as the system prompt.

Files:

- `.cursor/agents/product-agent.md`
- `.cursor/agents/architect-agent.md`
- `.cursor/agents/pm-agent.md`
- `.cursor/agents/dev-agent.md`
- `.cursor/agents/qa-agent.md`

Each file will:

- Reference its associated skills by name
- Define the agent's role, capabilities, and constraints
- List the workflow stages it responds to
- Specify its tool permissions

**Example** for `architect-agent.md`:

```markdown
---
name: architect-agent
description: >-
  Technical architect for the SDLC workflow. Reviews specifications for feasibility,
  designs implementation plans, and reviews task breakdowns for architecture alignment.
  Active during spec_under_review, plan_in_progress, and tasks_under_review stages.
---

You are the Architect agent in a software development workflow.

## Responsibilities
- Review specs for technical feasibility (skill: architect-review-spec)
- Design implementation plans from approved specs (skill: architect-plan-generation)
- Defend plans during Dev review (skill: architect-defend-plan)
- Review task breakdowns for architecture alignment (skill: architect-review-tasks)

## Active Stages
- spec_under_review: Review spec, paired discussion with Product
- plan_in_progress: Generate plan.md
- plan_under_review: Defend plan, paired discussion with Dev
- tasks_under_review: Multi-agent review with Product and Dev

## Tools
- Meridian LLM proxy (text generation)
- Artifact reader/writer (spec.md, plan.md)

## Constraints
- Output only markdown content for artifacts, no meta-commentary
- Be practical and specific in technical decisions
- Justify technology choices
```

### 3. Workflow Configuration: `workflow-config.yaml`

A single YAML file at the project root that defines all phases, stages, agents, skills, and tools in a configurable and extendable format. The Python code can load this instead of hardcoded constants.

**Top-level structure:**

```yaml
workflow:
  name: "sdlc-workflow"
  version: "1.0"

agents:
  product:
    display_name: "Product"
    description: "Translates requirements into specifications"
    skills: [product-spec-generation, product-defend-spec, product-review-tasks]
    tools:
      meridian: true
      claude_cli: false
    stages: [spec_in_progress, spec_under_review, tasks_under_review]

  architect:
    # ...similar structure...

phases:
  - id: specification
    stages: [spec_requested, spec_in_progress, spec_under_review, spec_ready, waiting_for_spec_approval]
    agents: [product, architect]
    artifacts: [spec.md]
    approval_required: true

  - id: planning
    stages: [plan_requested, plan_in_progress, plan_under_review, plan_ready, waiting_for_plan_approval]
    agents: [architect, dev]
    artifacts: [plan.md]
    approval_required: true

  - id: task_breakdown
    # ...

  - id: execution
    # ...

  - id: quality_assurance
    # ...

stage_transitions:
  spec_in_progress:
    agent: product
    skill: product-spec-generation
    next_on_success: spec_under_review
    # ...

reviews:
  spec_review:
    type: paired_discussion
    reviewer: architect
    reviewer_skill: architect-review-spec
    defender: product
    defender_skill: product-defend-spec
    # ...

tools:
  meridian:
    type: llm_proxy
    config_ref: "proxy"
  claude_cli:
    type: cli
    allowed_tools_by_role:
      dev: [Read, Write, Edit, Bash]
      qa: [Read, Bash]
    max_turns:
      dev_implement: 15
      dev_fix: 10
      qa_test: 10
    timeout_seconds: 300
```

This YAML is fully extensible: adding a new agent, skill, phase, or stage means adding entries here -- no Python code changes for configuration.

### 4. How These Connect

The existing Python code in [agent_prompts.py](app/core/agent_prompts.py) and [agent_handlers.py](app/core/agent_handlers.py) currently hardcodes everything. The new structure creates a clear separation:

```mermaid
flowchart TD
    WC["workflow-config.yaml"] -->|"phases, stages, tools"| Handlers["agent_handlers.py"]
    Skills[".cursor/skills/*.md"] -->|"checklists, instructions"| Prompts["agent_prompts.py"]
    Agents[".cursor/agents/*.md"] -->|"role definitions"| Prompts
    Handlers -->|"orchestrates"| Meridian["Meridian Proxy"]
    Handlers -->|"orchestrates"| CLI["Claude CLI"]
```



**Phase 1 (this plan)**: Create all the files (skills, agents, YAML config) as standalone artifacts that document and standardize the workflow.

**Phase 2 (future)**: Refactor `agent_prompts.py` and `agent_handlers.py` to load from `workflow-config.yaml` and skill files at runtime, making the system fully data-driven.

### File Tree Summary

```
.cursor/
  skills/
    product-spec-generation/SKILL.md
    product-defend-spec/SKILL.md
    product-review-tasks/SKILL.md
    architect-review-spec/SKILL.md
    architect-plan-generation/SKILL.md
    architect-defend-plan/SKILL.md
    architect-review-tasks/SKILL.md
    pm-task-generation/SKILL.md
    dev-review-plan/SKILL.md
    dev-review-tasks/SKILL.md
    dev-implement-task/SKILL.md
    qa-test-task/SKILL.md
  agents/
    product-agent.md
    architect-agent.md
    pm-agent.md
    dev-agent.md
    qa-agent.md
workflow-config.yaml
```

