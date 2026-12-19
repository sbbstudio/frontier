// Felles for oppdrag, sak og team. Viser siste svar fra lokal kjører.
// Bare en valgt handling kan skrive. Kjøreren eier tilstand, lås og rollebytter.
"use strict";

const byId = id => document.getElementById(id);
const sheet = document.querySelector("dialog");
const file = byId("file");
const failure = byId("error");
const brief = document.querySelector(".lede");
const initialBrief = brief.textContent;
let state;
let busy = false;

// Kilder, SOP-er og saksfelt forblir ren tekst, også når de inneholder HTML.
function element(tag, className, ...content) {
  const item = document.createElement(tag);
  item.className = className;
  item.append(...content);
  return item;
}

function button(label, className, onClick) {
  const control = element("button", className, label);
  control.type = "button";
  control.addEventListener("click", onClick);
  return control;
}

const caption = text => element("p", "caption", text);
const paragraph = text => element("p", "", text);
const heading = text => element("h2", "", text);
const roleFor = slug => state.team.find(role => role.slug === slug);
const number = index => String(index + 1).padStart(2, "0");

function inspect(title, content) {
  byId("dialog-heading").textContent = title;
  byId("details").replaceChildren(content);
  sheet.showModal();
  sheet.scrollTop = 0;
}

function reference(title, text, expanded = false) {
  const doc = element("details", "reference",
    element("summary", "", title), element("pre", "", text));
  doc.open = expanded;
  return doc;
}

function showSources(selected) {
  const entries = selected
    ? state.sources.filter(source => source.id === selected)
    : state.sources;
  const library = element("div", "library");
  if (!selected) {
    library.append(paragraph("Saken starter med M1, S1 og M2. Du kan velge å ta inn A1 etter kartleggingen."));
  }
  library.append(...entries.map(source => reference(source.id + " · " + source.title, source.text, !!selected)));
  inspect(selected ? "Kildegrunnlag" : "Fiktive kilder", library);
}

function citations(ids) {
  const links = element("div", "citations");
  // Ved endret grunnlag viser vi de lagrede ID-ene uten å knytte dem til nye filer.
  if (state.current?.blocked) {
    if (ids.length) links.append(element("span", "caption", ids.join(" · ")));
    return links;
  }
  for (const id of ids) {
    const link = button(id, "source", () => showSources(id));
    link.setAttribute("aria-label", "Les kilde " + id);
    links.append(link);
  }
  return links;
}

function teamDirectory(selected) {
  const detail = element("section", "mandate");
  const roster = element("div", "roster");
  function describe(role) {
    for (const item of roster.children) {
      item.setAttribute("aria-pressed", String(item.value === role.slug));
    }
    detail.replaceChildren(
      caption("Mandat"), heading(role.name), paragraph(role.mandate),
      caption("Grenser"),
      element("ul", "", ...role.limits.map(limit => element("li", "", limit))),
      explanation("Slik finner rollen arbeidsmåten", [
        ["Codex · skill", ".agents/skills/" + role.slug + "/SKILL.md"],
        ["Claude Code", ".claude/commands/" + role.slug + ".md"],
        ["Mandat", "agents/" + role.slug + "/rolle.md"]
      ], "Begge inngangene peker på samme mandat. Der står hvilke prosedyrer rollen kan bruke. Åpne en av dem nedenfor."),
      caption("Arbeidsmåter · SOP"),
      ...role.sops.map(sop => reference(sop.name + " · " + sop.path, sop.text))
    );
  }
  state.team.forEach((role, index) => {
    const choice = button(role.name, "rolemenu", () => {
      describe(role);
      const bottom = sheet.open ? sheet.getBoundingClientRect().bottom : window.innerHeight;
      if (detail.getBoundingClientRect().top >= bottom - 80) {
        detail.scrollIntoView({block: "start"});
      }
    });
    choice.value = role.slug;
    choice.prepend(element("span", "index", number(index)));
    roster.append(choice);
  });
  describe(selected);
  const search = element("input", "role-search");
  search.type = "search";
  search.placeholder = "Søk etter rolle";
  search.setAttribute("aria-label", "Søk etter rolle");
  const empty = paragraph("Ingen roller passer søket.");
  empty.hidden = true;
  search.oninput = () => {
    const query = search.value.trim().toLowerCase();
    for (const item of roster.children) {
      item.hidden = !roleFor(item.value).name.toLowerCase().includes(query);
    }
    const first = roster.querySelector("button:not([hidden])");
    empty.hidden = !!first;
    detail.hidden = !first;
    if (first) describe(roleFor(first.value));
  };
  return element("div", "directory", element("div", "directory-menu", search, roster, empty), detail);
}

function showTeam(selected) {
  inspect("Teamet", teamDirectory(selected));
}

function roleLink(slug) {
  const role = roleFor(slug);
  if (state.current?.blocked) return element("span", "", role?.name || slug);
  return button(role.name, "inline", () => showTeam(role));
}

function showCases() {
  // Hent listen først når den trengs. Behold revisjonen og saken i fanen.
  request(null, {showList: true});
}

function caseList(recent) {
  const list = element("div", "library", paragraph("Åpne en sak for å se siste steg. Rollen tar først over når du velger en handling."));
  const form = element("form", "lookup");
  const input = element("input", "");
  input.placeholder = "SAK-…";
  input.required = true;
  input.maxLength = 100;
  input.setAttribute("aria-label", "Saks-ID");
  form.append(input, element("button", "secondary", "Åpne sak"));
  form.addEventListener("submit", event => {
    event.preventDefault();
    openCase(input.value.trim());
  });
  list.append(form, caption("Lokale saker"));
  if (!recent.length) list.append(paragraph("Ingen saker å vise i listen."));
  for (const entry of recent) {
    const link = button(entry.title, "case-link", () => openCase(entry.id));
    link.prepend(caption(entry.id + " · " + entry.status));
    list.append(link);
  }
  inspect("Saker", list);
}

function introduction() {
  // Illustrasjon av oppdraget i spec 0073. Den er ingen rutingregel.
  const route = ["lbs-chief-of-staff", "lbs-it-operations", "lbs-systems-engineer", "lbs-quality-assurance"];
  byId("roles").replaceChildren(...route.map((slug, index) => {
    const role = roleLink(slug);
    role.prepend(element("span", "index", number(index)));
    return role;
  }));
  const project = state.project === "frontier-lbs" ? "Frontier" : state.project;
  const input = byId("continue-request");
  input.value = "";
  input.placeholder = "Fortsett med " + project;
  input.title = input.placeholder + " eller Fortsett der vi slapp";
  showResume(state.resume, state.lookup);
}

function explanation(title, facts, note, intro) {
  const fields = element("dl", "");
  for (const [name, value] of facts) {
    fields.append(element("dt", "", name), element("dd", "", value));
  }
  const section = element("details", "explanation", element("summary", "", title));
  if (intro) section.append(paragraph(intro));
  section.append(fields, paragraph(note));
  return section;
}

// Tellingene gjelder rangeringen. Den siste kontrollen av selve saken kommer i tillegg.
function lookupDetails(lookup, id) {
  const count = value => value === 1 ? "1 sak" : value + " saker";
  const result = id
    ? "Deretter leste Frontier " + id + " på nytt og kontrollerte grunnlaget i saksfilen."
    : "Du velger selv hvilken sak du vil åpne.";
  return explanation(id ? "Slik fant vi saken" : "Slik søkte vi etter siste sak", [
    ["Treff i SQLite-indeksen", count(lookup.indexed)],
    ["Direkte filoppslag", count(lookup.read)]
  ], result, "Frontier bruker tidspunktet for siste bekreftede arbeid til å rangere sakene.");
}

// Bare kjøreren kan bekrefte hvilken sak som var sist. Listen i «Saker»
// kan være ufullstendig og brukes aldri som reserve for denne knappen.
function showResume({id, reason}, lookup) {
  byId("resume").replaceChildren();
  byId("resume-reason").replaceChildren();
  byId("start").className = id ? "plain" : "primary";
  brief.textContent = id ? reason : initialBrief;
  if (!id) {
    byId("resume-reason").append(paragraph(reason), button("Åpne Saker", "inline", showCases));
  } else {
    const resume = button("Fortsett siste prosjekt", "primary", () => openCase(id));
    resume.append(element("span", "resume-id", id));
    byId("resume").append(resume);
  }
  if (lookup && (lookup.indexed || lookup.read)) {
    byId(id ? "resume" : "resume-reason").append(lookupDetails(lookup, id));
  }
}

function procedureLink(task) {
  const sop = roleFor(task.role)?.sops.find(entry => entry.path === task.sop);
  if (!sop) return element("span", "", "Prosedyren er utilgjengelig");
  return button(sop.path, "inline", () => inspect(sop.name,
    element("div", "library", caption(sop.path), element("pre", "", sop.text))));
}

function routeSteps(plan) {
  const list = element("ol", "steps");
  plan.steps.forEach((step, index) => {
    const sources = step.sources.length ? "Kilder · " + step.sources.join(", ") : "";
    list.append(element("li", "",
      element("span", "index", number(index)),
      element("div", "", roleLink(step.role), element("strong", "", step.label), paragraph(step.reason),
        element("div", "route-basis", procedureLink(step), sources))));
  });
  if (!plan.steps.length) return paragraph(plan.reason);
  return element("section", "", heading("Foreslått fordeling"), list,
    element("p", "decision-owner", plan.decision + " tar den endelige beslutningen."));
}

// Temavalg er bare lesing. Et sent svar må ikke overskrive et nyere valg.
function planner() {
  const topics = element("fieldset", "topics", element("legend", "", "Hva gjelder oppdraget?"));
  const result = element("div", "proposal");
  result.setAttribute("aria-live", "polite");
  let latest;
  async function update() {
    latest?.abort();
    const controller = new AbortController();
    latest = controller;
    const timeout = setTimeout(() => controller.abort(), 15000);
    const ids = [...topics.querySelectorAll("input:checked")].map(input => input.value);
    const url = "/api/routes" + (ids.length ? "?topics=" + encodeURIComponent(ids.join(",")) : "");
    result.replaceChildren(paragraph("Henter fordeling …"));
    try {
      const response = await fetch(url, {signal: controller.signal, cache: "no-store", redirect: "error"});
      if (!response.ok) throw new Error();
      const plan = await response.json();
      if (latest !== controller) return;
      if (!topics.querySelector("input")) populateTopics(topics, plan.topics, update);
      result.replaceChildren(routeSteps(plan));
    } catch {
      if (latest === controller) result.replaceChildren(
        paragraph("Kunne ikke hente fordelingen."), button("Prøv igjen", "inline", update));
    } finally {
      clearTimeout(timeout);
    }
  }
  update();
  return element("div", "planner", topics, result);
}

function populateTopics(topics, choices, update) {
  for (const topic of [...choices, {id: "unknown", label: "Usikker på tema"}]) {
    const input = element("input", "");
    input.type = "checkbox";
    input.value = topic.id;
    input.onchange = () => {
      if (input.checked) {
        for (const other of topics.querySelectorAll("input")) {
          if (other !== input && (other.value === "unknown" || input.value === "unknown")) other.checked = false;
        }
      }
      update();
    };
    topics.append(element("label", "", input, topic.label));
  }
}

function explore(page) {
  const team = page === "team";
  const title = team ? "Teamet" : "Fordel oppdrag";
  const intro = team
    ? "Velg en rolle for å se hva den kan avgjøre, når den spør Rune og hvilke prosedyrer den følger."
    : "Velg ett eller flere temaer. Du får et forslag til hvem som gjør hva. Ingen sak startes eller lagres.";
  const view = byId("explore");
  view.replaceChildren(element("p", "eyebrow", team ? "Roller og ansvar" : "Kun planlegging"),
    element("h1", "", title), paragraph(intro), team ? teamDirectory(state.team[0]) : planner());
  document.title = title + " · Frontier LBS";
  view.focus({preventScroll: true});
}

// Vis utvalget for akkurat denne handlingen. Leseren kan se mer enn rollen får.
function roleInputs(action) {
  return explanation("Hva får rollen?", [
    ["Arbeidsmåte", procedureLink(action)],
    ["Kilder", action.sources.length ? citations(action.sources) : "Ingen"],
    ["Fra saken", action.inputFields.length
      ? element("ul", "", ...action.inputFields.map(field => element("li", "", field)))
      : "Ingen tidligere saksfelt"]
  ], "Resten av historikken og andre saker holdes utenfor. Steget følger lokale regler uten modellkall.");
}

function handoff(current) {
  const {context, actions, next, owner} = current;
  if (current.blocked) {
    return element("section", "handoff", caption("Historikk"),
      paragraph("Kilde-ID-ene viser til den lagrede saken. Innholdet kan ha endret seg."),
      button("Åpne Saker", "inline", showCases));
  }
  const panel = element("section", "handoff", caption("Saksansvarlig"), roleLink(owner));
  if (next) panel.append(caption("Neste rolle · illustrert valg"), heading(roleLink(next)));
  else if (context.role !== owner) panel.append(caption("Kontekst"), roleLink(context.role));
  panel.append(paragraph(context.reason));
  if (!actions.length) {
    panel.append(element("div", "context", procedureLink(context), citations(context.sources)));
  }
  actions.forEach((action, index) => {
    if (index > 0) {
      panel.append(element("div", "alternative",
        caption("Valgfri avklaring"), roleLink(action.role), paragraph(action.reason)));
    }
    panel.append(roleInputs(action), button(action.label, index ? "secondary" : "primary",
      () => request(current.id, {action: action.id, revision: current.revision})));
  });
  if (next) {
    panel.append(paragraph("Ingen overtakelse før du velger en handling."));
  }
  return panel;
}

function systemMap({decisions, order}) {
  const map = element("section", "map", heading("Systemkart"));
  if (!decisions.length) {
    map.append(paragraph("Kartleggingen viser hva kildene sier om eierne og hva du må avklare."));
    return map;
  }
  if (order.length) {
    map.append(element("div", "order", caption("Testrekkefølge"),
      element("strong", "", order.join("  →  "))));
  }
  map.append(caption("Beslutningskø"));
  for (const decision of decisions) {
    map.append(element("div", "decision",
      element("span", "system", decision.system),
      element("div", "", element("strong", decision.resolved ? "resolved" : "open",
        decision.resolved ? "Avklart" : "Til avklaring"), paragraph(decision.reason)),
      citations(decision.sources)));
  }
  return map;
}

function evidence(step) {
  const versions = step.sources.map(id => [id,
    element("code", "", step.sourceVersions?.[id] || "Versjon ikke registrert")]);
  return explanation("Kildeversjoner", versions, "SHA-256 identifiserer innholdet i hver kildefil.");
}

function timeline(steps) {
  const log = element("ol", "steps");
  steps.forEach((step, index) => {
    const text = element("div", "", roleLink(step.role), paragraph(step.summary));
    if (step.supersededBy) text.append(element("p", "open", "Utgått etter eieravklaringen. Gjelder kun som historikk."));
    if (step.changeReason) text.append(element("p", "change", step.changeReason));
    if (step.sources.length) text.append(evidence(step));
    log.prepend(element("li", "",
      element("span", "index", number(index)),
      text,
      citations(step.sources)));
  });
  return element("section", "history", heading("Utførte steg"),
    steps.length ? log : paragraph("Ingen steg er registrert ennå."));
}

function recap(current) {
  const last = current.steps[current.steps.length - 1];
  const summary = element("section", "recap", heading("Her slapp du"));
  const latest = element("div", "", caption("Siste bekreftede steg"),
    paragraph(last ? last.summary : "Ingen steg er registrert ennå."));
  if (last) latest.append(element("div", "recap-role", roleLink(last.role), citations(last.sources)));
  const choice = current.actions[0];
  const next = !current.blocked && choice
    ? choice.label + " · " + roleFor(choice.role).name
    : current.blocked || current.context.reason;
  summary.append(latest, element("div", "", caption(current.blocked ? "Kun lesing" :
    choice ? "Neste handling" : "Ingen handling tilgjengelig"), paragraph(next)));
  return summary;
}

function caseView(current, reopened) {
  const tools = element("div", "tools", caption(current.id + " · " + current.status),
    button("Les på nytt", "inline", () => openCase(current.id)));
  if (!current.blocked) tools.append(button("Alle kilder", "inline", () => showSources()));
  const report = element("div", "report");
  if (current.draft) {
    report.append(element("section", "draft", caption("Kun lokalt · ingenting sendes"),
      heading("Utkast til Rune"), element("pre", "", current.draft)));
  }
  report.append(systemMap(current), timeline(current.steps));
  const shortcuts = element("div", "shortcuts");
  for (const section of report.children) {
    const title = section.querySelector("h2");
    title.tabIndex = -1;
    shortcuts.append(button(title.textContent, "inline", () => {
      title.focus({preventScroll: true});
      section.scrollIntoView({block: "start"});
    }));
  }
  file.replaceChildren(tools, element("h1", "", current.title));
  if (reopened || current.blocked) file.append(recap(current));
  file.append(shortcuts, element("div", "workspace", handoff(current), report));
}

function present(result, reopened, page) {
  state = result;
  document.querySelector("main").inert = false;
  byId("project").textContent = "Prosjekt · " + state.project;
  byId("explore").hidden = !page;
  file.hidden = !state.current;
  byId("intro").hidden = !!state.current || !!page;
  for (const item of document.querySelectorAll("nav a")) {
    if (item.hash === (page === "team" ? "#team" : "")) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  }
  window.scrollTo(0, 0);
  if (page) return explore(page);
  if (state.current) caseView(state.current, reopened);
  else introduction();
  // ID-en overlever oppdatering av fanen, uten at en POST kan gjentas ved omlasting.
  history.replaceState(null, "", state.current ? "/#" + encodeURIComponent(state.current.id) : "/");
  document.title = "Frontier LBS · " + (state.current?.id ?? "Overtakelse av drift");
  if (state.current) file.focus({preventScroll: true});
}

function showError(message, id) {
  // Et avvist oppslag eller en gammel revisjon trekker tilbake alle tidligere valg.
  // Bare et nytt, vellykket oppslag kan vise handlingsknappene igjen.
  if (sheet.open) sheet.close();
  state = null;
  for (const view of [file, byId("explore")]) {
    view.hidden = true;
    view.replaceChildren();
  }
  byId("intro").hidden = true;
  byId("resume").replaceChildren();
  byId("project").textContent = "";
  for (const name of ["start", "sources", "cases"]) byId(name).disabled = true;
  document.title = "Les på nytt · Frontier LBS";
  failure.replaceChildren(paragraph(message));
  if (id) failure.append(button("Les saken på nytt", "secondary", () => openCase(id)));
  failure.append(button("Til oppdraget", "secondary", () => request(null)));
  failure.hidden = false;
  window.scrollTo(0, 0);
}

// En åpnet sak har ikke resume.id. Gjenta oppslaget etter lesing for å
// bekrefte at den fortsatt er sist før vi viser den. Alle tre deler tidsfristen.
async function readLatest(text, options) {
  const project = state.project;
  const url = "/api/resume?request=" + encodeURIComponent(text);
  const response = await fetch(url, options);
  const match = await response.json();
  if (match.project !== project) return showError("Prosjektet er endret. Åpne oppdraget på nytt.");
  if (!response.ok || "reason" in match) {
    return showError(match.reason || "Kunne ikke bekrefte siste sak.");
  }
  const {id, revision} = match;
  if (typeof id !== "string" || !/^SAK-[A-F0-9]{8}$/.test(id) ||
      typeof revision !== "string" || !/^[a-f0-9]{64}$/.test(revision)) {
    return showError("Ugyldig saks-ID eller revisjon.");
  }
  const selected = await fetch("/api/state?id=" + encodeURIComponent(id), options);
  const result = await selected.json();
  if (!selected.ok || result.project !== project || result.current?.id !== id ||
      result.current.revision !== revision) {
    return showError("Saken er endret eller kan ikke bekreftes. Åpne oppdraget på nytt.");
  }
  const latest = await fetch(url, options);
  const fresh = await latest.json();
  if (!latest.ok || fresh.project !== project || "reason" in fresh || fresh.id !== id || fresh.revision !== revision) {
    return showError("Siste sak kan ikke lenger bekreftes. Åpne oppdraget på nytt.");
  }
  return result;
}

// Send akkurat revisjonen knappen ble vist for. Ved tapt svar kan handlingen
// allerede være lagret. Ikke gjenta POST, tilby bare en ny lesing.
async function request(id, {action = null, revision = null, showList = false, page = null, resumeText = null} = {}) {
  if (busy) return;
  busy = true;
  let target = location.hash;
  failure.hidden = true;
  document.querySelector("main").inert = true;
  document.body.setAttribute("aria-busy", "true");
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  try {
    if (resumeText !== null) {
      const result = await readLatest(resumeText, {cache: "no-store", redirect: "error", signal: controller.signal});
      if (!result || location.hash !== target) return;
      present(result, true);
      target = location.hash;
      return;
    }
    const query = id === null ? "" : "?id=" + encodeURIComponent(id);
    const options = {cache: "no-store", redirect: "error"};
    if (action) {
      options.method = "POST";
      options.headers = {"X-Frontier": "1", "Content-Type": "application/json"};
      options.body = JSON.stringify({action, id, revision, project: state.project});
    }
    const response = await fetch(action ? "/api/action" : "/api/state" + query, {...options, signal: controller.signal});
    const result = await response.json();
    // En ny side kan ha blitt valgt mens saken ble lest. Hent den når kallet er ferdig.
    if (location.hash !== target) return;
    if (!response.ok) return showError(result.error, action ? id : null);
    if (showList) {
      if (result.project !== state.project) return showError("Prosjektet er endret. Åpne oppdraget på nytt.");
      return caseList(result.recent);
    }
    present(result, !action && id !== null, page);
    target = location.hash;
    for (const name of ["start", "sources", "cases"]) byId(name).disabled = false;
  } catch {
    if (location.hash === target) {
      showError("Kunne ikke vise svaret fra den lokale kjøreren. Sjekk lagrede saker før du gjør et nytt forsøk.", id);
    }
  } finally {
    clearTimeout(timeout);
    document.querySelector("main").inert = false;
    document.body.removeAttribute("aria-busy");
    busy = false;
    if (location.hash !== target) readLocation();
  }
}

function openCase(id) {
  if (!id) return;
  sheet.close();
  request(id);
}

byId("continue-form").onsubmit = event => {
  event.preventDefault();
  request(null, {resumeText: byId("continue-request").value});
};
byId("start").onclick = () => request(null, {action: "start"});
byId("sources").onclick = () => showSources();
byId("cases").onclick = showCases;
byId("close").onclick = () => sheet.close();

function readLocation() {
  if (busy) return;
  if (sheet.open) sheet.close();
  const fragment = location.hash.slice(1);
  if (fragment === "team" || fragment === "fordel") return request(null, {page: fragment});
  try {
    request(fragment ? decodeURIComponent(fragment) : null);
  } catch {
    showError("Ugyldig saks-ID.", null);
  }
}
window.addEventListener("hashchange", readLocation);
readLocation();
