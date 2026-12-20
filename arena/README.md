# Brand Inbox Arena results

[answers.json](answers.json) contains 21 decisions for our synthetic Reply in 5 minutes pilot. It uses [Brand Inbox JSON v1.0](../docs/IO_CONTRACT.md), the team-defined format used for this project.

The pilot ran on Adaption Chat Completions with Qwen3.5-397B. The submitted artifact was regenerated through the app's CLI analysis path with 19 cached Adaption completions revalidated by current policy and two requests blocked by local safety checks. The replay made zero provider requests. It matched 16 of 21 categories and both annotated stalls on the project's synthetic references. These figures are local evaluation results. [Pilot provenance](../docs/PROGRESS.md#data-and-measured-results)

To produce a fresh batch in the same format, follow [provider setup](../README.md#enable-online-analysis) and pass your normalized synthetic input file to the CLI.

```sh
python -m app.cli --provider adaption --model qwen3.5-397b --input synthetic-inputs.json --output arena/answers.json
```
