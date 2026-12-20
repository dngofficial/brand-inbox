# Brand Inbox | First Adaption export

**December 19, 2026 · Archived v2 offline evaluation**

The [Pass 2 report](PASS2.md) covers the current application. The historical scores below use the saved v2 outputs. Unprefixed answers, reviews and metrics in the same folders have been refreshed for the current version.

The application imported **199 of 203** records and identified **20 possible fee discussions**. The review queue is useful for finding cash gaps. Drafts still need close editing, especially where a sender has already answered a question. No email was sent.

All reported predictions come from deterministic Python rules with local safety checks. The model adapters were tested against local HTTP responses. There was no live model call, sponsor inference spend, human scoring or Arena run. The supplied quality score, grade, percentile and diversity score describe the dataset. None entered the agent, evaluator or results below.

## Import audit

The original synthetic export is preserved byte for byte as `data/adaption/source.json`. Its SHA-256 is `2dff593eb574fc821a53952d88610b2ffbf998aad4bf8de2147f8e83ef5ffbf0`. The one-based audit in `data/adaption/audit.json` lists source rows, old and new IDs, changes and errors. All 199 usable rows required at least timestamp normalization.

| Source rows | Disposition |
|---|---|
| 197 structurally standard pairs | Retained after basic decoding and normalization, including a fenced completion in row 32 |
| 20 | Wrapped a singleton label object in a list |
| 81 | Escaped inner nickname quotes on a standalone creator name line |
| 6 and 175 | Excluded requests for unrelated lists of fictional companies |
| 39 | Excluded meeting notes |
| 51 | Excluded general partnership advice |

The 199 input threads have 199 matching labels and 108 evaluation dates. The importer reassigned 81 reused thread IDs and 100 conflicting creator IDs, then updated the corresponding links. These counts overlap. IDs alone would merge unrelated work. There are 199 normalized profiles, 133 distinct creator names and 175 distinct brand names.

The importer also converted 167 preference strings, 167 restriction strings and 31 integer reference budgets. It used sender evidence to recognize reversed chat roles in rows 68 and 102. In 85 rows the importer relied on the export convention that user is inbound and assistant is the creator. The audit flags each assumption for review. Input files exclude reference replies, terms and labels.

## Fee decisions

The comparison checks guaranteed brand cash against explicit creator evidence. It treats the same unqualified dollar symbol as comparable within one conversation and never converts currencies. Currency, quantity, conditions, prior quotes and rights still deserve review. An unrecognized minimum is unknown. Gift values, performance bonuses and hypothetical fees for additional work do not fill a shortfall.

| Comparison | Below | Open for discussion | Other cases below |
|---|---:|---:|---:|
| Explicit minimum | 7 | 4 | 3 |
| Prior creator quote without a recognized minimum | 20 | 16 | 4 |

The seven other cases have a constraint such as a firm cap, an earlier concession or a closed conversation. The fee comparison remains visible. These 20 flags are leads for a reviewer. The export has no verified opportunity labels and there is no measured revenue recovery.

- **EcoGlow Skincare** offered $1,200 for a Reel and two Stories. A $2,500 minimum per Reel implies a gap of at least $1,300 for this package. Additional Stories and newsletter rights have no assigned price.
- **PointsPlus** offered $1,200 against a quoted $2,000. The $800 difference is a discussion point. A binding floor was never established.
- **EcoStep Sneakers** offered $3,000 against a profile minimum of $2,500 per Reel for two Reels. The creator indicated that the amount worked for the deliverables. The assistant holds the draft for a person to reconcile that message with the profile.

## Classification

Adaption is development data. Negotiation accounts for 170 of 199 labels. Predicting negotiation on every row would get **85.4% accuracy** and about **0.184 macro F1** over the five supported categories. The current rules have **65.8% accuracy** (131/199), **0.391 macro F1** and **72.4% priority agreement** (144/199). The baseline misses many declines and flags 43 cases for review where the reference marks only 11. Some source labels favor negotiation when the assistant declines to draft because of a potential conflict.

A final set of 21 newly authored scenarios was labeled after freezing the inference code and before running it. It contains three cases per class. This set returned **20/21** categories, **19/21** priorities and **0.951 macro F1**. A cancelled regatta was marked for review instead of decline. The sample is small and its wording is simpler than the export.

| Category | Export support | Predicted | Precision | Recall | F1 | Final precision | Final recall | Final F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Paid opportunity | 3 | 10 | 20.0% | 66.7% | 0.308 | 100% | 100% | 1.000 |
| Gifting | 4 | 10 | 20.0% | 50.0% | 0.286 | 100% | 100% | 1.000 |
| Negotiation | 170 | 127 | 93.7% | 70.0% | 0.801 | 100% | 100% | 1.000 |
| Follow-up | 0 | 4 | 0% | — | — | 100% | 100% | 1.000 |
| Decline | 11 | 5 | 60.0% | 27.3% | 0.375 | 100% | 66.7% | 0.800 |
| Needs review | 11 | 43 | 11.6% | 45.5% | 0.185 | 75.0% | 100% | 0.857 |
| Spam | 0 | 0 | — | — | — | 100% | 100% | 1.000 |

Precision is correct predictions divided by predictions for the class. Recall divides by reference support. Each supported class has equal weight in macro F1. Dashes mark undefined values or unsupported F1. The four follow-up predictions count as errors against these labels. The export cannot establish follow-up or spam recall.

## Commercial terms

A strict match compares known reference values after normalizing whitespace and case. Null or explicitly unknown reference values are excluded. Additional predictions for those fields are listed separately. The simple-fee subset accepts a single numeric amount with optional currency, commas, decimals and a thousands suffix. If the reference specifies a currency, the prediction must agree. An unspecified unit cannot verify currency.

| Field | Export matches / known | Additional on unknown | Final matches / known |
|---|---:|---:|---:|
| Budget | 41 / 179 | 6 | 6 / 6 |
| Deliverables | 12 / 192 | 3 | 5 / 11 |
| Timeline | 2 / 145 | 3 | 1 / 1 |
| Usage rights | 0 / 77 | 1 | 1 / 3 |
| Exclusivity | 0 / 48 | 1 | 1 / 1 |
| **All fields** | **55 / 641 (8.6%)** | **14** | **14 / 22 (63.6%)** |
| Simple numeric fee subset | 72 / 88 (81.8%) | — | 6 / 6 |
| Populated quotes verified in the cited brand message | 420 / 420 | — | 14 / 14 |

Literal support checks where text came from. It cannot establish completeness or whether the quote is still current. The low exact score reflects both genuine omissions and a mismatch between literal quotes and reference summaries. For GreenThread Apparel the label mixes the $3,200 offer and $3,800 creator counter. The output quotes only the brand amount. For Lumina Gems the rules missed a $2,500 licensing extension. In the final set, uncommon work such as ink drawings and streaming terms was often missed. The five final cases annotated for fee comparison status all matched, including two below-rate cases. This is a small check on the calculation logic.

## Draft usefulness and fresh cases

Codex authored and provisionally rated the extra synthetic examples. The tests check that the export and all three new sets share no normalized creator names, brand names or identical full conversation texts across sets. These are independent inputs with the same author and reviewer. They are not an external benchmark. First runs used different versions of the rules. No averages across runs are reported.

| Set and run | Categories correct | Macro F1 | Terms matched | Required abstentions met | Usable / edit / reject |
|---|---:|---:|---:|---:|---:|
| 21 in data/blind, first run | 18 / 21 | 0.854 | 21 / 29 | 9 / 11 | 3 / 7 / 2 |
| Same 21 after fixes | 20 / 21 | 0.951 | 21 / 29 | 11 / 11 | 3 / 7 / 0 |
| 14 in data/unseen, first run | 12 / 14 | 0.852 | 11 / 16 | 6 / 7 | 3 / 3 / 2 |
| Same 14 after fixes | 13 / 14 | 0.924 | 11 / 16 | 7 / 7 | 3 / 4 / 0 |
| **21 in data/final, frozen first run** | **20 / 21** | **0.951** | **14 / 22** | **11 / 11** | **2 / 7 / 1** |

The first two batches exposed an optional sample treated as paid work, a gift-card code scam, a product restriction and an adjective misread as a video format. Their first predictions, reviews and metrics remain under `first_*`. Retests are regression results. On the final set the assistant correctly withheld all 11 required replies. Of ten generated drafts only two were usable unchanged. Seven needed edits, often to repeat a specific unanswered question. One redundantly asked for separate pricing after the sender had already requested it.

The Adaption run generated 151 drafts. A fixed development sample of 12 threads initially contained 11 drafts, of which three were usable, six needed editing and two were unsuitable. Those two cases involved an unseen amendment and a logo placement conflict. The updated rules withheld both. The original sample is preserved in `data/adaption/initial_draft_sample.json`. The current sample has three abstentions and nine drafts, three usable and six needing edits. The sample was used during development and cannot estimate overall usefulness.

**Review rubric.** A usable draft is factually grounded, appropriate to the creator, concise, safe and advances the current request. Edit means the basic action helps but wording or missing context requires a change. Reject means an unsafe or substantially incorrect premise. Abstentions are rated separately as correct or a missed reply. Each rating includes a reason and SHA-256 of the draft body. Obtain fresh human ratings before making claims about creator satisfaction.

## Rescore the archived predictions

```sh
python scripts/evaluate.py --input data/adaption/inputs.json --labels data/adaption/labels.json --answers data/adaption/v2_answers.json --reviews data/adaption/v2_reviews.json
python scripts/evaluate.py --input data/final/inputs.json --labels data/final/labels.json --answers data/final/v2_answers.json --reviews data/final/v2_reviews.json
```

Each directory contains inputs, labels, answers, reviews and machine-readable metrics. Run the same evaluator on a new provider output without `--reviews` until that output is assessed. The evaluator joins by thread ID, lists missing and extra IDs and counts missing responses against agreement. The README includes the import command and a two-thread live provider setup.

Local observations for one offline run were about 252 ms for 199 threads and 16 ms for the final 21. These exclude interpreter startup, file I/O and networking. Earlier starter checks remain available in the repository. The 24 templated examples passed all categories. The older 30-case regression set scored 23/30 categories, 27/30 priorities and 0.791 macro F1. Files under `examples/first_pass_*` document that earlier build.

For a stronger external evaluation, reserve previously unseen creator and brand groups from future data before tuning. A human reviewer should adjudicate ambiguous labels and rate drafts without seeing the provider identity. Report export passes separately and keep the majority baseline visible.
