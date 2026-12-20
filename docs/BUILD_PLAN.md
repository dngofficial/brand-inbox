# Build plan — confirmed free-form hackathon

**Confirmed:** No organizer-provided starter kit or official answers.json format. Generate original synthetic data. Any AI tools are allowed; $500 Adaption credits are available and use is encouraged. Real problem-solving is 25% of judge score, not 35%. Other rubric components are unknown. Arena may evaluate unseen emails but the interface is not confirmed.

## MVP
- Generate synthetic creator profiles, sample prior replies and varied deal threads using DATASET_GENERATION_PROMPT.md. Adaption is encouraged; the included deterministic local generator is a smoke baseline only.
- Normalize data and use full conversation + creator context to classify, prioritize, identify terms and recommend next action, then draft a grounded response.
- Provide a CLI with a documented internal contract, one result per thread, and JSON output. answers.json is our chosen default filename, not an organizer specification.
- Display a sortable, filterable dashboard with original thread, inferred terms, evidence and editable draft.
- Evaluate on independent held-out scenarios and disclose all AI usage. No automatic sending.

## Suggested sprint allocation (not judging weights)
| Time share | Work |
|---|---|
| 20% | Generate/validate diverse dataset and separate labels, verify sponsor access |
| 30% | Integrate actual AI provider, design structured extraction/reply prompt |
| 20% | Improve CLI, schema validation, failure handling and review UI |
| 20% | Independent evaluation, improve weak cases and record genuine usage |
| 10% | Final demo, documentation and submission |

## Credit strategy
Verify what the sponsor credits support before spending. Use Adaption for generated data and, where supported, inference or evaluation. Run a tiny canary batch first; scale by need, record actual cost/model settings, prefer a single structured inference call per thread, and keep a budget buffer. If a separate inference provider is required, document exactly why and what Adaption contributed. Do not invent SDKs/endpoints or claim usage that did not occur.

## Priority of implementation
1. Run locally and generate sample answers.json now.
2. Generate original development + independent holdout data through Adaption if supported. Keep labels separate.
3. Integrate model provider and validate the structured output against the contract.
4. Check quality on unseen variants and measure draft usefulness using a human rubric.
5. Demonstrate real contextual decisions (e.g. not overcommitting to unclear usage rights and not forgetting a stalled deal).

Skip Gmail OAuth, real sending, production databases, multi-agent negotiation, fine-tuning or complex infrastructure unless clearly necessary. The overall goal is a reliably runnable agent and a persuasive product demo.
