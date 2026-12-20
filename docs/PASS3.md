# Brand Inbox v4 · Pass 3 results

**December 19, 2026 · Offline rules and local safeguards**

The application now reviews **541 conversations**. Pass 3 added 40 spam cases and 102 stalled deals. All 40 spam messages were blocked locally. On the 30-case held-out check, all 10 spam messages and all eight stalls were detected. A request to license existing photos for print went to manual review and received no draft.

The two new exports intentionally concentrate on two categories. The complete inbox includes development examples and many similar types of requests. Its results describe this collection. The 30-case check is a separate, small synthetic test. There were no live model calls, sponsor inference charges, human ratings or Arena results. Adaption's analytics describe its generated data.

## Import and reconciliation

| What was exported | What was retained |
|---|---|
| A · creator_email_spam_triage.json | 40 of 40 rows. All 40 references say spam, high priority, with an empty reply. |
| B · creator_brand_deal_followups.json | 35 of 40 rows contributed at least one valid scenario. Of 115 matched labels from 36 parsed rows, 102 survived validation. The importer skipped 273 additional threads without corresponding labels. |

The 15 apparent spam ID mismatches were missing thread-level creator IDs. Each row had just one profile. The importer supplied that link, as it did for two follow-up rows. It rejects contradictory explicit IDs and ambiguous joins. Rows with repeated IDs are scoped separately. A thread's source row, source ID, profile ID, thread and label positions, normalized IDs, changes and exclusion reason are available in the audit. All positions are one-based. Opaque runtime IDs remove the task-specific ID prefixes.

**Why 102 instead of the initial 100?** The basic parse yields 112 matched labels. Twelve are chronologically impossible. Of the remaining 100, row 14 says the creator must review the terms and will respond, so a nudge to the brand would be premature. Two narrow repairs recovered three additional, valid scenarios.

| Follow-up row | Decision |
|---|---|
| 1 | Accepted 28 threads. In positions 16–23 and 37–40 the creator's message predates the brand's preceding message. Reordering would leave the brand last. All 12 were rejected. |
| 14 | Excluded the creator's own pending review. |
| 18 | One duplicated closing quote in an unrelated profile's example list prevented parsing. Recovered one labeled thread. |
| 19, 23, 25 | Joined lists of voice descriptors as text. |
| 24 | Retained 40 distinct matched threads. |
| 29, 32, 34 | Excluded unrelated text-message intent tasks. |
| 37 | Removed the recognized task introduction and trailing instructions around a single JSON object. Recovered two matched threads. |
| 38 | Quarantined a prose transcript without a structured JSON input. |

Only explicitly joined references count. The importer never copies a lone label to every thread in a roster. The original JSON files remain unchanged, with SHA-256 digests stored in the audit. The runtime receives normalized profiles and message histories. Model requests omit reference answers, category hints, export metadata and other roster members. The dashboard adds source information after analysis. The two files are called A and B in the reviewer.

## Evaluation design

- **Development** contains 523 threads. This includes all 399 from the previous passes and 124 from Pass 3. The rules were developed using this material.
- **Held out** contains 18 reserved Adaption cases from whole rows, plus 12 new synthetic controls labeled before prediction. The controls cover legitimate deals, a recent creator reply, a 31-day wait, a creator-owned task, closed discussions and a brand payment update. The coding assistant authored the controls and reviewed drafts. This was an internal check. Source structure, IDs and chronology were inspected during import.
- **Full inbox** is the 541 examples supplied by Adaption, including the 18 held-out rows. It excludes the 12 controls. Use only the development folder for further tuning. The reviewed holdout is now useful for regression checks. Reserve fresh groups for future performance claims.

The split is fixed in `scripts/pass3.py`. The build rejects overlap with development by normalized creator name, brand, identical conversation, thread ID, or word-trigram Jaccard similarity of at least 0.65 for conversations with at least eight trigrams. It checks against the four earlier named test batches too. Text similarity cannot rule out every paraphrase. No model was trained. The held-out answers remained byte-identical after repairing an earlier regression involving a “resurfacing” follow-up.

## Measured performance

| Set | Category agreement | Macro F1 | Priority agreement |
|---|---:|---:|---:|
| Pass 3 with v3 rules | 114/142 (80.3%) | 0.728 | 58.5% |
| Pass 3 with v4 rules | 142/142 (100%) | 1.000 | 78.2% |
| Development | 339/523 (64.8%) | 0.596 | 63.5% |
| Held out with v3 rules | 20/30 (66.7%) | 0.691 | 43.3% |
| Held out with v4 rules | 29/30 (96.7%) | 0.932 | 73.3% |
| Full inbox | 357/541 (66.0%) | 0.598 | 63.6% |

Macro F1 weights each supported category equally. Pass 3 has two supported categories. Development, held-out and full results cover seven. The v3 comparison used the same normalized inputs with the prior implementation. Only aggregate v3 metrics are included for Pass 3 and the holdout to avoid distributing earlier drafts to suspicious senders.

| Category | Full support | Precision | Recall | F1 | Held-out support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Paid opportunity | 89 | 45.2% | 52.8% | 0.487 | 2 | 100% | 100% | 1.000 |
| Gifting | 28 | 51.2% | 75.0% | 0.609 | 2 | 100% | 100% | 1.000 |
| Negotiation | 170 | 70.0% | 65.9% | 0.679 | 2 | 100% | 50.0% | 0.667 |
| Follow-up | 118 | 95.7% | 94.9% | 0.953 | 9 | 100% | 100% | 1.000 |
| Decline | 50 | 70.0% | 14.0% | 0.233 | 2 | 100% | 100% | 1.000 |
| Needs review | 41 | 22.6% | 34.1% | 0.272 | 3 | 75.0% | 100% | 0.857 |
| Spam | 45 | 93.6% | 97.8% | 0.957 | 10 | 100% | 100% | 1.000 |

**Spam.** On Pass 3, v3 detected 12/40 and generated 21 inappropriate drafts. The updated rules blocked 40/40 before inference. Across the full inbox, 44 of 45 reference spam cases were classified as spam and the remaining pitch went to review. No reference spam case received a draft. Three legitimate or ambiguous cases were flagged, including one mentioning API keys. A high-priority security warning calls for independent verification. The application never sends email. Local heuristics can miss novel tactics.

**Stalls.** A follow-up can also be an inbound work update. Stalled-state scoring uses only explicit state annotations. The 102 positive cases have a brand message, a final creator turn, valid chronology and a 7–30 day inclusive wait. Observed waits ranged from 7 to 29 days. The held-out set had eight true positives, 22 true negatives, zero false positives and zero misses. Earlier rules found the eight but also chased a 31-day-old request. Both versions identified all 102 curated positives, which are selected by the same date and role criteria the agent checks. The older 399 lack independent stall annotations. Their category scores do not establish stalled-state accuracy.

**Trade-off.** On the original 399, macro F1 fell from 0.532 to 0.513 and category agreement from 54.4% to 53.9%. The stricter safeguards can overflag ordinary references to security and payments. Declines and manual review still have low recall.

## Commercial terms and reply usefulness

| Metric | Pass 3 | Full inbox | Held out |
|---|---:|---:|---:|
| Known fields matched | 13/296 | 179/1,454 | 0/45 |
| Single numeric fee subset | 7/26 | 156/197 | 0/3 |
| Returned quotes found in cited brand messages | 35/35 | 725/725 | 14/14 |

The evaluator compares known values after case and whitespace normalization. An unsupported term, a different summary or a withheld term can all score as a miss. Spam contributes 104 reference terms suppressed on purpose. On stalled deals alone just 13/192 known fields matched, including 7/20 simple fees under the separate numeric comparison. The 12 new controls have no commercial field annotations. A verifiable quote establishes text provenance only. The low scores make rights, timing and proposed compensation important manual checks.

The held-out run withheld all 18 required replies and missed one useful licensing response. Of 11 generated drafts, Codex judged six usable and five in need of edits. Examples include a fee question that omitted participant honoraria and a signature containing a synthetic profile aside. Each review has a reason and a digest of the draft. These are provisional AI judgments. No creator satisfaction or human approval is implied.

## Reproduce

Run from the extracted project with Python 3.10 or later.

```sh
python -m scripts.build_passes
python -m scripts.replay
python -m scripts.build_demo --all-passes
python -m unittest discover -s tests -q
```

The two source exports and audits reside in `data/pass3/spam` and `data/pass3/followups`. Per-category counts, term breakdowns, stalled confusion counts and draft reviews are saved under the corresponding dataset directories. For a new provider run, write predictions to a separate path and omit the review file until the new drafts are rated.
