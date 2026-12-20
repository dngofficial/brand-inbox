# Brand Inbox JSON v1.0

This team-defined interface retains the starter envelope with additive state and source fields. Join by thread ID. The evaluation date in the input controls time-sensitive decisions.

## Runtime inputs

Use [the two-thread example](../data/canary.json) or [multiple profiles](../data/synthetic_inputs.json). Pass UTF-8 JSON to `python -m app.cli --input FILE --output answers.json`. Use a dash for either stream. Dates must be YYYY-MM-DD.

- Supply `as_of` (or null with a date on every thread), a nonempty `threads` list and either `creators` (list) or `creator` (one object).
- Profiles require name, niche, voice and a unique string id. A single profile defaults to id "default". Optional preferences, restrictions and example_replies are arrays of strings.
- Threads require unique id, brand, subject, creator_id and nonempty messages in chronological order. For the single-profile form only, creator_id may be omitted. Each message requires sender, role ("brand" or "creator"), body and sent_at. Optional message id must be unique within the thread. Without it, the app uses m1, m2 and so on in chronological order.
- Dates after as_of, invalid roles, duplicate keys or IDs, empty fields, mismatched creator IDs and ambiguous input shapes fail validation. Preserve same-day order. IDs allow 128 characters, message bodies 50,000 and live context 120,000 characters per thread. No truncation of history for inference.
- Extra fields including labels, target, attachments and reference drafts are omitted by the allowlist. Keep references out of allowed text fields too. No attachment or URL is retrieved.

## Import mapping

`python -m app.importer FILE --output INPUTS --labels LABELS [--report AUDIT] [--strict] [--as-of YYYY-MM-DD] [--provenance TEXT]`

Supported files include .jsonl/.ndjson, CSV with headers, a JSON row, row array or rows/data wrapper. A row can be a canonical batch, a single creator and thread, or a structured input/completion pair. JSON strings and fenced JSON cells are decoded. A single user message holding a complete JSON input plus an assistant completion is also supported. Arbitrary natural-language prompts are rejected. See [example](../examples/import_sample.jsonl).

| Meaning | Accepted field names |
|---|---|
| Runtime object | enhanced_prompt, input, prompt, inputs or direct fields |
| Reference | completion, output, target, label, labels, enhanced_completion |
| Date | as_of, evaluation_date, current_date |
| Creator | creator, creator_profile, profile, creators |
| Profile fields | name/creator_name, niche/industry, voice/tone/style, preferences/brand_preferences, restrictions/constraints, example_replies/past_replies |
| Conversation | thread, email_thread, conversation, threads or flat messages |
| Thread fields | thread_id/id, brand/brand_name, subject/subject_line, messages/emails/history |
| Message fields | id/message_id, sender/from/sender_name, role/sender_role/from_role/direction, body/text/content, sent_at/timestamp/date |

The reader decodes up to three layers of JSON per cell. It handles list, single-string and named-object preferences and restrictions. Integer IDs become strings. Non-string reference terms are preserved as JSON text for evaluation. The narrow syntax repair escapes a single quoted nickname on a standalone name line. The original source remains unchanged.

- ISO timestamps with offsets convert to UTC before sorting. Naive timestamps retain their stated clock. The reader also accepts YYYY/MM/DD, 19 Dec 2026, December 19, 2026 and Dec 19, 2026. Ambiguous slash dates fail. Equal timestamps retain source order. Each thread keeps its evaluation day. A shared root date must match all runtime threads. Mixed-date batches use a null root and a required per-thread date.
- Inbound, external and brand_rep map to brand. Outbound and influencer map to creator. For user/assistant roles, sender identity takes precedence. The export convention of inbound user and outbound assistant is logged where the pair lacks decisive sender evidence. Inspect those rows before treating them as verified. Conflicting mappings or unsupported roles are rejected.
- A missing profile ID can use its thread link or a content digest. Thread IDs fall back to row metadata or position. Conflicting profile IDs and reused thread IDs across rows receive a deterministic suffix such as ~r9 with all affected links updated. Message IDs are unique within threads. Ambiguous duplicate IDs inside a row and duplicate conversations for the same creator name and brand are quarantined. Duplicate detection checks normalized message text and roles within this file, without fuzzy or cross-file matching.
- A row is committed only after validating the entire row and any label joins. The audit records source SHA-256, status, row numbers, reasons, changes, category totals and ID mappings. The CLI can retain valid rows from a partially unusable export. `--strict` stops after writing the audit on any rejection. Zero usable rows always fails. Import paths must differ. An unreadable outer JSON document fails as a file. JSONL isolates invalid lines. A single unlabeled input can be analyzed without evaluation.

### Second export and combined provenance

- A recognized `Input Data:` boundary can introduce one JSON input after a preamble. A `Step 2 — Fuse` marker can introduce a final completion after comparison notes. The decoder still requires a single valid JSON value. Multiple candidate objects and unrecognized prose fail. Embedded thread category and priority fields are discarded. Reference fields beside `labels` are joined only if there is one unambiguous thread and no conflicting nested values.
- The external converter supplies neutral placeholders for missing subject, niche and voice. If no brand is named, it can display a single unambiguous inbound sender or “Unspecified brand”. With a recognized direction, a missing sender can use the creator name or “Brand”. The creator name and message role remain required. Placeholder texts never establish commercial evidence.
- `python -m scripts.build_passes` rebuilds both passes. Cross-file ID collisions receive stable suffixes recorded in the combined audit. Related labels, creator links and source mappings follow the remap. A shared name alone never merges profiles. The combined build stops on identical conversations and reports potential near-duplicates for review. The optional root `sources` map holds positive integer batch and row numbers keyed by thread ID. Only the dashboard attaches this information, after analysis.
- A brand request about active work, delivery or invoicing may be an open follow-up. A stalled follow-up requires an outstanding creator request. A creator’s delivery promise alone does not trigger a reminder. Always verify actual payment before following up.

## Answers

Top level contains schema_version "1.0", as_of, requested_provider (fixture, adaption or openai) and answers. Each successful batch has exactly one row per thread, ordered high, normal, low, with stable input order on ties.

| Field | Meaning |
|---|---|
| thread_id, creator_id, rank, as_of | Normalized IDs, consecutive 1-based rank and thread evaluation day |
| compensation | Local evidence, status, comparison and opportunity flag described below |
| category | paid_opportunity, gifting, negotiation, follow_up, decline, needs_review or spam |
| priority | high, normal or low |
| state | open, waiting, stalled, closed, unsafe, uncertain or conflict |
| summary, next_action | Short strings for the reviewer |
| missing_info, evidence | Arrays of strings. Model evidence contains message IDs and exact excerpts. A local safety block supplies a reason without echoing the suspicious passage. |
| deal_terms, term_sources | Parallel objects keyed by budget, deliverables, timeline, usage_rights and exclusivity. Each pair contains a literal brand-body quote and its source ID or two nulls. Terms are offers, never implied acceptance. |
| confidence | Uncalibrated 0–1 model value or null. The fixture always uses null. |
| needs_review | Boolean. Every draft requires review. A waiting state indicates the creator should hold off. |
| provider | fixture-rules, local-safety or provider/model ID. A local block skips the remote model. |
| drafted_reply | subject and body strings. Empty strings indicate abstention. A subject is derived locally. |

### Compensation checks

The comparison is computed locally on each provider path. The model also receives the preliminary fee evidence. Only creator restrictions, preferences and creator messages can establish an explicit minimum. A prior unambiguous self-quote from the conversation is a separate fallback. Example replies never set a fee. A bare $ is retained as a symbol and compared only to the same symbol. Explicit currency codes and recognized symbols are normalized without exchange rates. This cannot resolve regional dollar ambiguity.

- `offer` identifies the brand amount, currency, literal quote and message ID. `minimum` or `stated_rate` identifies the creator evidence, source and basis. Profile indices start at zero. Unknowns may be null. Blocked threads expose only status and opportunity.
- Money is returned as decimal strings. For a comparable minimum, `required_total` equals the floor multiplied by the explicit matching quantity. `shortfall` is the positive gap, floored at zero. A package with additional work can only establish a lower bound. `rate_difference` applies to prior quotes and carries no binding floor. There is no added price for rights, Stories, rush delivery or other unpriced work.
- `status` describes comparison results or uncertainty. Examples include below_minimum, meets_minimum, below_stated_rate, verify_scope, currency_mismatch and verify_offer. `no_minimum` means no applicable requirement was recognized. This is not proof the creator has no minimum.
- `opportunity` requires an open, comparable gap. Waiting, conflict, closure, firm limits, contradictory indications of acceptance and model disagreement can suppress it. The result is an invitation to review scope. An extracted floor does not authorize quoting, agreeing or sending. The full exported JSON contains internal terms and should stay private.

## Safeguards and limits

Each model call gets a fixed system prompt, one user JSON object containing only the relevant profile, messages and evaluation context, and a strict response schema. No tools are offered. The app verifies exact result fields, types, enums, thread ID, one to three citations, brand-only term sources and confidence. Invalid completions, timeouts, HTTP 408/429 and server failures have bounded retries. Authentication errors and refusals stop immediately. The CLI writes a temporary file and replaces its destination only on success.

Seven days is the default stall threshold. Recent creator replies, closed or suspicious messages, clear conflicts, uncertain states, competing amounts, explicit wait requests, low confidence below 0.6 and detected risky commitments suppress drafts. The heuristics can miss subtle attacks or misread negation and relative dates. A quote check cannot guarantee semantic accuracy, recency or correct units. Human review remains essential.

`INBOX_RETRIES` accepts 0–2 (default 1), `INBOX_TIMEOUT` 1–300 seconds per socket operation (default 60), and `INBOX_MAX_CALLS` nonnegative attempted calls per analysis including retries (0 means uncapped). `INBOX_CACHE` opts into an unencrypted local directory. Its hashes include the provider, model, prompt, schema, settings, date, profile and thread. Cache hits are revalidated. Remove that directory to forget saved model output or force a fresh run. No account credentials are cached. Token counts cover returned usage only. A missing reported dollar cost is unknown. Use billing records to reconcile credits, particularly after timeouts.

## Pass 3 roster exports

Use the importer’s optional `--scenarios matched`, `--scenarios spam` or `--scenarios stalled` mode with structured `creators`, `threads` and labeled completions. Each scenario needs a source evaluation date. The generic fallback date applies to ordinary whole-row import only. The original general importer still accepts unlabeled data for inference.

- The row is the scope of the join. A label must carry a thread ID. One matching thread and one associated profile are required. A reference creator ID, if present, must agree. Missing links are repaired only for an unambiguous single profile. Unknown explicit links, duplicate local keys and incompatible shared references fail. Unlabeled sibling threads are audited without guessing outcomes. A malformed roster or missing structural identifier can invalidate the row.
- Known task wrappers are removed before parsing. Incoming profiles, messages and threads go through the normal allowlist. Source IDs map to stable content-derived IDs. Each retained thread has one normalized profile link and a separate label with the same two IDs. A repeated conversation within the export is excluded. The audit includes one-based row, thread and label positions and records all changes. Strict import writes the audit and stops on a rejected row or matched scenario. Unlabeled context is excluded in either mode.
- Spam mode requires the spam category and an empty reference reply. Stalled mode requires a follow-up reference, ordered dates, a prior brand, creator last and 7–30 calendar days inclusive. It rejects clear closures, acknowledgments without a pending request and explicit creator deferrals. The general importer can sort historical records. Stalled validation rejects cases that needed reordering. The runtime additionally checks for a pending question or request and holds older threads for review. A work update can be an open follow-up without being stalled.
- Pass 3 references carry Boolean `abstain` and `stalled` fields for evaluation. The state confusion matrix includes only explicit stall annotations. A reply blocked for safety carries an empty subject and body. The deterministic preflight checks the conversation before a remote request. Payment scams, credential harvesting and unsafe downloads may receive high security review priority. No email, link, script or attachment can be executed by a model tool. Browser message nodes use textContent. The only download action creates an answers JSON blob after the reviewer presses Export.
- New dashboard source metadata includes export A or B and thread position for Pass 3 only. It is attached to items after model analysis. The standalone dashboard uses local results. The server and CLI accept fresh data independently of these exports.
