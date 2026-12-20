# AI tools and provenance

Implementation session began December 18, 2026 (New York). Project conventions, data sources and costs are recorded separately.

| Tool | Actual contribution | Verification and spend |
|---|---|---|
| ChatGPT, earlier starter | Architecture, Python scaffold, seven demo threads, 24-case generator, tests and dataset-generation prompt as attributed in the starter | Supplied in the user archive. Original model and chat cost unavailable. |
| OpenAI Codex in ChatGPT Work Mode | Implemented provider transport, prompt, schema validation, safety checks, importer, CLI, dashboard, test suite, standalone demo and evaluation. Authored the earlier 30 synthetic scenarios and three separate sets of 21, 14 and 21 cases. Normalized the first export, implemented compensation checks, examined failures and performed provisional qualitative draft reviews. | Executed tests, read official documentation and inspected browser output. No separate chat charge measured. No human reviewer scores. |
| Adaption Adaptive Data | The team supplied the first creator_email_management export of 203 records, along with four analytics images. The generation request was for about 200 rows. Used 199 labeled threads as development data. | The export and analytics came from the user. The generation model, prompt version and credit usage are unknown. No second job was submitted by this implementation. |
| Adaption Chat Completions | Implemented HTTPS adapter with configurable direct model, default qwen3.5-397b | Local protocol tests only. No live inference request or sponsor credit use by this implementation. |
| OpenAI Chat Completions | Alternative HTTPS adapter with configurable direct model, default gpt-4.1-mini | Local protocol tests only. No paid API requests by this implementation. |

## Submission update · December 20, 2026

- The team ran a two-thread Adaption canary and a 21-thread pilot on synthetic email using Qwen3.5-397B. The policy replay used the same cached pilot responses and local blocks. Usage logs record calls and tokens. They contain no provider-reported dollar cost. [Pilot summary](PROGRESS.md#data-and-measured-results)
- Codex added the draft-only reply form, Chrome side panel imports, per-email analysis mode, and an offline regression for content localization proposals. It drafted the Devpost copy, scripted the Chrome Guest walkthrough, and wrote the subtitles. The recording shows the web app processing fictional cases through the offline HTTP API. FFmpeg encodes the recording without an audio track.

Python, unittest, HTTP test doubles, the deterministic fixture rules, Node syntax checking and Qt WebEngine browser checks are non-AI tools. The library for live calls is Python's standard HTTP client. No unofficial SDK or inferred endpoint is used.

## Pass 2 update · December 19, 2026

- The team supplied a second Adaption export of 200 synthetic cases and five analytics images. The original JSON is preserved as `data/pass2/source.json`. The provider's generation model and credit usage were unavailable. The implementation submitted no data generation requests.
- OpenAI Codex adapted the importer, checked duplicate conversations and cross-file IDs, separated answers embedded in the input, and joined sibling reference fields. Codex revised the system prompt, local checks and offline rules after measuring the initial baseline. It added pass selection to the reviewer, tested editing and export in Qt WebEngine, and verified CLI replay with Python unittest.
- Codex authored 14 additional synthetic scenarios and their labels after the rule freeze. It performed provisional qualitative reviews of all 14 cases and 18 sampled Pass 2 cases, with the same author and reviewer. Reviews and metrics are stored alongside the inputs. No fine-tuning or supervised training was performed. No live API calls or sponsor charges were initiated by the app during this evaluation.

## Data and billing

- The seven demo cases and seed-42 fixture inputs are local. The 30-case set uses new fictional creators, brands and scenarios. Its provisional labels were written separately from runtime input by the same coding assistant. They have no human adjudication. The earlier 200-row local volume test reused templates. The later 203-row export is preserved separately in data/adaption/source.json. The Adaption quality, diversity, grade and percentile graphics describe synthetic data only. No reference reply or evaluation metric is used for inference.
- The team reported $500 in sponsor credits. Neither the remaining balance nor the billing eligibility of a particular API key was verified. Check account pricing before scaling. Never infer debited credits from the allocation.
- Record provider, model ID, batch ID, date, source prompt version, requested and returned row counts, manual review status, usage reports and billed credits after live runs. Use the provider ledger for actual billing. CLI statistics count attempted calls including retries, returned token totals, cache hits, blocks and available cost reports. Missing reports can leave billed work unaccounted for.
- Live inference transmits the selected creator profile, examples, thread, preliminary fee check, evaluation date, system prompt and schema to the configured provider. Requests set store=false. This setting does not establish zero logging or a retention guarantee. Use synthetic data and review applicable provider terms before using private messages. No direct mail or attachment access.

## Provider references consulted

- [Adaption Chat Completions HTTP reference](https://docs.adaptionlabs.ai/api/resources/chat/subresources/completions/methods/create/) covers bearer authentication, the endpoint, strict schemas, storage options and response fields.
- [Adaption model catalog and credit rates](https://docs.adaptionlabs.ai/inference-stacks/models/), [key setup and optional SDK](https://docs.adaptionlabs.ai/introduction/getting-started) and [invented dataset downloads](https://docs.adaptionlabs.ai/adaptive-data/invent-a-dataset).
- [OpenAI Chat Completions HTTP reference](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create), [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat) and [GPT-4.1 mini](https://developers.openai.com/api/docs/models/gpt-4.1-mini).

## Pass 3 update · December 19, 2026

The team supplied an Adaption ZIP with creator_email_spam_triage.json and creator_brand_deal_followups.json, each with 40 source rows, plus analytics. Both original JSON files are retained unchanged as source.json under their respective Pass 3 directories. Analytics files are archived separately and never used as features, labels or performance evidence. Generation model, exact generation cost and remaining credit balance are unknown.

OpenAI Codex implemented the roster importer, provenance mapping, local risk checks, structured prompt changes, follow-up logic, splits, state metrics, tests and dashboard changes. Codex wrote 12 fictional controls and provisionally rated the 30 held-out decisions. Adaption provided the other 18 held-out examples. The development and held-out files are separate. The dashboard includes all 541 accepted Adaption examples for review. No training, fine-tuning, new generation job or paid inference was initiated. All scores came from the deterministic fixture and local safety layer. Live credentials were unavailable. Mocked HTTP tests covered both provider integrations. Python, Node syntax checks and Qt WebEngine were used to validate the release.
