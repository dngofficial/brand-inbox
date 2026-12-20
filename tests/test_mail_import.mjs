import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const importer = readFileSync(new URL("../extension/mail-import.mjs", import.meta.url), "utf8");
const cases = [
  {
    name: "Gmail imports expanded messages and skips collapsed and quoted text",
    host: "mail.google.com",
    html: `<main role="main">
      <h2 class="hP">Trail partnership</h2>
      <article class="adn"><span class="gD" email="partner@example.test">Pine Trail</span>
        <span class="g3" title="Tue, Dec 15, 2026, 10:00 AM"></span>
        <div class="a3s"><p>Can we book one Reel for $800?</p>
          <div class="gmail_quote">Older unrelated terms</div></div>
      </article>
      <article class="adn" style="display:none"><div class="a3s">Collapsed reply</div></article>
      <article class="adn"><span class="gD" email="creator@example.test">Creator</span>
        <time datetime="2026-12-16T09:00:00-05:00">Wednesday</time>
        <div class="a3s">What are the dates?</div>
      </article>
    </main>`,
    expected: {
      subject: "Trail partnership",
      messages: [
        { body: "Can we book one Reel for $800?", sender: "Pine Trail", address: "partner@example.test", date: "2026-12-15", timestamp: "Tue, Dec 15, 2026, 10:00 AM" },
        { body: "What are the dates?", sender: "Creator", address: "creator@example.test", date: "2026-12-16", timestamp: "2026-12-16T09:00:00-05:00" }
      ]
    }
  },
  {
    name: "Outlook scopes metadata to each message and leaves ambiguous dates blank",
    host: "outlook.office.com",
    html: `<div data-testid="message-body">Inbox preview</div>
      <main id="ConversationReadingPaneContainer">
        <h1>Spring campaign</h1>
        <article><time datetime="2026-12-16">Wednesday</time>
          <div><span data-olk-copy-source="MessageFrom" title="Brand &lt;brand@example.test&gt;">Brand</span>
            <div data-olk-copy-source="MessageBody"><div data-testid="message-body">Thanks!</div></div>
          </div>
        </article>
        <article><span data-testid="message-timestamp">12/11/2026</span>
          <div data-olk-copy-source="MessageBody">Thanks!</div>
        </article>
        <div role="textbox"><div data-testid="message-body">Unsent reply</div></div>
      </main>`,
    expected: {
      subject: "Spring campaign",
      messages: [
        { body: "Thanks!", sender: "Brand", address: "brand@example.test", date: "2026-12-16", timestamp: "2026-12-16" },
        { body: "Thanks!", sender: "", address: "", date: "", timestamp: "12/11/2026" }
      ]
    }
  },
  {
    name: "Outlook compose-only view does not import a draft",
    host: "outlook.live.com",
    html: '<main data-app-section="MailReadCompose"><div contenteditable="true"><div data-testid="message-body">Draft</div></div></main>',
    expected: { error: "No readable message is open. Expand it or use Capture selection." }
  },
  {
    name: "Other sites are rejected",
    host: "example.test",
    html: '<main role="main"><div class="adn"><div class="a3s">Unrelated text</div></div></main>',
    expected: { error: "Open a message in Gmail or Outlook Web." }
  },
  {
    // Header values from https://www.rfc-editor.org/rfc/rfc5322.html#appendix-A.2
    name: "Gmail imports a public RFC thread with three same-day messages in order",
    host: "mail.google.com",
    html: `<main role="main"><h2 class="hP">Saying Hello</h2>
      <article class="adn"><span class="gD" email="jdoe@machine.example">John Doe</span>
        <span class="g3" title="Fri, 21 Nov 1997 09:55:06 -0600"></span><div class="a3s">Hello, Mary.</div></article>
      <article class="adn"><span class="gD" email="mary@example.net">Mary Smith</span>
        <span class="g3" title="Fri, 21 Nov 1997 10:01:10 -0600"></span><div class="a3s">Hello, John.</div></article>
      <article class="adn"><span class="gD" email="jdoe@machine.example">John Doe</span>
        <span class="g3" title="Fri, 21 Nov 1997 11:00:00 -0600"></span><div class="a3s">Good to hear from you.</div></article>
    </main>`,
    expected: {
      subject: "Saying Hello",
      messages: [
        { body: "Hello, Mary.", sender: "John Doe", address: "jdoe@machine.example", date: "1997-11-21", timestamp: "Fri, 21 Nov 1997 09:55:06 -0600" },
        { body: "Hello, John.", sender: "Mary Smith", address: "mary@example.net", date: "1997-11-21", timestamp: "Fri, 21 Nov 1997 10:01:10 -0600" },
        { body: "Good to hear from you.", sender: "John Doe", address: "jdoe@machine.example", date: "1997-11-21", timestamp: "Fri, 21 Nov 1997 11:00:00 -0600" }
      ]
    }
  },
  {
    // First message from Microsoft Learn's Get message example. The reply is synthetic.
    // https://learn.microsoft.com/en-us/graph/api/message-get?view=graph-rest-1.0
    name: "Outlook imports a public Graph example and orders a same-day reply by timestamp",
    host: "outlook.office.com",
    html: `<main id="ConversationReadingPaneContainer"><h1>9/9/2018: concert</h1>
      <article><span data-testid="message-sender" data-email="AlexW@contoso.com">Alex Wilber</span>
        <time datetime="2018-09-09T07:20:00Z">September 9</time>
        <div data-olk-copy-source="MessageBody">Thanks for confirming.</div></article>
      <article><span data-testid="message-sender" data-email="adelev@contoso.com">Adele Vance</span>
        <time datetime="2018-09-09T03:15:06Z">September 9</time>
        <div data-olk-copy-source="MessageBody">The group represents Nevada.</div></article>
    </main>`,
    expected: {
      subject: "9/9/2018: concert",
      messages: [
        { body: "The group represents Nevada.", sender: "Adele Vance", address: "adelev@contoso.com", date: "2018-09-09", timestamp: "2018-09-09T03:15:06Z" },
        { body: "Thanks for confirming.", sender: "Alex Wilber", address: "AlexW@contoso.com", date: "2018-09-09", timestamp: "2018-09-09T07:20:00Z" }
      ]
    }
  }
];

const directory = mkdtempSync(join(tmpdir(), "brand-inbox-import-"));
const page = join(directory, "test.html");
writeFileSync(page, `<!doctype html><html lang="en"><meta charset="utf-8">
  <title>Brand Inbox mail import tests</title>
  <h1>Brand Inbox mail import tests</h1>
  <main id="fixture"></main><pre id="result"></pre>
  <script type="module">
    ${importer}
    const fixture = document.getElementById("fixture");
    const results = ${JSON.stringify(cases)}.map(({ name, html, host, expected }) => {
      fixture.innerHTML = html;
      const actual = readOpenEmail(document, host);
      return JSON.stringify(actual) === JSON.stringify(expected)
        ? "PASS " + name : "FAIL " + name + "\\n" + JSON.stringify(actual);
    });
    fixture.replaceChildren();
    document.getElementById("result").textContent = results.join("\\n");
  </script>`);
console.log(pathToFileURL(page).href);
