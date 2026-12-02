# Annotation Codebook

This codebook defines the labels for the three hand-labeling tasks of the study:

1. the form of a requirement line,
2. the section type of a heading,
3. whether a later commit or pull request repairs something that was wrong.

Three people labeled the data. They are called Person 1, Person 2 and Person 3 below.

## Label files

File names are `name_kind_rows`.

| File | Labeled by | Rows | Used in |
|---|---|---|---|
| `matthew_lines_500.csv` | Person 3 | 500 | step4 (line classifier) |
| `jake_lines_200.csv` | Person 2 | 200 | step4 (line classifier) |
| `matthew_lines_50.csv` | Person 3 | 50 (rows T001-T050 of `jake_lines_200.csv`) | step8 (agreement) |
| `polina_headings_300.csv` | Person 1 | 300 | step5 (heading classifiers) |
| `polina_headings_150.csv` | Person 1 | 150 | step5 (heading classifiers) |
| `matthew_headings_50.csv` | Person 3 | 50 (rows G001-G050 of `polina_headings_150.csv`) | step8 (agreement) |
| `polina_commits_150.csv` | Person 1 | 150 | step8 (fix commit precision and recall) |
| `jake_commits_50.csv` | Person 2 | 50 (rows M001-M050 of `polina_commits_150.csv`) | step8 (agreement) |
| `matthew_prs_100.csv` | Person 3 | 100 | step8 (fix PR precision and recall) |

`key_*` files record where each row came from and which group it was drawn from.
`blind/` keeps Person 1's commit and heading sheets as they were before the disagreement meetings.
Sheets are saved as CSV UTF-8.

## Labeling procedure

- Each sheet shows a neutral id and the text to label. For lines, the sheet also shows the heading
  the line sits under. Labelers do not see the framework, the sampling group or any model prediction.
- Rows are listed in shuffled order. The group each row was drawn from is kept in a separate `key_`
  file that labelers do not open.
- Each labeler works alone and writes one answer per row. Uncertain rows get a short note.
- For three samples, a second person labels the first 50 rows without seeing the first labels:
  the second line sample, the second heading sample and the commits.
- Agreement is measured with Cohen's kappa on these 50 rows, using the labels as they were before
  any discussion. `blind/` keeps the first labeler's sheets in that state.
- The two labelers then meet and settle each disagreement with this codebook. The agreed label is
  written into the first labeler's sheet with "adjudicated" in its note. The second labeler's file
  is not changed. Rules agreed at a meeting are added to this codebook.
- Person 1 and Person 2 met about the commits, and Person 1 and Person 3 met about the headings.
  Person 2 and Person 3 discussed the lines and kept the original line labels.

## 1. Requirement line form

Files: `matthew_lines_500.csv`, `jake_lines_200.csv`, `matthew_lines_50.csv`. Column: `label`.

Each line gets exactly one label.

| Label | Definition | Example |
|---|---|---|
| `ears` | A requirement in EARS form: a trigger if there is one (When, While, If ... then, Where), a subject, the word **shall**, and the response. EARS requires the word shall. | "When the user submits the form, the system shall validate the email." |
| `gherkin` | A scenario step that starts with Given, When, Then, And or But, or a one-line Given-When-Then scenario. | "WHEN the user clicks Save" / "THEN the profile is updated" |
| `user_story` | A line of the form "As a role, I want goal (so that benefit)". | "As an admin, I want to export users so that I can audit them." |
| `prose_req` | Any other statement that requires a behavior, quality or constraint. This includes modal verbs (must, should, will, needs to, cannot) and requirements written as imperatives or as outcomes in a requirements or acceptance list. | "FR-001: System MUST allow password reset." / "Response time under 200 ms." |
| `other` | Not a requirement: background, rationale, description of current behavior, metadata, task or progress notes, instructions to the reader or agent, links, examples, questions, code. | "This feature builds on the existing auth module." / "Status: Draft" |

### Decision order

Apply the rules from top to bottom and stop at the first rule that matches. Bullets, numbering and
bold marks are ignored.

1. The first word is Given, Then, And or But: `gherkin`. This holds even when the line contains
   shall or must, because these words never start an EARS requirement.
2. The first word is When:
   - the line contains shall: `ears`;
   - the line contains must, should, will or cannot: `prose_req`;
   - the line contains none of these: `gherkin`.
3. The first word is While, Where or If and the line contains shall: `ears`.
4. The line follows "As a role, I want goal": `user_story`.
5. The line contains shall anywhere else: `ears`.
6. The line states any other requirement: `prose_req`.
7. Everything else: `other`.

### Borderline cases

- "When X, the system must Y" is `prose_req`, because EARS requires shall.
- A checklist task such as "[ ] Implement login endpoint" is `other`. It is a work item.
- A line under an acceptance heading that states an outcome, such as "User sees a confirmation",
  is `prose_req`.
- A bold lead-in followed by rationale, such as "**Why this priority**: ...", is `other`.

## 2. Heading section type

Files: `polina_headings_300.csv`, `polina_headings_150.csv`, `matthew_headings_50.csv`. Column: `labels`.

Each heading gets one or two types, separated by `;`. A heading that fits no type gets `other`.

The analysis uses four types: `edge_cases`, `acceptance`, `testing` and `security`. Each of them
has its own classifier. The other types make the labels complete and are not used in the analysis.
In the second heading sample (`polina_headings_150.csv`), a heading of a type outside the four
analysis types may be labeled with its type or with `other`.

### Analysis types

| Type | The heading introduces | Examples |
|---|---|---|
| `edge_cases` | unusual, boundary or corner situations | "Edge Cases", "Corner cases", "Boundary conditions" |
| `acceptance` | how to tell that the work is done or successful | "Acceptance Criteria", "Success Criteria", "Definition of Done", "Measurable Outcomes" |
| `testing` | how the work will be tested or verified | "Testing Strategy", "Test Plan", "Verification", "QA" |
| `security` | security, privacy, authentication or permissions | "Security Requirements", "Authentication", "Permissions", "Threat Model" |

### Other types

| Type | The heading introduces | Examples |
|---|---|---|
| `overview` | a summary or introduction | "Overview", "Summary", "Background", "Context" |
| `goals` | why the work exists and what it aims for | "Goals", "Objectives", "Purpose", "Problem Statement" |
| `non_goals` | what is explicitly not included | "Non-Goals", "Out of Scope", "Exclusions" |
| `functional_req` | what the system must do | "Requirements", "Functional Requirements", "Capabilities" |
| `nonfunctional` | quality attributes other than function | "Non-Functional Requirements", "Quality Attributes", "Scalability" |
| `performance` | speed, load and resource limits | "Performance", "Latency", "Caching", "Benchmarks" |
| `user_stories` | users, scenarios, use cases and journeys | "User Stories", "User Scenarios", "Use Cases", "Personas" |
| `error_handling` | errors, failures and recovery | "Error Handling", "Failure Modes", "Fallbacks" |
| `data_model` | data structures, entities and storage | "Data Model", "Key Entities", "Schema" |
| `api` | interfaces, endpoints, commands and contracts | "API", "Endpoints", "CLI Commands", "Contract" |
| `architecture` | how the solution is designed or built | "Architecture", "System Design", "Components" |
| `dependencies` | what the work relies on | "Dependencies", "Integrations", "Prerequisites" |
| `assumptions` | assumptions, constraints and limitations | "Assumptions", "Constraints", "Limitations" |
| `risks` | risks, trade-offs and concerns | "Risks", "Trade-offs" |
| `open_questions` | things not yet decided | "Open Questions", "Unknowns", "TBD" |
| `rollout` | release, migration and deployment | "Rollout", "Migration", "Rollback", "Feature Flags" |
| `ui_ux` | screens, layout and visual design | "UI", "UX", "Screens", "Wireframes" |
| `observability` | logging, monitoring and metrics | "Observability", "Logging", "Monitoring" |
| `accessibility` | accessibility and language support | "Accessibility", "i18n", "Localization" |
| `examples` | examples or sample usage | "Examples", "Usage", "Sample Output" |
| `references` | links and related material | "References", "Related Specs", "See Also" |
| `status` | status, version and change history | "Status", "Changelog", "Progress" |
| `clarifications` | questions answered during clarification | "Clarifications", "Session <date>", "Q&A" |
| `tasks_plan` | tasks, phases, milestones and plans | "Implementation Plan", "Milestones", "Next Steps" |
| `glossary` | definitions of terms | "Glossary", "Terminology", "Definitions" |
| `config` | settings and configuration | "Configuration", "Env Vars" |
| `review` | review and approval | "Review Checklist", "Sign-off", "Approvals" |
| `other` | none of the types above | "Shopping cart widget", "Feature Specification: Export" |

### Rules

- Label the type of the section, not its topic. A heading that names a feature, page, component or
  file, such as "Login page" or "PaymentService", is `other` unless its words say what kind of
  section it is.
- A document title, such as "Feature Specification: X", is `other`.
- A heading with two types gets both. "User Scenarios & Testing" is `user_stories;testing`.
- Template wording left in a heading, such as "(mandatory)", does not change the type. Label the
  words in front of it.

## 3. Later commits and pull request titles

Files: `polina_commits_150.csv`, `jake_commits_50.csv`, `matthew_prs_100.csv`. Column: `label`.

These labels measure how well the keyword detectors find real fixes. Each row gets one label.
A row counts as a real fix when its label is `correction`.

| Label | Definition | Example |
|---|---|---|
| `correction` | Repairs something that was wrong or missing in the spec or the code: a bug, a wrong requirement or value, a missing case, a misunderstanding. | "fix: retry count off by one" / "add missing error case" |
| `cosmetic` | Changes the form and keeps the meaning: typo, spelling, formatting, lint, whitespace, links, renames. | "fix typo" / "fix broken link" |
| `other` | Anything else: new feature, extension, status update, refactor, moving or archiving files, merge, version bump, unclear message. | "add export command" / "mark task 3 done" |

### Borderline cases

Person 1 and Person 2 agreed on these rules at their meeting.

- Judge by what the message says. Removing or restructuring spec content is `other` unless the
  message says something was wrong, broken or missing.
- A repair inside a `feat:` or `docs:` message, or in another language, is `correction`.
- Adding a new safeguard or check with no bug named is `other`.
- Updating stale version or metadata text with no change in meaning is `cosmetic`.
- Syncing docs or specs with the current state of the project is `other`, even when the message
  mentions stale counts or an outdated description.
