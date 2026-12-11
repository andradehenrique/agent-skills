# Brief template

Every dispatch is self-contained. The subagent sees only this brief, never the conversation. Start with the role's prompt from `roles.md`, then fill in every field. Write "none" when a field doesn't apply, and never delete one.

```
<role prompt from roles.md>

Goal: <one or two sentences: what done looks like>

Context: <the minimum the subagent needs: what exists today, what was already
decided, what was already tried and failed>

Paths: <files and line ranges to look at; reference them, never paste their
contents>

May edit: <exact files or directories this subagent may change, or "nothing"
for read-only roles>

Validation: <exact commands to run and what passing looks like, or "none">

Return: <the evidence to send back: commands run with their output, files
changed, paths and lines found, open questions>

<user_request>
<the user's own words for this piece of work, verbatim: no summarizing,
reordering or softening>
</user_request>
```

Notes:

- Put your own interpretation in `Context`, and label it as yours. It never goes inside `<user_request>`.
- When parallel subagents can write, give each one a `May edit` scope that doesn't overlap any other.
- A correction goes back to the same subagent: `SendMessage` in Claude Code, or `resume` with the Agent ID in Grok Build. Include what failed and the evidence.
