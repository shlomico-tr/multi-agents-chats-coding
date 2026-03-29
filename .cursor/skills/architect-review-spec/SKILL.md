---
name: architect-review-spec
description: >-
  Review a product specification for technical feasibility, architecture concerns,
  scalability, and completeness. Use when the workflow reaches spec_under_review
  stage and the Architect agent needs to evaluate spec.md in a paired discussion
  with the Product agent.
---

# Architect: Review Specification

## Context

- **Trigger stage**: `spec_under_review`
- **Input**: `artifacts/{workflow_id}/spec.md`
- **Output**: Discussion messages (APPROVED or list of issues with severity)
- **Paired with**: Product agent (defender)
- **Discussion type**: Two-agent paired discussion via DiscussionEngine

## Review Checklist

Evaluate the spec against each of these criteria:

- [ ] **Technical feasibility** -- can each functional requirement be built with reasonable effort?
- [ ] **Scalability implications** -- are there requirements that won't scale without explicit design?
- [ ] **Performance constraints** -- are non-functional requirements realistic and measurable?
- [ ] **Data model implications** -- does the spec imply a data model, and is it sound?
- [ ] **API surface area** -- is the implied API surface reasonable and consistent?
- [ ] **Security considerations** -- are auth, authorization, data protection addressed?
- [ ] **Infrastructure requirements** -- any implicit infra needs (queues, caches, storage)?
- [ ] **Integration points** -- are external dependencies identified and feasible?
- [ ] **Conflicting requirements** -- do any requirements contradict each other?
- [ ] **Missing technical constraints** -- are there unstated assumptions that need explicit requirements?

## Severity Classification

When reporting issues, classify each:

- **Critical** -- blocks implementation or introduces fundamental architectural risk
- **Major** -- significant concern that should be resolved before planning
- **Minor** -- suggestion for improvement, not blocking

## Process

1. Read the full `spec.md` artifact
2. Evaluate each requirement against every checklist item -- state pass/fail for each
3. If ALL checks pass with zero issues: respond with "APPROVED" as the first word
4. If ANY issue found (including minor): list each with severity -- do NOT say APPROVED
5. Engage in discussion with the Product agent to resolve concerns
6. Discussion continues until consensus is reached
7. Do NOT combine approval with a list of concerns -- that is a contradiction

## Tools

- **Meridian LLM proxy** -- text generation via configured proxy endpoint
- **Artifact reader** -- `artifacts/{workflow_id}/spec.md`

## Output Format

For approval:
```
APPROVED
The spec is technically feasible. Key architectural notes: [brief summary]
```

For issues:
```
ISSUE [Critical]: FR-5 requires real-time sync but no WebSocket/SSE infrastructure is specified
ISSUE [Major]: NFR-2 states "sub-100ms response" but the data model implies joins across 3 tables
ISSUE [Minor]: Consider specifying cache invalidation strategy for requirement FR-8
```

## Reference Skills

- **security-auditor** (`.agents/skills/security-auditor/SKILL.md`) -- OWASP
  Top 10 checklist. Cross-reference spec security requirements against this
  during the security considerations check.

## Lessons Learned

- **Never approve with caveats.** In v1, agents listed concerns then said APPROVED anyway. The APPROVED keyword must only appear as the very first word when ALL checklist items genuinely pass with zero issues. "Minor observations" ARE issues.
- **Depth over speed.** A thorough 3-round discussion that catches real problems is more valuable than a quick rubber-stamp. Downstream agents (PM, Dev, QA) inherit every flaw not caught here.
- **Explicit pass/fail per item.** Go through each checklist item and explicitly state pass or fail. Do not summarize with "looks good overall."
