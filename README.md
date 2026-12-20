# Brand Inbox

**Reply in 5 minutes.** Classify inbound brand email, extract deal terms with source quotes, and draft a reply for the creator to review and send. Brand Inbox runs locally in a browser or as an unpacked Chrome extension.

[Try the offline demo](https://dngofficial.github.io/brand-inbox/)

## Try it in your browser

Install Python 3.10 or newer, extract or clone the project, and open a terminal in the folder containing this README. The app uses the Python standard library.

```sh
python -m app.server
```

Open [Reply in 5 minutes](http://127.0.0.1:8000/reply/). Enter a subject and paste this fictional email into the message field.

> Hi! We're planning a paid winter campaign for a hiking backpack. Would you be interested in creating one Instagram Reel? Our budget is $800. Could you share availability?

Click **Analyze offline**. The result includes the paid opportunity classification, the $800 budget, one Instagram Reel, and a draft that asks about dates. The [sample inbox](http://127.0.0.1:8000/) also has seven fictional conversations to explore.

On Windows, use `py -3` in place of `python` if needed. The server uses port 8000. Stop it with Ctrl+C in the terminal where it started. Keep one instance running.

## Install the Chrome extension

<img src="docs/images/chrome-extension.png" alt="Brand Inbox Chrome side panel classifying a revenue-share pitch as an open negotiation and showing an editable reply about the revenue split, channel ownership, and content rights" width="840">

*Chrome extension analysis of a revenue-share pitch. The source email and sender details are covered.* [View full-size screenshot](docs/images/chrome-extension.png)

1. In Chrome 116 or newer, open `chrome://extensions`. Turn on **Developer mode**, choose **Load unpacked**, and select the project's `extension` folder.
2. Copy the extension ID shown on the Brand Inbox card. In PowerShell, start the server from the project folder with that ID.

   ```powershell
   $env:INBOX_EXTENSION_ID = "paste-your-extension-id-here"
   $env:INBOX_PROVIDER = "fixture"
   python -m app.server
   ```

   On macOS or Linux, run `INBOX_EXTENSION_ID=your-extension-id INBOX_PROVIDER=fixture python -m app.server`.
3. Open a message in Gmail or Outlook Web. Expand any replies you want the app to read. Click **Brand Inbox** in the Chrome toolbar, then click **Import open email**. If the layout requires manual capture, use **Capture selection** or paste the text.
4. Review the subject, sender roles, dates, and message order. Click **Analyze offline**, then review and edit the draft before copying it back to webmail.

If the panel asks you to set `INBOX_EXTENSION_ID`, restart the server with the exact ID on your Chrome extension card. After updating the extension files, click **Reload** on that card and reopen the panel.

## Enable online analysis

Set one provider and its API key in the terminal that starts the local server. For example, in PowerShell:

```powershell
$env:ADAPTION_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Adaption key" -AsSecureString)).Password
$env:INBOX_PROVIDER = "adaption"
python -m app.server
```

Keep the extension ID set if you use Chrome. For OpenAI, set `OPENAI_API_KEY` and use `INBOX_PROVIDER=openai`. Use `INBOX_MODEL` to override the configured default model. Enter credentials locally and keep them out of source files.

Reopen the panel or refresh the browser form. **Analyze online** sends the reviewed conversation and creator profile to the named provider. One model attempt gets up to three minutes, then the app returns a labeled offline result if the model is slow, unavailable, or returns an invalid answer. **Analyze offline** uses local rules and remains available with a live provider configured.

## Verify and inspect

```sh
python -m unittest discover -s tests -q
python -m scripts.benchmark_reply
python -m app.cli --provider fixture --input data/canary.json --output arena-outputs/canary.json
```

The 14-case reply benchmark uses fictional threads and checks classification, exact term evidence, draft behavior, and elapsed time from submission. Historical evaluations, live pilot results, and remaining checks are recorded separately. The extension reads the active webmail tab on request. The creator controls sending and commitments. [Progress and validation](docs/PROGRESS.md)

## For judges

- [AI tool disclosure](docs/AI_TOOLS.md)
- [Adaption Arena answers](arena/answers.json) and [run provenance](arena/README.md)
- [Input and output contract](docs/IO_CONTRACT.md) and [evaluation methodology](docs/PASS3.md)

The [standalone sample](Brand_Inbox_Demo.html) opens directly in a browser. Rebuild it with `python -m scripts.build_demo`, or use `--all-passes` for the 541-thread reviewer snapshot.

### Host the sample on GitHub Pages

Set the repository's **Settings → Pages → Source** to **GitHub Actions**, then run **Deploy offline demo to GitHub Pages** from the Actions tab on the default branch. The workflow also runs on pushes to the default branch. The Pages site contains the interactive reviewer for seven fictional emails. It runs entirely in the browser. Use the local app for analyzing new email. [Pages setup](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
