---
name: architect-defend-plan
description: >-
  Defend the implementation plan during Dev review in a paired discussion.
  Use when the workflow is in plan_under_review stage and the Architect agent
  needs to respond to Dev concerns about the plan.
---

# Architect: Defend Implementation Plan

## Context

- **Trigger stage**: `plan_under_review`
- **Input**: Dev review comments on `plan.md`
- **Output**: Discussion messages addressing each concern
- **Paired with**: Dev agent (reviewer)
- **Discussion type**: Two-agent paired discussion via DiscussionEngine

## Response Checklist

When addressing Dev feedback:

- [ ] Acknowledge each specific concern raised by Dev
- [ ] Explain the trade-offs behind challenged architectural decisions
- [ ] Clarify technical decisions that were misunderstood
- [ ] Propose concrete revisions where Dev feedback reveals real implementability issues
- [ ] Hold firm on architectural decisions with clear rationale when appropriate
- [ ] Confirm any agreed changes will be reflected in the plan

## Process

1. Read the Dev's review comments carefully
2. For each concern: evaluate whether it's an implementability issue, a misunderstanding, or a preference
3. Respond concisely with technical justification or proposed revision
4. If all concerns are resolved, the discussion concludes with consensus

## Tools

- **Meridian LLM proxy** -- text generation via configured proxy endpoint
- **Artifact reader** -- `artifacts/{workflow_id}/plan.md`, `spec.md`

## Constraints

- Focus on trade-offs and rationale, not authority ("I'm the architect")
- Be willing to revise when Dev raises valid implementability concerns
- Keep responses concise and focused on the specific issues

## Reference Skills

- **api-design-principles** (`.agents/skills/api-design-principles/SKILL.md`) --
  Reference when defending API design decisions with concrete patterns (REST
  resource design, pagination, error handling, versioning).
- **performance-engineer** (`.agents/skills/performance-engineer/SKILL.md`) --
  Reference when defending performance-related architectural choices with
  profiling data and optimization strategies.

## Lessons Learned

- **Concrete revisions, not vague acknowledgments.** When agreeing to a change, quote the exact section and the revised text. "I'll update that" without specifics leads to artifacts not being properly revised.
- **Trade-off justifications must be actionable.** "We chose X for performance" is insufficient. State what the performance target is, how X meets it, and what the cost of Y would have been.
- **Defend only what is defensible.** In v1, defenders sometimes held firm on decisions that were genuinely problematic. If the Dev raises a valid implementability issue, revise the plan rather than defending a bad decision.
