---
name: architect-plan-generation
description: >-
  Design a technical implementation plan (plan.md) from an approved specification.
  Use when the workflow enters plan_in_progress stage and the Architect agent needs
  to produce the architecture and phased implementation plan.
---

# Architect: Generate Implementation Plan

## Context

- **Trigger stage**: `plan_in_progress`
- **Input**: Approved `spec.md`, conversation history from spec review
- **Output**: Complete `plan.md` saved to `artifacts/{workflow_id}/plan.md`
- **Next stage**: `plan_under_review` (automatic on completion)

## Plan Checklist

The generated plan.md MUST include all of the following sections:

- [ ] **Architecture overview** -- high-level system design with component relationships
- [ ] **Technology choices** -- each choice with explicit justification (why X over Y)
- [ ] **Component breakdown** -- each component with responsibility and interfaces
- [ ] **Implementation phases** -- ordered phases, each with concrete tasks
- [ ] **Data models/schemas** -- entity definitions, relationships, key constraints
- [ ] **API design** -- endpoints, methods, request/response shapes (if applicable)
- [ ] **Risk considerations** -- technical risks with mitigation strategies

## Quality Gates

Before submitting the plan, verify:

- [ ] Every spec requirement traces to at least one component or task
- [ ] Technology choices are justified, not just listed
- [ ] Phases are ordered by dependency -- no phase depends on a later phase
- [ ] Tasks within each phase are concrete enough to estimate and assign
- [ ] Data models support all functional requirements
- [ ] API design covers all user-facing operations from the spec
- [ ] Risks include at least one mitigation strategy each
- [ ] No circular dependencies between components

## Process

1. Read the approved `spec.md` from artifacts
2. Review conversation history from the spec review for additional context
3. Design the architecture top-down: system -> components -> interactions
4. Define implementation phases ordered by dependencies
5. Populate each phase with concrete, assignable tasks
6. Self-review against the quality gates
7. Output ONLY the markdown content -- no meta-commentary

## Tools

- **Meridian LLM proxy** -- text generation via configured proxy endpoint
- **Artifact reader** -- `artifacts/{workflow_id}/spec.md`

## Output Format

Raw markdown. No code fences wrapping the output. The response content IS the plan.md body.

## Reference Skills

Load these for methodology guidance when generating plans:

- **api-design-principles** (`.agents/skills/api-design-principles/SKILL.md`) --
  REST resource-oriented design, HTTP method semantics, pagination patterns,
  HATEOAS, GraphQL schema-first patterns. Use when defining API endpoints.
- **security-auditor** (`.agents/skills/security-auditor/SKILL.md`) -- OWASP
  Top 10 checklist for security review. Ensure the plan addresses auth, input
  validation, rate limiting, and data protection.
- **architecting-solutions** (`.agents/skills/architecting-solutions/SKILL.md`) --
  Solution architecture methodology with explicit trade-off analysis (option A/B/C).
- **performance-engineer** (`.agents/skills/performance-engineer/SKILL.md`) --
  Performance profiling and optimization strategies. Reference when setting
  non-functional performance targets.

## Security Considerations

Every plan MUST address these security concerns where applicable:

- Authentication and authorization strategy (JWT, session, OAuth)
- Input validation approach (where in the stack, what framework)
- Rate limiting on public endpoints
- Data protection for sensitive fields (PII, credentials)
- CORS configuration
- Security headers (CSP, HSTS, X-Frame-Options)

## API Design Standards

When the plan includes API endpoints, apply:

- Resource-oriented URLs with plural nouns (`/users`, not `/getUser`)
- Correct HTTP method semantics (GET idempotent, POST creates, etc.)
- Consistent error response format with status codes
- Pagination for all collection endpoints
- Versioning strategy (URL path or header)

## Constraints

- Be practical and specific -- no hand-wavy "implement the backend" tasks
- Justify every technology choice; default choices still need justification
- Phases should be completable independently (no half-finished phase)
- Output only the plan content, no preamble or meta-commentary

## Lessons Learned

- **Plan phases must map 1:1 to task breakdown phases.** The PM agent generates tasks directly from plan phases. If plan phases are unclear or overlapping, the PM produces malformed task JSON with missing keys.
- **Include enough detail for unambiguous task generation.** In v1, vague plan tasks like "implement the backend" resulted in "Untitled" tasks that Dev agents could not implement. Each plan task should describe what is built, what files are affected, and what the success criteria is.
- **Technology choices affect CLI execution.** The Dev agent runs via Claude CLI with a 300s timeout. Plans that require complex multi-service setups need explicit "setup" tasks early in the phase ordering.
- **Address review feedback gaps in the plan itself.** When the spec review identifies gaps (SSRF mitigation, rate limiting, etc.), the plan must include explicit tasks for those gaps -- do not assume Dev agents will discover them independently.
