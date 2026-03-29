---
name: product-spec-generation
description: >-
  Generate a product specification (spec.md) from a project title, description,
  and conversation history. Use when the workflow enters spec_in_progress stage
  and the Product agent needs to draft the initial specification document.
---

# Product: Generate Specification

## Context

- **Trigger stage**: `spec_in_progress`
- **Input**: Project title, description, recent conversation history
- **Output**: Complete `spec.md` saved to `artifacts/{workflow_id}/spec.md`
- **Next stage**: `spec_under_review` (automatic on completion)

## Specification Checklist

The generated spec.md MUST include all of the following sections:

- [ ] **Overview and goals** -- what the project achieves and why it matters
- [ ] **Functional requirements** -- numbered, specific, testable
- [ ] **Non-functional requirements** -- performance, security, reliability targets
- [ ] **User stories or use cases** -- concrete scenarios with actor/action/outcome
- [ ] **Acceptance criteria** -- measurable conditions for each requirement
- [ ] **Out of scope** -- explicit boundaries on what is NOT included

## Quality Gates

Before submitting the spec, verify:

- [ ] Every functional requirement is specific enough to implement without ambiguity
- [ ] Non-functional requirements have measurable thresholds (not "should be fast")
- [ ] User stories cover the primary happy path and at least one error path
- [ ] Acceptance criteria map back to at least one functional requirement
- [ ] No contradictions between requirements
- [ ] Language is clear, concise, and jargon-free where possible

## Process

1. Read the project title and description from the workflow creation event
2. Incorporate the last 10 conversation messages for additional context
3. Draft the full spec.md following the checklist above
4. Self-review against the quality gates
5. Output ONLY the markdown content -- no meta-commentary or preamble

## Tools

- **Meridian LLM proxy** -- text generation via configured proxy endpoint

## Output Format

Raw markdown. No code fences wrapping the output. The response content IS the spec.md body.

## Reference Skills

Load these for methodology guidance when generating specifications:

- **prd-planner** (`.agents/skills/prd-planner/SKILL.md`) -- PRD creation with
  file-based planning, architecture options (A/B/C with pros/cons), and
  context-aware edge case analysis. Use the 4-file pattern (notes, task-plan,
  prd, tech) for complex features.
- **writing-plans** (`.agents/skills/writing-plans/SKILL.md`) -- TDD-style
  specification writing. Ensures specs are inherently testable by applying the
  RED-GREEN-REFACTOR mindset: each requirement should be verifiable by a failing
  test before implementation.

## Edge Case Analysis

Before finalizing the spec, scan for edge cases systematically:

1. Identify the requirement type (CRUD, state workflow, async, data display, form, file)
2. For each type, consider standard edge cases (empty states, concurrent access, error paths)
3. Include discovered edge cases as explicit acceptance criteria or out-of-scope items
4. When in doubt, make the edge case explicit rather than leaving it ambiguous

## Constraints

- Do NOT ask clarifying questions -- produce the best spec from available information
- Do NOT include commentary about the spec itself ("Here is the spec...")
- Keep the spec practical and actionable, not theoretical

## Lessons Learned

- **Specificity prevents cascading failures.** In v1, vague specs produced vague plans, which produced "Untitled" tasks, which produced infinite QA-fail loops. Every requirement must be specific enough that a developer can write a failing test from it.
- **Non-functional requirements need numbers.** "Should be fast" is not testable. "API response time < 200ms at p95 for 100 concurrent users" is testable. QA agents cannot verify unmeasurable criteria.
- **Acceptance criteria are the contract.** Downstream agents (Architect, PM, Dev, QA) all reference acceptance criteria. If they are missing or vague, every subsequent phase suffers.
- **Scope boundaries prevent scope creep in execution.** The "Out of scope" section directly prevents Dev agents from implementing features not in the spec.
