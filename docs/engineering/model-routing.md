# Model routing

Use deterministic tools for claims, status, worktrees, Git diffs, review slots, verification and aggregation. Agents decide what to build, reason about compatibility, judge acceptance and challenge the result.

| Task                                    | Default                           | Escalation                                                                                                                        |
| --------------------------------------- | --------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| Scoped story, bug, fix, or Figma design | Sonnet, medium                    | Opus, high for ambiguous cross-system contracts, safety-sensitive behavior, or an unexpected failure that needs deeper diagnosis. |
| Independent ordinary review             | Sonnet, medium with planner lanes | Use sensitive fanout when the planner flags it or evidence demands broader coverage.                                              |
| Sensitive or database review            | Opus, high                        | Use specialist or existing arbitration with concrete evidence on unresolved disagreement.                                         |
| Backlog or parity judgment              | Sonnet, medium                    | Use Opus on ambiguous product direction or disputed cross-area changes.                                                           |
| Review priority and run report judgment | Haiku                             | Keep deterministic triggers in force and route material uncertainty to the relevant specialist.                                   |

Revisit classification after a material scope change or a failed attempt. Avoid repeated retries on the same model without new evidence. Use a lower tier again after the unknowns are resolved. Keep plan review and arbitration gates for consequential fixes.

The initial provider is Claude Code's existing signed-in Agent workflow. Read back which model and effort actually ran when those fields are exposed. A provider invocation can consume a different pool or incur separately metered charges. Verify login, model availability, and billing on the intended account before introducing a launcher. The planner never starts a provider process.

Codex is a candidate for independent code work and review when a separately authorized account has headroom. Test compact review prompts and contract coverage before widening use. GLM is a candidate for bounded documentation and summarization, subject to data policy, tool compatibility, and authorized cost. Local models can handle narrow extraction or triage after comparison with deterministic baselines and human-reviewed cases. Keep credentials, private backlog data and repo contents in their authorized environments. Do not silently substitute a provider.

The earlier trial varied worker and reviewer effort together and had missing or cumulative usage. Evaluate changes on a matched item mix. Track retries, review escapes and correctness together with token buckets, wall time and any observed entitlement use.
