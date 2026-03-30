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

Use this EXACT structured format for each checklist item:

```
[PASS] Technical feasibility — Section FR-1..FR-5: All requirements are implementable with .NET 8 + Cosmos DB.
[FAIL] Security considerations — Section NFR: No mention of authentication or authorization for API endpoints.
...

NOT APPROVED

ISSUE [Critical]: No authentication mechanism specified (Section NFR)
  - Required change: Add FR for API authentication via eToro STS tokens
ISSUE [Major]: NFR-2 response time target of "sub-100ms" is unrealistic for Cosmos cross-partition queries
  - Required change: Revise to "sub-500ms p95" or add caching requirement
```

For approval (all items [PASS]):
```
[PASS] Technical feasibility — ...
[PASS] Scalability implications — ...
... (all 10 items)

APPROVED
The spec is technically sound. Key notes: [brief summary]
```

## Reference Skills

- **security-auditor** (`.agents/skills/security-auditor/SKILL.md`) -- OWASP
  Top 10 checklist. Cross-reference spec security requirements against this
  during the security considerations check.

## Lessons Learned

- **Never approve with caveats.** The APPROVED keyword must only appear when ALL checklist items are [PASS]. "Minor observations" ARE issues.
- **Depth over speed.** A thorough multi-round discussion that catches real problems is more valuable than a quick rubber-stamp. Downstream agents inherit every flaw not caught here.
- **Explicit pass/fail per item.** Go through each checklist item and explicitly state [PASS] or [FAIL] with citations to the spec section. Do not summarize with "looks good overall."
- **Human review follows.** After AI consensus, a human reviewer sees your evaluation. Your thoroughness directly determines the quality of the human's decision. Sloppy reviews waste human time.
- **Revisions must be concrete.** When requesting changes, state the exact section and what the revised text should be. "Needs more detail" is not actionable.
