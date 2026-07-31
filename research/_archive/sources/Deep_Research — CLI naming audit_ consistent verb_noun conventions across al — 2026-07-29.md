---
title: "CLI naming audit: consistent verb/noun conventions across all commands · Issue #134 · drufball/ns2 · GitHub"
type: source
created: "2026-07-29T15:21:04.727694"
source: "https://github.com/drufball/ns2/issues/134"
word_count: 385
tags: [research-source, web]
anchor_id: "d43dcaec6"
---
CLI naming audit: consistent verb/noun conventions across all commands · Issue #134 · drufball/ns2 · GitHub
Skip to content
You signed in with another tab or window.
Reload
to refresh your session.
You signed out in another tab or window.
Reload
to refresh your session.
You switched accounts on another tab or window.
Reload
to refresh your session.
Dismiss alert
drufball
/
ns2
Public
Notifications
You must be signed in to change notification settings
Fork
1
Star
1
CLI naming audit: consistent verb/noun conventions across all commands
#134
New issue
Copy link
New issue
Copy link
Open
Open
CLI naming audit: consistent verb/noun conventions across all commands
#134
Copy link
Description
drufball
opened
on May 9, 2026
Issue body actions
Problem
The CLI has accumulated inconsistencies as features were added across multiple PRs without a naming review. Examples observed so far:
issue set-status
exists as a dedicated command alongside
issue edit
(which doesn't accept
--status
) — two mechanisms for what should be one
session wait
/
issue wait
are consistent, but
session tail
vs
issue watch
are different verbs for similar streaming behaviour
issue complete
,
issue cancel
,
issue reopen
are imperative verbs; other commands use noun + flag (
issue edit --status
)
issue subscribe
vs
issue watch
— unclear distinction from command names alone
session new --wait
doesn't exist;
issue new --wait
does — inconsistency between resource types
What to do
Do a full pass across all
ns2
subcommands and flag names:
Inventory every command and flag (issue, session, session, hook, worktree, server, spec, ...)
Identify: verb vs noun inconsistencies, duplicate mechanisms, misleading names, missing symmetry between resource types
Propose a consistent naming scheme and a migration plan
Note which renames are breaking changes (require updating agent definitions, skills, and docs)
Related: GH#133 (
--watch
semantics), GH#129 (
set-status
removal,
edit --status
).
Scope note
This is a design audit issue — the output should be a concrete rename proposal, not an implementation. Implementation can follow as one or several PRs once the naming is agreed.
Reactions are currently unavailable
Metadata
Metadata
Assignees
No one assigned
Labels
No labels
No labels
Projects
No projects
Milestone
No milestone
Relationships
None yet
Development
No branches or pull requests
Issue actions
Open in GitHub Copilot app
You can’t perform that action at this time.