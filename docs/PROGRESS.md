# Brand Inbox progress

Updated December 20, 2026.

## What works today

The [Reply in 5 minutes](http://127.0.0.1:8000/reply/) workflow classifies an incoming brand email or thread, extracts deal details as quotes from the source messages, and proposes an editable reply when one is appropriate. The timer starts at submission. The creator reviews, edits, and sends the reply from their own mail client.

- The Chrome side panel imports the open Gmail or Outlook Web message and any visible expanded replies when the creator clicks **Import open email**. The creator reviews the subject, sender roles, and dates before submitting it. The side panel also accepts highlighted text or pasted messages. [Chrome setup](../README.md#install-the-chrome-extension)
- The reply form offers **Analyze offline** and **Analyze online**. Online analysis makes one model attempt with a three-minute wait budget and returns a labeled offline result if the model is slow, unavailable, or returns an invalid answer. Tests cover switching modes, a simulated model stall, and a revenue-share content localization pitch. [Reply service](../app/quick_reply.py) · [Integration tests](../tests/test_agent.py)
- The inbox reviewer supports filtering and export. Shared checks verify brand-message citations, compare a documented creator minimum against eligible cash compensation, and withhold inappropriate drafts. [Input and output contract](IO_CONTRACT.md)

## Chrome installation and verification

Brand Inbox 0.1.0 was installed as an unpacked extension in Chrome on this machine. The loopback server is configured for that installation and is running in offline mode at [Brand Inbox](http://127.0.0.1:8000/).

The installed extension captured the Pine Trail synthetic email from a selected paragraph. It classified the message as an open paid opportunity, extracted the **$800 budget** and **one Instagram Reel**, and drafted a reply asking for proposed dates so the creator could check availability. Chrome displayed completion in **under one second**.

On a server restart, set `INBOX_EXTENSION_ID` to the ID on the Brand Inbox card at `chrome://extensions`. Use `INBOX_PROVIDER=fixture` for offline testing. In live mode, the server sends the submitted thread and creator profile to the configured model provider. [Chrome setup](../README.md#install-the-chrome-extension) · [Provider setup](../README.md#enable-online-analysis)

## Data and measured results

| Check | Result | Evidence |
| --- | --- | --- |
| Synthetic inbox | 541 imported conversations. The development split has 523. Pass 3 added 40 spam cases and 102 stalled deals. | [Pass 3 evaluation](PASS3.md) |
| Offline development refinement | 347/523 categories correct, up from 339/523. Paid opportunity and negotiation mix-ups fell from 58 to 52. | [Development metrics](../data/development/metrics.json) |
| Reserved offline regression | 30/30 categories correct, all eight stalls detected, and all ten spam drafts withheld. This set has already been reviewed and rerun. | [Reserved metrics](../data/heldout/metrics.json) |
| Adaption pilot | The initial run scored 9/21 categories. Reapplying revised policy to the same 19 cached model responses and two local blocks raised that to 16/21. Both annotated stalls were recovered in the replay. | [Policy replay answers](../arena/answers.json) |
| Quick reply offline benchmark | 14/14 cases passed through the HTTP endpoint. Eight drafted a reply and six correctly abstained. The December 20 recheck had a local median of 7.40 ms and a maximum of 22.35 ms. | [Synthetic inputs](../data/quick_reply/inputs.json) · [Reference checks](../data/quick_reply/labels.json) |
| Automated tests | 72 passed, including independent offline and online submissions and a revenue-share pitch regression. | [Test suite](../tests) |
| Chrome import fixtures | All six checks passed in Chrome Guest, including a same-day RFC example thread and a public Microsoft example with a synthetic reply. Version 0.3.1 corrects newest-first ordering when every message has a usable timestamp with an explicit offset. | [Browser fixtures](../tests/test_mail_import.mjs) · [RFC example](https://www.rfc-editor.org/rfc/rfc5322.html#appendix-A.2) · [Microsoft example](https://learn.microsoft.com/en-us/graph/api/message-get?view=graph-rest-1.0) |
| Focused draft review | All five scenario checks passed against the running app. Paid, localization revenue-share, and revised-term offers produced usable drafts. Waiting and unsafe conversations withheld drafts. Every populated deal term matched the referenced brand message. | Local report at `arena-outputs/quality-check/draft-review.json` |
| Live Adaption reply check | One uncached Qwen3.5-397B request returned a valid paid-opportunity draft in 37.16 seconds. The output met the scenario checks and used the online path. Adaption reported 1,716 prompt tokens and 2,522 completion tokens. | Local report at `arena-outputs/quality-check/adaption-live.json` |

The quick reply cases check classification, state, exact source quotes, response timing, and whether the reply addresses the latest question. The extension retest added coverage for the wording “Could you share availability?” Local run artifacts live under `arena-outputs/`.

## Remaining validation

- Check version 0.3.1 on signed-in Gmail and Outlook Web pages to confirm that current site markup matches the tested layouts. Reload the extension from `chrome://extensions`, then verify subject, sender, date, and thread order before analyzing.
- For a broader manual check, review draft usefulness and editing effort against additional redacted or public brand emails.
- Measure online analysis across more than one synthetic scenario before estimating typical latency and draft quality.
- Review ambiguous labels before tuning fraud rules. One pilot email labeled spam was a promotional pitch whose reference response was a polite decline.

## Reproduce the local checks

```powershell
python -X utf8 -m unittest discover -s tests -q
python -X utf8 -m scripts.benchmark_reply
```

Generate a local page with synthetic Gmail and Outlook Web layouts by running `node tests/test_mail_import.mjs`. Open the printed file URL in Chrome to see the import checks.
