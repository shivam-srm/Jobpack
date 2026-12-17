const $ = (id) => document.getElementById(id);
const app = $("app"),
  dialog = $("dialog");
const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const read = (key, fallback) =>
  JSON.parse(localStorage.getItem("jobpack." + key) || "null") ?? fallback;
const write = (key, value) =>
  localStorage.setItem("jobpack." + key, JSON.stringify(value));
const example = {
  company: "Northstar Labs",
  role: "Backend Engineer",
  location: "Bengaluru · Hybrid",
  jobId: "BE-204",
  jd: "Build secure file sharing APIs and maintain storage services for our collaboration product.\n\nRequired skills:\nNode.js, Express.js, REST APIs, MongoDB\nJWT authentication and AWS S3\nExperience with automated integration tests\n\nPreferred skills:\nDocker, CI/CD, PostgreSQL\n\nEligibility: Applicants must have the right to work in India.\nHybrid: Two days a week in Bengaluru.",
};
const blank = () => ({
  role: "",
  company: "",
  location: "",
  jobId: "",
  jd: "",
  url: "",
});
let master,
  job = blank(),
  docs = {},
  result,
  files,
  step = 1,
  packs = false,
  mode = "url",
  active = "resume",
  packId,
  message = "",
  busy = false,
  timer;
const tab = (id, name, label, current) =>
  '<button type="button" data-action="' +
  id +
  '" class="' +
  (current ? "selected" : "") +
  '">' +
  icon(name) +
  label +
  "</button>";
const field = (key, label, value, rows = 0, required = false, tip = "") =>
  "<label>" +
  label +
  (tip ? "<small>" + tip + "</small>" : "") +
  (rows
    ? '<textarea name="' +
      key +
      '" rows="' +
      rows +
      '" maxlength="' +
      (key === "jd" ? 60000 : 10000) +
      '" ' +
      (required ? "required" : "") +
      ">" +
      esc(value) +
      "</textarea>"
    : '<input name="' +
      key +
      '" maxlength="250" value="' +
      esc(value) +
      '" ' +
      (required ? "required" : "") +
      ">") +
  "</label>";
const primary = (action, label, ico = "arrow") =>
  '<button class="primary" data-action="' +
  action +
  '">' +
  label +
  icon(ico, 19) +
  "</button>";
const action = (name, label, ico, cls = "outline") =>
  '<button type="button" class="' +
  cls +
  '" data-action="' +
  name +
  '">' +
  icon(ico, 16) +
  label +
  "</button>";
const privacy =
  '<div class="privacy">' +
  icon("lock", 16) +
  "Your résumé and documents stay on this device.</div>";
function toast(s) {
  clearTimeout(timer);
  $("toast").hidden = false;
  $("toast").textContent = s;
  timer = setTimeout(() => ($("toast").hidden = true), 3800);
}
async function api(route, data = {}) {
  const res = await fetch("/api/" + route, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-JobPack": "1" },
    body: JSON.stringify(data),
  });
  const json = await res.json();
  if (!res.ok) throw new Error(json.error);
  return json;
}
function modal(title, body, wide = false) {
  dialog.className = wide ? "wide" : "";
  dialog.innerHTML =
    '<div class="modalTitle"><h2>' +
    esc(title) +
    '</h2><button aria-label="Close" data-action="close">' +
    icon("close", 22) +
    "</button></div>" +
    body;
  dialog.showModal();
  dialog.scrollTop = 0;
}
function editMaster() {
  modal(
    "Master résumé",
    '<form id="masterForm"><p>This local profile supplies the facts for every pack. Changes apply to future generations.</p>' +
      field("name", "Full name", master.name, 0, true) +
      field("contact", "Contact details", master.contact, 2) +
      field("summary", "Summary", master.summary, 3) +
      field(
        "skills",
        "Technical skills",
        master.skills,
        5,
        false,
        "Separate skills with commas.",
      ) +
      '<p class="notice">For each project or job, put the title first, then an optional “Stack:” line and one verified bullet per line. Separate entries with a blank line.</p>' +
      field("projects", "Projects", master.projects, 10) +
      field("experience", "Experience", master.experience, 8) +
      field(
        "education",
        "Education",
        master.education,
        4,
        false,
        "One qualification per line.",
      ) +
      '<div class="actions sticky">' +
      action("close", "Cancel", "close", "plain") +
      primary("saveMaster", "Save résumé", "check") +
      "</div></form>",
  );
}
function readForm() {
  const form = $("jobForm");
  if (form) job = { ...job, ...Object.fromEntries(new FormData(form)) };
  if ($("focus")) {
    job.focus = $("focus").value;
    job.motivation = $("motivation").value.trim();
  }
}
function steps() {
  return (
    '<div class="steps">' +
    ["Job posting", "Review fit", "Documents"]
      .map(
        (label, i) =>
          "<button " +
          (step > i + 1 ? 'data-action="step' + (i + 1) + '"' : "disabled") +
          ' class="' +
          (step >= i + 1 ? "on" : "") +
          '"><span>' +
          (step > i + 1 ? icon("check", 15) : i + 1) +
          "</span>" +
          label +
          "</button>",
      )
      .join("<b></b>") +
    "</div>"
  );
}
function render(scroll = true) {
  $("workspace").classList.toggle("selected", !packs);
  $("packs").classList.toggle("selected", packs);
  document.querySelector(".avatar").textContent = master.name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((n) => n[0])
    .join("")
    .toUpperCase();
  document.body.classList.toggle("welcome", step === 1 && !packs);
  if (packs) app.innerHTML = library();
  else if (step === 1) app.innerHTML = home();
  else
    app.innerHTML =
      '<div class="row pageTop"><div><h1>' +
      esc(job.role) +
      '</h1><div class="details">' +
      esc(job.company) +
      " · " +
      esc(job.location || "Location not stated") +
      " · Job ID " +
      esc(job.jobId || "not stated") +
      "</div></div>" +
      '<div class="actions">' +
      action("save", "Save pack", "save") +
      action("new", "New pack", "plus") +
      "</div></div>" +
      steps() +
      (step === 2 ? review() : documents());
  if (scroll) window.scrollTo(0, 0);
}
function home() {
  const url = mode === "url";
  const roles = master.experience.split(/\n\s*\n/).filter(Boolean);
  const workLabel =
    roles.length && roles.every((x) => /intern/i.test(x.split("\n")[0]))
      ? "internship"
      : "position";
  return (
    '<section class="intro"><div><h1>Create a job pack</h1><p>Turn a job posting into a tailored résumé and cover letter.</p>' +
    steps() +
    '</div><img class="hero" alt="" src="/hero.svg"></section>' +
    '<section class="card create"><div class="tabs">' +
    tab("url", "link", "Job URL", url) +
    tab("paste", "paste", "Paste description", !url) +
    action("example", "Try an example", "sparkle", "plain try") +
    "</div>" +
    '<form id="jobForm"><div class="entry">' +
    (message
      ? '<div role="alert" class="notice">' + esc(message) + "</div>"
      : "") +
    (url
      ? '<label for="url">Job posting URL</label><div class="search"><div class="url">' +
        icon("link", 21) +
        '<input type="url" id="url" name="url" required placeholder="https://company.com/careers/job-id" value="' +
        esc(job.url) +
        '"></div>' +
        primary("analyze", "Analyze") +
        '</div><div class="hint">Use a public HTTPS link to a single job posting.</div>'
      : '<div class="pair">' +
        field("company", "Company", job.company, 0, true) +
        field("role", "Role", job.role, 0, true) +
        "</div>" +
        field("jd", "Job description", job.jd, 7, true) +
        "<details " +
        (job.location || job.jobId ? "open" : "") +
        '><summary>Job ID and location (optional)</summary><div class="pair">' +
        field("jobId", "Job ID", job.jobId) +
        field("location", "Location", job.location) +
        "</div></details>" +
        '<div class="actions">' +
        primary("analyze", "Analyze") +
        "</div>") +
    '</div></form><div class="master"><div class="docIcon">' +
    icon("file", 24) +
    "</div><div><strong>Master résumé</strong><p><b>" +
    esc(master.name) +
    "</b><span>·</span>" +
    esc(master.projects.split(/\n\s*\n/).filter(Boolean).length) +
    " projects<span>·</span>" +
    roles.length +
    " " +
    workLabel +
    (roles.length === 1 ? "" : "s") +
    "</p></div>" +
    action("master", "Edit résumé", "edit") +
    "</div></section>" +
    privacy
  );
}
function list(values, empty) {
  return values.length
    ? "<ul>" + values.map((v) => "<li>" + esc(v) + "</li>").join("") + "</ul>"
    : "<p>" + empty + "</p>";
}
function eligibility() {
  return (
    '<div class="eligibility"><h3>' +
    icon("info") +
    "Eligibility / logistics</h3>" +
    (job.closed
      ? '<p class="warning">This posting is marked closed or expired. Check the source before using these files.</p>'
      : "") +
    (job.location ? "<p>Location · " + esc(job.location) + "</p>" : "") +
    list(
      job.rules,
      "No explicit eligibility or deadline rules detected. Verify the source.",
    ) +
    "</div>"
  );
}
const focusOptions = {
  auto: "Automatic from posting",
  backend: "Backend & APIs",
  full: "Full-stack",
  front: "Frontend",
  ai: "AI & retrieval",
  tools: "Developer tools",
  qa: "Quality assurance",
  general: "Software engineering",
};
function preferences() {
  const options = Object.entries(focusOptions)
    .map(
      ([key, label]) =>
        '<option value="' +
        key +
        '" ' +
        (job.focus === key ? "selected" : "") +
        ">" +
        label +
        "</option>",
    )
    .join("");
  return (
    '<section class="card block"><h2>Tailor your documents</h2><div class="preferences"><label>Emphasis<select id="focus">' +
    options +
    "</select><small>Changes the skills, projects and examples selected.</small></label>" +
    '<label>Cover letter opening (optional)<textarea id="motivation" rows="3" maxlength="480" placeholder="What draws you to this company’s work?">' +
    esc(job.motivation) +
    "</textarea><small>Write one or two sentences in English, or leave blank to generate them.</small></label></div></section>"
  );
}
function review() {
  const { matches, confirm } = result;
  return (
    '<div class="card block"><div class="row"><h2>Job details</h2>' +
    action("editJob", "Edit details", "edit") +
    "</div>" +
    (job.closed ? '<p class="warning">Posting closed or expired</p>' : "") +
    '<div class="pair requirements"><div><h3>Required skills &amp; qualifications</h3>' +
    list(job.required, "No explicit requirements detected.") +
    "</div><div><h3>Preferred skills &amp; qualifications</h3>" +
    list(job.preferred, "No explicit preferences detected.") +
    '</div></div><details><summary>View job description</summary><p class="source">' +
    esc(job.jd) +
    "</p></details></div>" +
    '<div class="card block"><div class="row"><h2>Evidence-backed matches</h2>' +
    action("master", "Edit résumé", "edit") +
    "</div><p>Each match points to a term in your master résumé. Check the full requirement for context.</p>" +
    (matches
      .map(
        (m) =>
          "<article><div>" +
          m.terms
            .map((t) => '<span class="tag">' + esc(t) + "</span>")
            .join("") +
          "</div><div><strong>" +
          esc(m.source) +
          "</strong>" +
          (m.source === m.proof ? "" : "<p>" + esc(m.proof) + "</p>") +
          "</div></article>",
      )
      .join("") || "<p>No explicit skill matches found.</p>") +
    "<hr><h2>Requirements to confirm</h2><p>Check scope, alternatives and experience levels. Projects do not count as employment.</p>" +
    (confirm
      .map(
        (m) =>
          '<article><div><span class="tag amber">' +
          m.level +
          "</span></div><div>" +
          esc(m.text) +
          (m.missing.length
            ? "<p>Not found in résumé · " + esc(m.missing.join(", ")) + "</p>"
            : "") +
          "</div></article>",
      )
      .join("") ||
      "<p>No additional requirements detected. Check the source before exporting.</p>") +
    "<hr>" +
    eligibility() +
    "</div>" +
    preferences() +
    '<div class="row bottom">' +
    action("step1", "Job posting", "back") +
    primary("generate", "Generate documents", "sparkle") +
    "</div>"
  );
}
function pdfReview() {
  if (!files?.review) return "";
  const { included, omitted, unverified, checks, warnings } = files.review;
  const backed = included.length + omitted.length;
  const overall = backed + unverified.length;
  const percentage = backed
    ? Math.floor((100 * included.length) / backed)
    : null;
  const tags = (terms, extra = "") =>
    terms
      .map((t) => '<span class="tag ' + extra + '">' + esc(t) + "</span>")
      .join("");
  const coverage = backed
    ? "<strong>" +
      included.length +
      " of " +
      backed +
      " supported terms in PDF (" +
      percentage +
      "%)</strong>"
    : "<strong>No supported terms identified</strong>";
  return (
    '<section id="pdfReview" class="card block"><div class="row"><h2>PDF checks</h2>' +
    action("extracted", "View extracted text", "file") +
    "</div>" +
    "<p>These checks use the text extracted from your PDFs. Employers use different ATS parsers and screening rules.</p>" +
    '<div class="report"><div><h3>Résumé skill coverage</h3><p>' +
    coverage +
    "</p>" +
    (backed
      ? "<p>Target ≥ 90% of detected skills backed by your master résumé.</p>"
      : "") +
    (overall
      ? "<p>Your master supports " +
        backed +
        " of " +
        overall +
        " recognized terms in this posting.</p>"
      : "<p>Check the original requirements manually.</p>") +
    '<div class="terms">' +
    tags(included) +
    "</div>" +
    (omitted.length
      ? "<h4>Supported but missing from PDF</h4>" + tags(omitted, "amber")
      : "") +
    (unverified.length
      ? "<h4>Verify before adding</h4>" + tags(unverified, "amber")
      : "") +
    "</div><div><h3>Document structure</h3>" +
    checks
      .map((s) => '<p class="pass">' + icon("check", 16) + esc(s) + "</p>")
      .join("") +
    (warnings.length
      ? '<div class="warning">' + list(warnings, "") + "</div>"
      : "") +
    "</div></div><details><summary>How coverage works</summary><p>JobPack looks for known terms in required and preferred qualifications, or the description when those sections are missing. It checks which terms your master supports, then looks for those terms in the extracted résumé body. Only supported terms count toward the 90% target. Related names may match. This check can miss terms and cannot decide experience level or eligibility.</p></details></section>"
  );
}
function documents() {
  let cv = active === "resume",
    file = files?.[active];
  return (
    '<section class="card"><div class="tabs">' +
    tab("resume", "file", "Résumé", cv) +
    tab("letter", "paste", "Cover letter", !cv) +
    action("regenerate", "Regenerate", "refresh", "plain try") +
    '</div><div class="editor"><section><h3>Edit content</h3><p>' +
    (cv
      ? "Use ## for headings, ** for titles and - for bullets."
      : "Leave a blank line between paragraphs.") +
    '</p><textarea id="content" aria-label="Document content" maxlength="14000">' +
    esc(docs[active]) +
    "</textarea></section>" +
    '<section><div class="row"><h3>PDF preview</h3>' +
    (file
      ? '<button class="plain" data-action="zoom">' +
        icon("eye") +
        file.pages +
        " page" +
        (file.pages === 1 ? "" : "s") +
        "</button>"
      : "") +
    "</div>" +
    '<div id="preview">' +
    (file
      ? '<button data-action="zoom" aria-label="Enlarge preview"><img alt="First PDF page" src="data:image/png;base64,' +
        file.preview +
        '"></button>'
      : "<p>Build the PDFs to see your changes.</p>") +
    "</div></section></div>" +
    '<div class="row build"><div id="buildStatus">' +
    (message
      ? esc(message)
      : file
        ? "Both PDFs are up to date."
        : "Build both documents to download your pack.") +
    "</div>" +
    primary("build", "Build PDFs", "refresh") +
    "</div></section>" +
    pdfReview() +
    '<div class="card block"><div class="row"><h2>Downloads</h2><button class="primary" data-download="bundle" ' +
    (!files ? "disabled" : "") +
    ">" +
    icon("download") +
    'Download ZIP</button></div><div id="downloads">' +
    (files
      ? ["resume", "letter"]
          .map(
            (k) =>
              '<div class="row fileRow"><div><strong>' +
              (k === "resume" ? "Résumé" : "Cover letter") +
              "</strong><p>" +
              esc(files[k].filename) +
              "</p>" +
              (files[k].pages > 1
                ? '<p class="warning">This document is ' +
                  files[k].pages +
                  " pages. Shorten it for a one-page layout. Preview shows page one.</p>"
                : "") +
              '</div><div class="actions">' +
              ["pdf", "tex"]
                .map(
                  (ext) =>
                    '<button class="outline" data-download="' +
                    k +
                    "." +
                    ext +
                    '">' +
                    icon("download", 16) +
                    "." +
                    ext +
                    "</button>",
                )
                .join("") +
              "</div></div>",
          )
          .join("")
      : "<p>Downloads become available after a successful build.</p>") +
    "</div><hr>" +
    eligibility() +
    '</div><div class="bottom">' +
    action("step2", "Review fit", "back") +
    "</div>"
  );
}
function library() {
  const saved = read("packs", []);
  return (
    '<div class="row pageTop"><h1>My packs</h1>' +
    primary("new", "New pack", "plus") +
    '</div><section class="card block">' +
    (saved
      .map(
        (p) =>
          '<div class="row fileRow"><div><h3>' +
          esc(p.job.role) +
          "</h3><p>" +
          esc(p.job.company) +
          " · " +
          new Date(p.time).toLocaleDateString() +
          '</p></div><div class="actions"><button class="outline" data-open="' +
          p.id +
          '">Open ' +
          icon("arrow") +
          '</button><button aria-label="Delete pack" data-delete="' +
          p.id +
          '">' +
          icon("trash") +
          "</button></div></div>",
      )
      .join("") ||
      "<h2>No saved packs yet</h2><p>Choose “Save pack” after analyzing a posting to keep it here.</p>") +
    "</section>" +
    privacy
  );
}
function reset() {
  step = 1;
  packs = false;
  mode = "url";
  job = blank();
  docs = {};
  files = result = packId = null;
  message = "";
  active = "resume";
  render();
}
async function compare() {
  result = await api("analyze", { job, master });
  job = result.job;
}
async function analyze() {
  if (mode === "url") {
    const url = job.url;
    try {
      const fetched = await api("fetch", { url });
      job = { ...fetched, sourceClosed: fetched.closed, url };
      if (!job.company || !job.role || job.jd.length < 5) {
        mode = "paste";
        message =
          (job.closed ? "This posting is closed or expired. " : "") +
          "Check the extracted text and fill in missing details.";
        return render();
      }
    } catch (error) {
      mode = "paste";
      job = { ...blank(), url };
      message =
        error.message +
        " Paste the description and enter company and role below.";
      return render();
    }
  }
  await compare();
  step = 2;
  message = "";
  files = null;
  docs = {};
  render();
}
async function build() {
  message = "";
  const editor = $("content");
  if (editor) editor.readOnly = true;
  $("buildStatus").textContent = "Compiling both PDFs locally…";
  try {
    files = await api("export", { docs, master, job });
  } catch (error) {
    files = null;
    message = error.message;
  }
  render(false);
}
function save() {
  const saved = read("packs", []);
  packId = packId || crypto.randomUUID();
  write("packs", [
    { id: packId, time: Date.now(), job, docs },
    ...saved.filter((p) => p.id !== packId),
  ]);
  toast("Pack saved in this browser.");
}
function download(key) {
  if (!files) return;
  const [kind, ext] = key.split("."),
    item = files[kind];
  const data =
    ext === "tex"
      ? item.tex
      : Uint8Array.from(atob(ext ? item.pdf : item.data), (x) =>
          x.charCodeAt(0),
        );
  const blob = new Blob([data], {
    type:
      ext === "tex"
        ? "text/plain"
        : ext
          ? "application/pdf"
          : "application/zip",
  });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = item.filename + (ext ? "." + ext : "");
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}
function discard() {
  return (
    !docs.resume ||
    confirm("Leave this pack? Unsaved document changes will be lost.")
  );
}
async function run(button) {
  const { action: a, open, download: key, delete: del } = button.dataset;
  if (key) return download(key);
  if (open) {
    const target = read("packs", []).find((p) => p.id === open);
    if (!discard()) return;
    job = target.job;
    docs = target.docs;
    packId = open;
    mode = "paste";
    files = null;
    message = "";
    active = "resume";
    await compare();
    step = docs.resume ? 3 : 2;
    packs = false;
    render();
    if (step === 3) await build();
    return;
  }
  if (del) {
    if (confirm("Delete this saved pack from this browser?")) {
      write(
        "packs",
        read("packs", []).filter((p) => p.id !== del),
      );
      if (packId === del) packId = null;
      render(false);
    }
    return;
  }
  switch (a) {
    case "close":
      dialog.close();
      break;
    case "privacy":
      modal(
        "Local only",
        "<p>Your master résumé starts in a local file. Edits and saved packs stay in this browser’s local storage. Use a private device. Clearing site data removes these edits and packs.</p><p>Only analyzing a URL contacts the posting site. Generation, comparison and LaTeX compilation run on this computer. JobPack does not submit applications or send messages.</p>",
      );
      break;
    case "master":
      editMaster();
      break;
    case "saveMaster": {
      if (!$("masterForm").reportValidity()) return;
      const next = Object.fromEntries(new FormData($("masterForm")));
      if (!next.name.trim()) {
        alert("Enter a full name.");
        return;
      }
      write("master", next);
      master = next;
      dialog.close();
      if (step > 1) await compare();
      files = null;
      message = docs.resume
        ? "Profile changed. Regenerate each document to refresh the text."
        : "";
      render(false);
      toast(
        docs.resume
          ? "Master saved. Regenerate to update existing text."
          : "Master résumé saved locally.",
      );
      break;
    }
    case "new":
      if (discard()) reset();
      break;
    case "workspace":
      packs = false;
      render();
      break;
    case "packs":
      packs = true;
      render();
      break;
    case "save":
      save();
      break;
    case "url":
    case "paste":
      mode = a;
      message = "";
      render(false);
      break;
    case "example":
      if (discard()) {
        reset();
        job = { ...blank(), ...example };
        mode = "paste";
        message =
          "Fictional example · Edit the details or select Analyze to try it.";
        render();
      }
      break;
    case "analyze":
      if ($("jobForm").reportValidity() && discard()) await analyze();
      break;
    case "editJob":
    case "step1":
      step = 1;
      mode = "paste";
      message = job.sourceClosed ? "Source marked closed or expired." : "";
      render();
      break;
    case "step2":
      step = 2;
      message = "";
      render();
      break;
    case "resume":
    case "letter":
      active = a;
      render(false);
      break;
    case "generate":
    case "regenerate": {
      const kind = a === "generate" ? "both" : active;
      if (
        kind === "both" &&
        docs.resume &&
        !confirm(
          "Generate both documents again? This replaces the current edits.",
        )
      )
        return;
      if (
        a === "regenerate" &&
        !confirm(
          "Replace the current " +
            (active === "resume" ? "résumé" : "cover letter") +
            " with new text from your master résumé?",
        )
      )
        return;
      Object.assign(docs, await api("generate", { job, master, kind }));
      files = null;
      message = "";
      step = 3;
      render(a === "generate");
      await build();
      break;
    }
    case "build":
      await build();
      break;
    case "extracted":
      if (files)
        modal(
          "Extracted PDF text",
          '<h3>Résumé</h3><pre class="extracted">' +
            esc(files.resume.text) +
            '</pre><h3>Cover letter</h3><pre class="extracted">' +
            esc(files.letter.text) +
            "</pre>",
          true,
        );
      break;
    case "zoom":
      if (files)
        modal(
          "PDF preview · Page 1",
          '<img class="full" alt="First page" src="data:image/png;base64,' +
            files[active].preview +
            '">',
          true,
        );
      break;
  }
}
document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  e.preventDefault();
  if (busy) return;
  busy = true;
  readForm();
  const previous = b.innerHTML;
  const waiting = {
    analyze: "Analyzing…",
    generate: "Generating…",
    build: "Compiling…",
    regenerate: "Generating…",
  }[b.dataset.action];
  if (waiting) {
    b.textContent = waiting;
    document.body.classList.add("working");
  }
  try {
    await run(b);
  } catch (error) {
    toast(error.message);
  } finally {
    busy = false;
    document.body.classList.remove("working");
    if (waiting && b.isConnected) b.innerHTML = previous;
  }
});
document.addEventListener("submit", (e) => e.preventDefault());
app.addEventListener("input", (e) => {
  if (e.target.id === "content") {
    docs[active] = e.target.value;
    files = null;
    $("pdfReview")?.remove();
    $("preview").innerHTML = "<p>Rebuild to see your changes.</p>";
    $("downloads").textContent = "Rebuild PDFs to refresh downloads.";
    $("buildStatus").textContent = "Content changed. Rebuild both PDFs.";
    app.querySelector("[data-download]").disabled = true;
    const zoom = app.querySelector('[data-action="zoom"]');
    if (zoom) zoom.remove();
  }
});
async function init() {
  master = read("master", null) || (await api("profile"));
  render();
}
init().catch(
  (e) => (app.textContent = "Unable to load the local profile. " + e.message),
);
