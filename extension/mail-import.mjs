// Chrome serializes this function for activeTab injection, so its helpers stay inside it.
export function readOpenEmail(doc = document, host = location.hostname) {
  const outlookHosts = ["outlook.live.com", "outlook.office.com", "outlook.office365.com", "outlook.cloud.microsoft"];
  const gmail = host === "mail.google.com";
  if (!gmail && !outlookHosts.includes(host)) return { error: "Open a message in Gmail or Outlook Web." };

  const visible = (node) => node && node.getClientRects().length > 0
    && !node.closest('[hidden], [aria-hidden="true"]');
  const find = (root, selectors, exclude) => {
    if (!root) return null;
    for (const selector of selectors.split(", ")) {
      const match = [...root.querySelectorAll(selector)].find((node) => visible(node) && !exclude?.contains(node));
      if (match) return match;
    }
    return null;
  };
  const text = (node) => (node?.innerText ?? "").trim();
  const editable = '[contenteditable="true"], [role="textbox"]';
  const quoteSelector = gmail ? ".gmail_quote, blockquote[type=cite]" : "#divRplyFwdMsg, blockquote[type=cite]";
  const bodyText = (node) => {
    let value = text(node);
    for (const quote of node.querySelectorAll(quoteSelector)) {
      const quotedText = visible(quote) && text(quote);
      if (quotedText) {
        const position = value.lastIndexOf(quotedText);
        if (position >= 0) value = value.slice(0, position).trimEnd();
      }
    }
    return value;
  };

  function dateFor(raw) {
    const months = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
    const iso = /\b(\d{4})-(\d{2})-(\d{2})\b/.exec(raw) || /^(\d{4})-(\d{2})-(\d{2})T/.exec(raw);
    const english = /\b([a-z]{3,9})\s+(\d{1,2}),?\s+(\d{4})\b/i.exec(raw);
    const reversed = /\b(\d{1,2})\s+([a-z]{3,9})\s+(\d{4})\b/i.exec(raw);
    const numeric = /\b(\d{1,2})\/(\d{1,2})\/(\d{4})\b/.exec(raw);
    let year, month, day;
    if (iso) {
      [year, month, day] = iso.slice(1).map(Number);
    } else if (english || reversed) {
      year = Number((english || reversed)[3]);
      month = months.indexOf((english ? english[1] : reversed[2]).slice(0, 3).toLowerCase()) + 1;
      day = Number(english ? english[2] : reversed[1]);
    } else if (numeric) {
      const [, first, second, stampedYear] = numeric.map(Number);
      year = stampedYear;
      if (first > 12) [month, day] = [second, first];
      else if (second > 12 || first === second || doc.documentElement.lang.toLowerCase() === "en-us") {
        [month, day] = [first, second];
      }
    }
    if (!year || !month || !day) return "";
    const date = new Date(Date.UTC(year, month - 1, day));
    if (date.getUTCFullYear() !== year || date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) return "";
    return date.toISOString().slice(0, 10);
  }

  const pane = gmail
    ? find(doc, '[role="main"]')
    : find(doc, '#ConversationReadingPaneContainer, [data-app-section="MailReadCompose"]');
  if (!pane) return { error: "Open a message in the reading pane and try again." };
  const bodySelector = gmail
    ? ".adn .a3s, [data-message-id] .a3s"
    : '[data-olk-copy-source="MessageBody"], [data-testid="message-body"], [aria-label="Message body"]';
  const nodes = [...pane.querySelectorAll(bodySelector)]
    .filter((node) => visible(node) && !node.closest(editable));
  const bodies = nodes.filter((node) => !nodes.some((other) => other !== node && other.contains(node)));
  const subjectSelectors = gmail ? "h2.hP"
    : '[data-testid="reading-pane-subject"], [data-testid="message-subject"], h1, h2, [role="heading"][aria-level="1"]';
  const subjectNodes = subjectSelectors.split(", ").flatMap((selector) => [...pane.querySelectorAll(selector)]);
  const subject = text(subjectNodes.find((node) => visible(node) && !bodies.some((body) => body.contains(node)))).slice(0, 500);
  const senderSelector = gmail
    ? ".gD[email], .gD"
    : '[data-testid="message-sender"], [data-olk-copy-source="MessageFrom"], [aria-label^="From:"]';
  const timeSelector = gmail ? "time[datetime], .g3[title], .g3"
    : 'time[datetime], [data-testid="message-timestamp"], [data-testid="message-date"]';
  const messages = [];
  for (const node of bodies) {
    const body = bodyText(node);
    if (!body) continue;
    let sender, stamp;
    let card = gmail ? node.closest(".adn") || node.closest("[data-message-id]") : node.parentElement;
    // Use a bounded per-message ancestor. A neighboring message must not supply metadata.
    while (card && !bodies.some((other) => other !== node && card.contains(other))) {
      sender ||= find(card, senderSelector, node);
      stamp ||= find(card, timeSelector, node);
      if (gmail || (sender && stamp) || card === pane) break;
      card = card.parentElement;
    }
    const emailText = [
      sender?.getAttribute("email"), sender?.getAttribute("data-email"), sender?.getAttribute("title"),
      sender?.getAttribute("aria-label"), sender?.querySelector('a[href^="mailto:"]')?.getAttribute("href")
    ].filter(Boolean).join(" ");
    const address = emailText.match(/[^\s<>:,;]+@[^\s<>:,;?]+/u)?.[0] || "";
    const name = (sender?.getAttribute("name") || text(sender)).replace(/^From:\s*/i, "").replace(/\s+/g, " ").slice(0, 500);
    const timestamp = stamp?.getAttribute("datetime") || stamp?.getAttribute("title") || text(stamp);
    messages.push({ body, sender: name, address, date: dateFor(timestamp), timestamp });
  }
  if (!messages.length) return { error: "No readable message is open. Expand it or use Capture selection." };

  // Same-day replies can appear newest first. Only reorder when every timestamp includes an explicit offset.
  const offsetTimestamp = /(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})|\s[+-]\d{4})$/i;
  const times = messages.map(({ timestamp }) =>
    offsetTimestamp.test(timestamp.trim()) ? Date.parse(timestamp) : NaN
  );
  if (times.every(Number.isFinite)) {
    const chronological = messages.map((message, index) => ({ message, time: times[index] }))
      .sort((first, second) => first.time - second.time)
      .map(({ message }) => message);
    return { subject, messages: chronological };
  }
  return { subject, messages };
}
