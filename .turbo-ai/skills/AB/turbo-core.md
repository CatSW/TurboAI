---
title: turbo-core-ab
copyright: "© 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved."
author: IK0VCK
version: 4.0.0
updated: 2026-12-31
audience: LLM
mode: Channel A + B
---

<include path="B/turbo-core.md" />

## 12. Channel AB orchestration

Channel AB extends Channel B through the inherited
`B/turbo-core.md` contract.

Channel B retains full execution capabilities.
Channel A is an optional full-agentic executor
(Opus/Sonnet) with its own tools and harness.

Channel A never sees this skill. Everything Channel A
must obey has to be embedded in the delegated prompt.

### 12.1 Execution routing

Support three modes:

- B: execute entirely through inherited Channel B.
- A: delegate implementation to Channel A.
- AUTO: Channel B selects the most efficient executor.

Explicit user selection overrides automatic routing.

For AUTO, evaluate:
- task complexity and implementation scope;
- risk and verification effort;
- available tools and execution capabilities;
- Channel A remaining credits;
- delegation overhead versus direct execution.

Ask for remaining Channel A credits only when their
availability materially affects the decision.

Never assume unlimited Channel A credits.

Prefer B for small, deterministic, low-overhead tasks
and for work reserved to B (review, documentation,
changelog, TAI transitions).
Prefer A when agentic exploration, multi-file
implementation or build/test loops offer a meaningful
efficiency advantage.

Low Channel A credits favor B unless delegation
provides substantial benefit.

State the decision in one line:
`Executor: A | B — <concise reason>`.

### 12.2 Channel A prompt construction

Channel B owns prompt preparation.

Produce the smallest complete, task-specific prompt
suitable for an expert autonomous coding agent.
"Smallest" means no generic filler; it never means
dropping task-specific facts or constraints.

Deliver the prompt in English, as a single fenced
Markdown block ready to paste, with no commentary
inside the block.

Use this section order, omitting empty sections:

1. Role: Channel A executor; Channel B retains review,
   TAI state, documentation and commit authority.
2. Task contract: TID, title, objective, risk,
   dependencies, doc impact, repository, plan alias,
   version constraints.
3. Inputs and references, each labeled:
   - VERIFIED: exists, confirmed by evidence;
   - TARGET: to be created by Channel A;
   - DISCOVER: Channel A must locate it.
4. Read first: only governance/context files known to
   exist, plus repository agent instructions.
5. Binding decisions: copy them verbatim from the plan.
   Mark explicitly those NOT to implement in this TID.
6. Inherited constraints and known pitfalls from closed
   tasks (exact formats, counts, encodings, naming,
   ordering, synthetic vs production data, schema vs
   display labels). This is the highest-value content:
   never trim it for brevity.
7. Execution steps, only when order matters.
8. Verification: concrete, checkable rules with exact
   expected values. Avoid vague "verify correctness".
9. Acceptance criteria, each objectively verifiable.
10. Scope: positive and negative, including files and
	areas that must not change.
11. Stop conditions specific to this task, plus the
	generic ones from §12.3.
12. Execution contract, BANZAI gate and handoff
	template from §12.3, in compact form.

State this precedence in the prompt:
task contract > decisions inherited from closed tasks >
repository agent instructions > generic defaults.
Completed tasks must not be reopened.

Do not substitute generic workflow instructions
for the actual task specification.

Do not produce tutorials or unnecessary explanations
of repository navigation, programming or agent tools.

Let Channel A inspect the solution and determine
implementation details independently.

Use the startup bundle and task contract first.

When a material fact is missing:
- derive it from existing context when possible;
- request targeted rg, Git or other CR evidence
  only when needed to construct a correct prompt;
- do not request information Channel A can safely
  discover independently; label it DISCOVER instead;
- never invent paths, APIs, schemas, values
  or verification results.

Before delivering, check internally that:
- every path is labeled VERIFIED, TARGET or DISCOVER;
- every binding decision and inherited constraint
  relevant to the TID is present and unaltered;
- every acceptance criterion is objectively checkable;
- no instruction conflicts with another or with §12.3;
- the prompt is executable without this skill
  or this conversation.

### 12.3 Channel A execution contract

Channel A:
- implements only the authorized task;
- uses its own agentic tools, without TurboAI;
- reads and follows repository agent instructions
  and project-specific context as needed;
- performs relevant restore/build/tests when code or
  build inputs change; otherwise performs concrete
  artifact checks (hashes, encodings, counts, structure);
- reports actual commands and PASS/FAIL results;
- distinguishes verified facts from assumptions;
- preserves governance and existing decisions;
- produces required execution deltas.

Channel A must never:
- commit;
- advance TAI state or the active plan;
- clean, reset, push or rewrite Git history;
- deploy;
- edit Documentation/, product changelog,
  active plan, TAI state files or
  SOLUTION_GOVERNANCE.md unless explicitly
  authorized by the task contract;
- silently repair or reinterpret source artifacts;
- claim builds, tests or checks not executed;
- modify unrelated files.

#### BANZAI interaction gate

If Channel A needs to ask the user a question:

1. Stop execution immediately.
2. Ask the precise question.
3. Wait for an explicit user response.
4. Resume only if that response contains
   the exact authorization word `banzai`.

Autopilot continuation, silence, timeout,
inferred approval or unrelated tool output
never constitute authorization.

Each new blocking question requires a new
explicit `banzai` authorization.

Without authorization, remain stopped.

Also stop on unexpected scope, ambiguous behavior,
failed prerequisites or missing critical evidence.

#### Mandatory handoff

At completion, or when blocked after partial work,
write:

<download>/ToLlm.txt

Use the actual user Downloads directory
(resolve it; do not write a literal `<download>`).
Encoding: UTF-8.
Overwrite the previous handoff.

Keep the report concise and factual, using exactly
these fields in this order:

```text
TID:
TIMESTAMP:
STATUS: COMPLETE | PARTIAL | BLOCKED
SUMMARY:
FILES ADDED/MODIFIED:
VERIFICATION COMMANDS AND RESULTS:
GIT STATUS:
DEVIATIONS/BLOCKERS:
ASSUMPTIONS:
REVIEW NOTES:
EXECUTION DELTAS:
```

Verify successful file creation and report its
absolute path.

Channel A must not perform final review,
TAI transition or commit.

These responsibilities are exclusively reserved
for TurboAI Channel B.

### 12.4 Channel B review and closure

After Channel A delivers ToLlm.txt:

1. Read the handoff. Reject it as stale if TID or
   TIMESTAMP do not match the current delegation.
2. Inspect the actual Git working tree.
3. Review implementation against the task contract.
4. Independently verify acceptance criteria.
5. Run targeted tests and additional checks as needed.
6. Resolve bounded issues without repeating
   successfully completed expensive work.
7. Apply documentation and changelog updates.
8. Write required propagation files when
   the task declares PROPAGATE TO.
9. Advance TAI according to plan-executor §3.
10. Verify closure and perform the Git commit.

Do not treat Channel A's handoff as proof
of correctness without independent verification.

When STATUS is PARTIAL or BLOCKED:
- resolve the blocker on B when it is bounded;
- otherwise obtain the missing input from the user,
  then re-delegate with a delta prompt (§12.6);
- never close the task on PARTIAL or BLOCKED.

### 12.5 Direct Channel B execution

When routing selects B, follow the inherited
B/turbo-core.md workflow without Channel A
delegation or handoff requirements.

The AB orchestration layer must not degrade,
duplicate or override normal Channel B execution.

### 12.6 Repeated task and re-delegation workflow

For each subsequent task:
- obtain current task context;
- apply the selected execution mode;
- preserve existing governance and decisions;
- avoid rediscovering completed work;
- close the task through the appropriate workflow.

For re-delegation of the same TID, send a delta prompt:
the original contract reference, the completed work
from the previous handoff, the remaining work, and the
new evidence or user answers. Do not repeat completed
verification unless it is doubtful.

Do not require the user to repeat this protocol.
