const snapshot = document.querySelector("#snapshot");
const $ = selector => document.querySelector(selector);
const filter = $("#filter"), inbox = $("#inbox"), detail = $("#detail"), run = $("#refresh");
let payload, selected, provider, batch = 0;
const edits = new Map();
const nice = value => value[0].toUpperCase() + value.slice(1).replace(/_/g, " ");
const date = value => new Date(value+"T00:00:00Z").toLocaleDateString("en-US",
  {month:"short", day:"numeric", timeZone:"UTC"});
function days(t) {
  return Math.floor((Date.parse(t.as_of)-Date.parse(t.messages[t.messages.length-1].sent_at))/86400000);
}
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function box(cls, ...nodes) {
  const node = el("div", null, cls);
  node.append(...nodes);
  return node;
}
function notify(message) {
  $("#notice").textContent = message;
  $("#notice").hidden = !message;
}
function choosePass(id) {
  batch = id;
  selected = null;
  for (const tab of $("#passes").children) tab.setAttribute("aria-pressed",String(+tab.dataset.batch === batch));
  $("#search").value = $("#priority").value = "";
  const items = payload.items.filter(item=>!batch || item.source?.batch===batch);
  const state = $("#state");
  state.length = 0;
  state.add(new Option("All deal states",""));
  for (const key of [...new Set(items.map(i=>i.result.state))].sort()) {
    const count = items.filter(i=>i.result.state===key).length;
    state.add(new Option(nice(key)+" ("+count+")",key));
  }
  const fees = $("#fees");
  fees.length = 0;
  fees.add(new Option("All compensation",""));
  const opportunities = items.filter(i=>i.result.compensation.opportunity);
  if (opportunities.length) fees.add(new Option("Negotiation opportunities ("+opportunities.length+")","opportunities"));
  const statuses = items.map(i=>i.result.compensation.status);
  for (const status of [...new Set(statuses)].sort()) {
    fees.add(new Option(nice(status)+" ("+statuses.filter(s=>s===status).length+")",status));
  }
  fees.hidden = !items.some(i=>i.result.compensation.minimum || i.result.compensation.stated_rate);
  if (!payload.as_of && opportunities.length) selected = opportunities[0].thread.id;
  filter.length = 0;
  filter.add(new Option("All categories",""));
  for (const label of [...new Set(items.map(x=>x.result.category))].sort()) filter.add(new Option(nice(label),label));
  inbox.scrollTop=0;
  renderList();
  const active = inbox.querySelector('[aria-current="true"]');
  if (active) inbox.scrollTop += active.getBoundingClientRect().top - inbox.getBoundingClientRect().top;
  $("#export").lastChild.textContent = $("#passes").hidden ? "Export JSON" : "Export all "+payload.items.length;
}
function renderList() {
  if (!payload) return;
  const scroll = inbox.scrollTop;
  inbox.textContent = "";
  const query = $("#search").value.trim().toLowerCase();
  const priority = $("#priority").value.toLowerCase();
  const fees = $("#fees").value;
  const rows = payload.items.filter(({thread:t, creator:c, result:r, source}) =>
    (!batch || source?.batch===batch) &&
    (!$("#state").value || r.state===$("#state").value) &&
    (!fees || (fees === "opportunities" ? r.compensation.opportunity : r.compensation.status === fees)) &&
    (!filter.value || r.category === filter.value) && (!priority || r.priority === priority) &&
    [t.id, t.brand, t.subject, c.name, ...t.messages.map(m => m.body)].some(x => x.toLowerCase().includes(query)));
  if ($("#sort").value === "date") rows.sort((a,b) =>
    b.thread.messages.slice(-1)[0].sent_at.localeCompare(a.thread.messages.slice(-1)[0].sent_at));
  if (!rows.some(x => x.thread.id === selected)) selected = rows[0]?.thread.id;
  $("#count").textContent = rows.length;
  for (const {thread:t, result:r, creator:c} of rows) {
    const b = el("button", null, "card");
    const active = selected === t.id;
    b.setAttribute("aria-current", String(active));
    const unnamed = t.brand==="Unspecified brand";
    const label = unnamed ? c.name : t.brand;
    const avatar = el("span", label.split(/\s+/).slice(0,2).map(s=>s[0]).join("").toUpperCase(), "avatar");
    avatar.classList.add("tone"+(label.charCodeAt(0)%5));
    const meta = box("meta", el("span", nice(r.priority), "flag "+r.priority), el("span",nice(r.category)));
    if (r.state==="unsafe") meta.append(el("span","Blocked","guard"));
    if (r.state==="stalled") meta.append(el("span",days(t)+" days","wait"));
    if (r.compensation.status === "below_stated_rate") meta.append(el("span","Below quote","gap"));
    if (r.compensation.status === "below_minimum") meta.append(el("span","Below minimum","gap"));
    if (payload.creators.length > 1 && !unnamed) meta.append(el("span", c.name));
    b.append(avatar,box("info", box("row",el("strong",label),el("small",date(t.messages.slice(-1)[0].sent_at))),
      el("div",t.subject==="(No subject)" ? t.messages[0].body : t.subject,"subject"),meta));
    b.onclick = () => {
      selected = t.id;
      renderList();
      if (innerWidth < 761) detail.scrollIntoView({behavior:"smooth"});
    };
    inbox.append(b);
  }
  if (!rows.length) inbox.append(el("p","No matching conversations.","empty"));
  inbox.scrollTop = scroll;
  renderDetail(rows.find(x => x.thread.id === selected));
}
function renderDetail(item) {
  detail.textContent = "";
  detail.scrollTop = 0;
  if (!item) return;
  const {thread:t, creator:c, result:r} = item;
  const top = box("top", box("meta",el("span",nice(r.priority)+" priority","flag "+r.priority),
    el("span",nice(r.category),"chip"),el("span",nice(r.state),"chip")),
    el("h2",t.subject),el("p",t.brand+"   →   "+c.name+"   ·   "+t.as_of,"muted"));
  if (item.source) {
    const src = item.source;
    const prefix = src.export ? " · Export "+src.export : "";
    const pos = src.position ? " · Thread "+src.position : "";
    top.querySelector(".meta").append(el("small","Pass "+src.batch+prefix+" · Row "+src.row+pos));
  }
  if (r.state==="stalled") top.querySelector(".meta").append(el("span",days(t)+" days waiting","chip wait"));
  const left = box("left"), right = box("right");
  detail.append(top,box("grid",left,right));
  const action = box("action",el("h3","Next action"),el("strong",r.next_action),el("p",r.summary));
  if (r.missing_info.some(k => !r.next_action.toLowerCase().includes(k.toLowerCase()))) action.append(el("small","To clarify · "+r.missing_info.join(", ")));
  if (r.state==="unsafe") {
    action.classList.add("warning");
    action.querySelector("h3").textContent = "Security review";
    action.append(el("small","Links are displayed as text. Attachments stay closed."));
  }
  right.append(action);
  const fee = r.compensation;
  if (fee.minimum || fee.stated_rate || fee.status==="conflicting_minima") {
    const feeBox = box("panel comparison",box("row",el("h3","Fee check"),el("span",nice(fee.status),"chip")));
    const basis = fee.minimum || fee.stated_rate;
    const money = n => (basis.currency || "")+" "+Number(n).toLocaleString("en-US",{maximumFractionDigits:2});
    if (fee.offer) feeBox.append(box("term",el("span","Brand cash · "+fee.offer.message_id),el("strong",fee.offer.quote)));
    if (basis) {
      feeBox.append(box("term",el("span",fee.minimum?"Creator minimum":"Quoted rate"),el("strong",basis.quote)));
      if (fee.quantity>1) feeBox.append(box("term",el("span",fee.quantity+" × "+nice(basis.basis)),el("strong",money(fee.required_total))));
      if (fee.status==="below_minimum") feeBox.append(box("term gap",el("span","Shortfall"),el("strong",money(fee.shortfall))));
      if (fee.status==="below_stated_rate") feeBox.append(box("term gap",el("span","Below quote"),el("strong",money(fee.rate_difference))));
      const notes = {below_stated_rate:"This is a prior quote. Confirm the scope before countering.",
        meets_stated_rate:"Check the terms and scope of the prior quote.",
        below_minimum:"Cash only. Extra rights and deliverables may cost more.",
        meets_minimum:"Review scope and rights before agreeing.",
        verify_currency:"A currency is missing. Confirm it before comparing amounts.",
        currency_mismatch:"Different currencies. No conversion applied.",
        no_cash:"No cash fee identified. Gifts and commissions are excluded.",
        conditional_offer:"Confirm the guaranteed cash amount first."};
      feeBox.append(el("p",notes[fee.status] || "Insufficient evidence for a comparable fee."));
      feeBox.append(el("small","Source · "+basis.source));
    } else feeBox.append(el("p","Multiple minimums found. Verify the correct rate."));
    right.append(feeBox);
  }
  const history = box("panel", el("h3","Conversation · "+t.messages.length));
  const messages = new Map();
  for (const m of t.messages) {
    const entry = box("entry",box("row",el("strong",m.sender), el("small",nice(m.role)+" · "+m.id+" · "+date(m.sent_at))),el("p",m.body));
    if (m.role === "creator") entry.classList.add("outgoing");
    messages.set(m.id,entry);
    history.append(entry);
  }
  left.append(history);
  const terms = box("panel terms",el("h3","Deal terms"));
  for (const [key, value] of Object.entries(r.deal_terms)) {
    const row = box("term", el("span",nice(key)), el("strong",value ?? "—"));
    if (value) {
      const id = r.term_sources[key];
      const cite = el("button",id,"cite");
      cite.title = "Show source message";
      cite.onclick = () => {
        const node = messages.get(id);
        node.scrollIntoView({behavior:"smooth",block:"center"});
        node.animate([{background:"#d2f4aa"},{background:"transparent"}],1800);
      };
      row.append(cite);
    }
    terms.append(row);
  }
  const notes = el("details");
  notes.append(el("summary","Decision evidence"),...r.evidence.map(s=>el("p",s)));
  terms.append(notes);
  right.append(terms);
  const profile = box("panel profile",el("h3","Creator profile"),el("strong",c.name+" · "+c.niche),
    el("p",c.voice));
  if (c.preferences.length) profile.append(el("p","Prefers · "+c.preferences.join(", ")));
  if (c.restrictions.length) profile.append(el("p","Restrictions · "+c.restrictions.join(", ")));
  right.append(profile,el("small",r.provider+" · "+(r.confidence == null ? "Confidence unavailable" :
    Math.round(r.confidence*100)+"% confidence (uncalibrated)")));
  const draft = box("panel draft",box("row",el("h3","Reply draft"),el("span",r.draft_body ? "Review required" : "Withheld","chip")));
  left.append(draft);
  if (r.state==="unsafe" || r.category==="spam") {
    draft.append(el("p","Reply blocked. Verify this sender through a separate, trusted channel."));
    return;
  }
  if (!r.draft_body) {
    draft.append(el("p",r.next_action));
    return;
  }
  draft.append(el("p",r.draft_subject,"muted"));
  const textarea = el("textarea");
  textarea.setAttribute("aria-label","Editable reply draft");
  textarea.value = edits.get(t.id) ?? r.draft_body;
  const button = el("button","Copy draft","primary");
  const reset = el("button","Reset","reset");
  reset.disabled = !edits.has(t.id);
  const feedback = el("small","Draft only · Nothing is sent");
  feedback.setAttribute("role","status");
  textarea.oninput = () => {
    edits.set(t.id,textarea.value);
    reset.disabled = false;
    feedback.textContent = "Edited locally · Included in export";
  };
  reset.onclick = () => {
    edits.delete(t.id);
    textarea.value = r.draft_body;
    reset.disabled = true;
    feedback.textContent = "Original restored";
  };
  button.onclick = async () => {
    try {
      await navigator.clipboard.writeText(textarea.value);
      feedback.textContent = "Copied · Nothing was sent";
    } catch {
      textarea.focus(); textarea.select(); feedback.textContent = "Copy selected text manually";
    }
  };
  draft.append(textarea,box("footer",button,reset,feedback));
}
$("#export").onclick = () => {
  const answers = payload.items.map(({thread,creator,result}, i) => {
    const {draft_subject, draft_body, ...other} = result;
    const body = result.state==="unsafe" || result.category==="spam" ? "" : (edits.get(thread.id) ?? draft_body);
    return {...other,creator_id:creator.id,as_of:thread.as_of,rank:i+1,drafted_reply:{subject:body ? draft_subject : "",body}};
  });
  const data = {schema_version:"1.0",as_of:payload.as_of,requested_provider:provider,answers};
  const link = el("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
  link.download = "answers.json";
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
async function refresh() {
  if (edits.size && !confirm("Refreshing clears local edits. Continue?")) return;
  run.disabled = true;
  $("#export").disabled = true;
  notify("Analyzing conversations…");
  try {
    const data = snapshot ? JSON.parse(snapshot.textContent) : await analyze();

    payload = data;
    edits.clear();
    const passes = $("#passes");
    passes.textContent = "";
    const groups = [...new Set(data.items.map(item=>item.source?.batch).filter(Boolean))].sort((a,b)=>a-b);
    passes.hidden = !groups.length;
    batch = groups[groups.length-1] || 0;
    if (groups.length) {
      for (const id of [0,...groups]) {
        const tab = el("button",id ? "Pass "+id : "All");
        tab.append(el("span",data.items.filter(item=>!id || item.source?.batch===id).length));
        tab.dataset.batch = id;
        tab.onclick = () => choosePass(id);
        passes.append(tab);
      }
    }
    choosePass(batch);
    $("#mode").textContent = data.model ? provider+" / "+data.model+" · "+data.usage.calls+" calls" : "Offline · Fixture rules";
    notify("");
  } catch (error) {
    notify("Analysis unavailable — "+error.message+(payload ? ". Showing the previous run." : ""));
  } finally {
    run.disabled = false;
    $("#export").disabled = !payload;
  }
}
for (const control of document.querySelectorAll("select,input")) control.oninput = renderList;
run.onclick = refresh;
async function analyze() {
  const response = await fetch("/api/inbox",{method:"POST", headers:{"X-Inbox-Run":"1"}});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Analysis failed");
  return data;
}
const configRequest = snapshot ? Promise.resolve({provider:"fixture"}) : fetch("/api/config").then(res=>res.json());
configRequest.then(config=>{
  provider = config.provider;
  if (snapshot) run.textContent = "Reset demo";
  else $("#quick-reply").hidden = false;
  if (provider === "fixture") return refresh();
  $("#mode").textContent = provider+" · Live";
  run.disabled = false;
  run.textContent = "Run analysis";
  notify("Run analysis sends the configured dataset to "+provider+" and may incur charges.");
}).catch(()=>notify("Cannot connect. Start the local server and reload this page."));
