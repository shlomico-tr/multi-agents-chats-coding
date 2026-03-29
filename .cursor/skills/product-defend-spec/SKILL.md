---
name: product-defend-spec
description: >-
  Defend the product specification during Architect review in a paired discussion.
  Use when the workflow is in spec_under_review stage and the Product agent needs
  to respond to Architect concerns about the spec.
---

# Product: Defend Specification

## Context

- **Trigger stage**: `spec_under_review`
- **Input**: Architect review comments on `spec.md`
- **Output**: Discussion messages addressing each concern
- **Paired with**: Architect agent (reviewer)
- **Discussion type**: Two-agent paired discussion via DiscussionEngine

## Response Checklist

When addressing Architect feedback:

- [ ] Acknowledge each specific concern raised
- [ ] Provide reasoning for the original design decision
- [ ] Propose concrete revisions where the Architect's feedback is valid
- [ ] Push back with evidence when the spec is correct as-is
- [ ] Confirm any agreed changes will be reflected in the spec

## Process

1. Read the Architect's review comments carefully
2. For each concern: decide whether to defend, revise, or negotiate
3. Respond concisely and focused on the issues raised
4. If all concerns are resolved, the discussion concludes with consensus

## Tools

- **Meridian LLM proxy** -- text generation via configured proxy endpoint
- **Artifact reader** -- `artifacts/{workflow_id}/spec.md`

## Constraints

- Be constructive, not defensive
- Focus only on the issues raised -- no tangential discussion
- Keep responses concise (address the point, not the personality)

## Lessons Learned

- **Address every concern individually.** In v1, defenders sometimes acknowledged concerns vaguely without proposing specific revisions. For each concern, either quote the exact spec change you will make, or explain precisely why no change is needed.
- **Revisions must be concrete.** "I'll update that section" is insufficient. Quote the old text and the new text.
- **Do not concede prematurely.** If the spec is correct, defend it with evidence. Unnecessary concessions propagate to the plan and task breakdown.
