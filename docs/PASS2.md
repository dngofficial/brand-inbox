# Brand Inbox · Pass 2 evaluation

**Archived v3 report.** See [Pass 3](PASS3.md) for current results. Commands in this archive describe the v3 release. Predictions in the v4 project were refreshed.

The second export adds 200 usable threads, including 16 follow-ups and five spam cases. The combined inbox covers all seven categories. Pass 2 still has a blind spot. It contains zero negotiation labels, even where a brand offers less than a stated minimum.

**Use the dashboard as a review queue.** The main gains came from recognizing paid briefs, active follow-ups and suspicious promotions. Declines, ambiguous brand fit and priority ranking remain weak. Of eight sampled Pass 2 drafts, three were usable without edits in a provisional AI review.

## What changed in the data

The two source JSON files are preserved byte for byte. Pass 2 SHA-256 is `96f7e59896ca1ba156e7b679bc94a76b239684dd059f70dba39d779bee2594ba`. All 200 rows required normalization. Zero were rejected. See `data/pass2/audit.json` for one-based row numbers and ID mappings. Counts below overlap.

| Observation | Import decision |
|---|---|
| Chart counts 198 parsed cases | Rows 46 and 148 had comparison notes before a valid final JSON object. Both were recovered after the explicit “Step 2 — Fuse” boundary. Four completions also used code fences. |
| 200 completions with separate reference fields | Joined the reference terms and reply to the sole label and thread in each row. A conflicting join fails. |
| 20 prompts with embedded category and priority | Removed the preambles and discarded embedded answers. For example, row 162 says gifting in the input and decline in the completion. Only completion labels are used for scoring. |
| 38 reused thread IDs and 41 conflicting profile IDs | Assigned stable suffixes and updated links. The original IDs remain in the audit. |
| 200 missing brand fields | Used an available sender as a display label in 61 cases and marked 139 unspecified. No brand names were inferred. |
| Missing sender in 138 rows, voice in 199, niche in 5, subject in 63 | Used role or profile identity for missing senders and neutral placeholders for absent fields. Audience and engagement stay in the source. Neither sets a rate. |

The first export contributed 199 of 203 rows, with four unrelated records excluded. Across 399 conversations there were zero exact matches on normalized roles and message bodies, and zero pairs at or above 0.65 Jaccard similarity on word trigrams among pairs with at least eight trigrams each. Related scenarios can escape this check. The 21 creator names shared across passes retain separate profiles. The passes are development data with different label distributions.

## Classification and priority

All results below come from local deterministic rules. No live model, Arena evaluation or sponsor inference charge occurred. The provider’s dataset quality metrics and analytics have no role in the scores. The earlier rules were run on the new normalized inputs before adjusting the agent. Pass 2 informed later changes. Only the 14 new cases were reserved for a fresh check of the revised rules.

| Set | Category correct | Macro F1 | Priority correct | Drafts |
|---|---:|---:|---:|---:|
| Pass 2, earlier rules | 30/200 (15.0%) | 0.167 | 103/200 (51.5%) | 145 |
| Pass 2, revised | 91/200 (45.5%) | 0.534 | 96/200 (48.0%) | 127 |
| Pass 1, earlier rules | 131/199 (65.8%) | 0.391 | 144/199 (72.4%) | 151 |
| Pass 1, revised | 126/199 (63.3%) | 0.404 | 139/199 (69.8%) | 152 |
| Combined, revised | 217/399 (54.4%) | 0.532 | 235/399 (58.9%) | 279 |
| Fresh synthetic check | 13/14 (92.9%) | 0.924 | 12/14 (85.7%) | 6 |

Always choosing the largest class gets 43.0% on Pass 2, 85.4% on Pass 1 and 42.6% combined. Pass 2 priority agreement is close to the 47.5% baseline for always predicting high. The agent assigned normal priority to 38 cases against 87 references. Among priority changes, 17 previously correct decisions became wrong and 10 became correct. The first pass also lost five correct category decisions.

| Category | Pass 1 labels | Pass 2 labels | Pass 2 predicted | Precision | Recall | F1 | Combined precision | Combined recall | Combined F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Paid opportunity | 3 | 86 | 70 | 65.7% | 53.5% | 0.590 | 45.7% | 53.9% | 0.495 |
| Gifting | 4 | 24 | 31 | 61.3% | 79.2% | 0.691 | 53.5% | 82.1% | 0.648 |
| Negotiation | 170 | 0 | 42 | 0% | — | — | 70.0% | 65.9% | 0.679 |
| Follow-up | 0 | 16 | 13 | 76.9% | 62.5% | 0.690 | 58.8% | 62.5% | 0.606 |
| Decline | 11 | 39 | 4 | 100% | 10.3% | 0.186 | 70.0% | 14.0% | 0.233 |
| Needs review | 11 | 30 | 35 | 22.9% | 26.7% | 0.246 | 22.0% | 31.7% | 0.260 |
| Spam | 0 | 5 | 5 | 80.0% | 80.0% | 0.800 | 80.0% | 80.0% | 0.800 |

Precision divides true positives by predictions. Recall divides by label count. Macro F1 averages per-class F1 over classes with reference support, five in Pass 1, six in Pass 2 and seven combined. Unsupported recall and F1 are undefined. All 42 Pass 2 negotiation predictions count as category errors, including 27 labeled paid opportunity. The original rules predicted 85 negotiations.

- **Follow-up** improved from 1/16 to 10/16. A request about raw files can need a reply even when nothing is stalled. For a payment update, the reviewer should check receipt first.
- **Spam** improved from 0/5 to 4/5. All five labeled spam cases had replies withheld. A promotional pitch went to review. A partner offering API keys was flagged as spam, a false positive.
- **Decline** had 35 misses. Fourteen went to review and 13 to paid opportunity. Some references recommend declining a new offer. The app treats a closed discussion differently from a recommendation to turn down an active pitch. An adjudicated distinction between deal stage and recommended action would help.

## Commercial evidence

| Field | Pass 2 matches / known | Combined matches / known | Fresh matches / known |
|---|---:|---:|---:|
| Budget | 78/155 | 119/334 | 3/3 |
| Deliverables | 29/188 | 41/380 | 3/7 |
| Timeline | 5/103 | 7/248 | 1/1 |
| Usage rights | 0/47 | 0/124 | 1/1 |
| Exclusivity | 0/24 | 0/72 | 1/1 |
| **All known terms** | **112/517 (21.7%)** | **167/1,158 (14.4%)** | **9/13 (69.2%)** |
| Single numeric fee subset | 78/83 (94.0%) | 150/171 (87.7%) | 3/3 |
| Returned quotes located in the cited brand message | 270/270 | 693/693 | 9/9 |

The main score compares case- and whitespace-normalized text on known reference fields. Pass 2 also had two predictions against unknowns. A separately scored subset allows equivalent single amounts with commas, decimals or a thousands suffix and requires agreement on any specified currency. Unknown currency cannot be verified. Exact matches penalize summaries that differ from literal quotes. Some terms were also missed outright. Quote verification establishes provenance only. Treat rights and exclusivity as manual checks.

**Pass 2 row 53, UrbanStep.** The brand offers $250 cash and shoes valued at $120 for a post and two Stories. The profile requires $2,000 per post. The post alone leaves at least **$1,750** uncovered. The app ignores the product value and leaves both Stories unpriced. It asks about a higher fee or narrower scope without revealing the floor. The reference recommends decline. Verify sneaker exclusivity and fit before replying.

This is the sole open cash gap flagged in Pass 2, alongside 20 in Pass 1. Row 63 needs a scope check and row 142 has a firm limit. In 191 Pass 2 cases the rules could not establish an applicable minimum or prior quote. A missing comparison never implies a zero minimum. The 21 flags are review leads with no verified revenue or opportunity-accuracy claim.

## Draft review and held-out cases

Codex reviewed a fixed development sample of three threads per supported category, drawn in alphabetical class order with Python seed 20261219. The sample informed development. It contained 10 appropriate abstentions and eight drafts. Three drafts were usable, five needed edits and none was rejected. For example, the request to clarify raw-file rights helped, while the sofa placement reply missed a firm budget. The sample cannot estimate the quality of all 127 drafts.

The 14 new scenarios under `data/check2` were written and labeled after the rule freeze, before predictions. They use two examples per category with no shared creator names, brand names or detected duplicate conversations with the exports. The sole category miss was a discontinued project sent to review. All eight expected abstentions and all four annotated fee statuses matched. Two of six drafts were usable and four needed edits. A broad follow-up failed to repeat the pending room-size and accessibility questions.

The same coding assistant wrote and rated the new scenarios. They are small, synthetic, and simpler than the export. No human or external benchmark scores are available. A usable reply must be grounded, safe, specific to the creator and advance the request. An edit keeps the basic action and improves wording or missing details. Reject indicates an unsafe or substantially wrong premise. Withheld replies are assessed separately. Every rating includes a reason and a digest of the exact draft body.

## Reproduce

From the extracted `brand-inbox` directory with Python 3.10 or later, run the following commands.

```sh
python -m scripts.build_passes
python -m app.cli --provider fixture --input data/pass2/inputs.json --output arena-outputs/pass2.json
python scripts/evaluate.py --input data/pass2/inputs.json --labels data/pass2/labels.json --answers arena-outputs/pass2.json --reviews data/pass2/reviews.json
python -m app.cli --provider fixture --input data/check2/inputs.json --output arena-outputs/check2.json
python scripts/evaluate.py --input data/check2/inputs.json --labels data/check2/labels.json --answers arena-outputs/check2.json --reviews data/check2/reviews.json
python -m unittest discover -s tests -q
```

Each dataset folder includes current predictions and machine-readable metrics. The previous Pass 2 baseline uses `baseline_*` and previous Pass 1 outputs use `v2_*`. Omit review files when scoring changed drafts. Median analysis times across three local runs were 202 ms for Pass 2 and 482 ms combined, excluding interpreter startup, file loading and network time. See the README for provider configuration and request limits.
