"use strict";

// Screens for learners and teachers. All text from the server is added as text
// nodes, never as HTML, so an imported name cannot run code in the page.

const view = document.getElementById("view");
const bar = document.getElementById("bar");

// Must match UNITS in core/marking.py.
const UNITS = ["V", "mV", "A", "mA", "Ω", "mΩ", "kΩ"];
const STATUS = {
  not_started: "Not tested yet",
  developing: "Developing",
  nearly_there: "Nearly there",
  mastered: "Mastered",
};

let user = null;
let quiz = null;

// ---- Helpers ----

// An estimate never claims certainty, so it stops at 99.
const asPercent = (p) => Math.min(99, Math.round(p * 100));

function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === false || value === null || value === undefined) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat().filter((c) => c !== null && c !== false && c !== undefined));
  return node;
}

function show(...nodes) {
  view.replaceChildren(...nodes.flat().filter(Boolean));
  view.focus({ preventScroll: true });
  window.scrollTo(0, 0);
}

function button(text, onclick, extra = "") {
  return h("button", { type: "button", class: `button ${extra}`, onclick }, text);
}

class Failure extends Error {
  constructor(status, code, message, body) {
    super(message);
    Object.assign(this, { status, code, body });
  }
}

async function api(method, path, body) {
  const options = { method, headers: {} };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(`/api/v1${path}`, options);
  } catch {
    throw new Failure(0, "NETWORK", "Cannot reach the server. Check that it is running.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = data?.error;
    throw new Failure(response.status, error?.code,
      error?.message || "The server could not do that. Try again.", data);
  }
  return data;
}

// Runs a screen or an action and turns any failure into something the user can act on.
async function run(task) {
  try {
    await task();
  } catch (error) {
    if (error.code === "NOT_SIGNED_IN") {
      signedOut("Your session ended. Sign in again.");
      return;
    }
    if (!(error instanceof Failure)) console.error(error);
    show(h("div", { class: "narrow panel" },
      h("h1", {}, "That did not work"),
      h("p", { role: "alert" }, error.message),
      button(user ? "Go to my home page" : "Try again", () => run(home))));
  }
}

// ---- Saved draft, so a page reload does not lose the answers ----

const draftKey = () => `draft:${user.learner_id}`;

function saveDraft() {
  try { sessionStorage.setItem(draftKey(), JSON.stringify(quiz)); } catch { /* optional */ }
}

function readDraft() {
  try { return JSON.parse(sessionStorage.getItem(draftKey())); } catch { return null; }
}

function dropDraft() {
  quiz = null;
  try { sessionStorage.removeItem(draftKey()); } catch { /* optional */ }
}

// ---- Sign-in ----

function signedOut(message) {
  user = null;
  quiz = null;
  bar.hidden = true;
  const email = h("input", { type: "email", name: "email", required: true,
    autocomplete: "username", maxlength: 254 });
  const password = h("input", { type: "password", name: "password", required: true,
    autocomplete: "current-password", maxlength: 128 });
  const problem = h("p", { class: "problem", role: "alert" }, message || "");
  const submit = h("button", { type: "submit", class: "button" }, "Sign in");
  const form = h("form", {
    class: "panel",
    onsubmit: async (event) => {
      event.preventDefault();
      submit.disabled = true;
      problem.textContent = "";
      try {
        const data = await api("POST", "/auth/login",
          { email: email.value, password: password.value });
        user = data.user;
        await run(home);
      } catch (error) {
        problem.textContent = error.message;
        submit.disabled = false;
      }
    },
  },
  h("label", { class: "field" }, "School email", email),
  h("label", { class: "field" }, "Password", password),
  problem,
  submit);
  show(h("div", { class: "signin" },
    h("h1", {}, "Academic Intelligence"),
    h("p", { class: "muted" }, "Find out what to practise next."),
    form));
}

document.getElementById("logout").addEventListener("click", () => run(async () => {
  if (user?.learner_id) dropDraft();
  await api("POST", "/auth/logout");
  signedOut();
}));

async function home() {
  if (!user) user = await api("GET", "/me");
  bar.hidden = false;
  document.getElementById("who").textContent = `${user.name}, ${user.organization.name}`;
  if (user.roles.includes("learner")) return learnerHome();
  if (user.roles.includes("teacher")) return teacherHome(user.classes[0]);
  show(h("div", { class: "narrow panel" },
    h("h1", {}, "Administrator"),
    h("p", {}, "There is no administrator screen yet. Class import is available in the API reference."),
    h("a", { href: "/docs" }, "Open the API reference")));
}

// ---- Learner: progress ----

function meter(competency) {
  const tested = competency.evidence_count > 0;
  const percent = asPercent(competency.p_known);
  let track = null;
  if (tested) {
    const fill = h("div", { class: "fill" });
    fill.style.width = `${percent}%`;
    track = h("div", { class: "track", "aria-hidden": "true" }, fill);
  }
  const answers = competency.evidence_count === 1 ? "1 result" : `${competency.evidence_count} results`;
  return h("li", {},
    h("div", { class: "meter-head" },
      h("strong", {}, competency.name),
      h("span", { class: tested ? "" : "muted" },
        tested ? `${STATUS[competency.status]}, about ${percent}% (${answers})` : STATUS.not_started)),
    track);
}

async function learnerHome() {
  const data = await api("GET", `/learners/${user.learner_id}/mastery`);
  const tested = data.competencies.some((c) => c.evidence_count > 0);
  const draft = readDraft();

  const action = draft
    ? button("Continue the diagnostic", () => { quiz = draft; question(quiz.index); })
    : button(tested ? "Take the diagnostic again" : "Take the diagnostic",
      () => run(startDiagnostic), tested ? "quiet" : "");

  let revisit;
  if (data.suspected.length) {
    revisit = h("div", { class: "panel" },
      h("ul", {}, data.suspected.map((s) => h("li", {}, s.learner_message))));
  } else {
    revisit = h("p", {}, tested
      ? "Nothing is flagged right now."
      : "Answer the 8 questions to find out what to practise.");
  }

  show(h("div", { class: "narrow" },
    h("h1", {}, `Hello, ${user.name}`),
    action,
    tested ? h("p", { class: "muted" },
      "A retake updates your list to revisit. Only your first answer to each question changes the estimates.") : null,
    h("h2", {}, "Practise in the lab"),
    h("p", {}, "Take readings from a circuit and find an unknown resistance."),
    button("Open the Ohm's law lab", () => run(() => openLab()), "quiet"),
    h("h2", {}, "To revisit"),
    revisit,
    h("h2", {}, "Your progress"),
    h("p", { class: "muted" },
      "Each percentage is an estimate from your answers and lab work, not a mark."),
    h("ul", { class: "meters" }, data.competencies.map(meter))));
}

// ---- Learner: diagnostic ----

async function startDiagnostic() {
  const { items } = await api("GET", "/diagnostic");
  const { attempt_id } = await api("POST", "/attempts");
  quiz = { attemptId: attempt_id, items, index: 0, answers: {}, seconds: {}, saved: {} };
  saveDraft();
  question(0);
}

// Time on the current question, not counting time while the tab is hidden.
let clock = null;

function startClock() { clock = { since: document.hidden ? null : performance.now(), total: 0 }; }

function stopClock() {
  if (!clock) return 0;
  if (clock.since !== null) clock.total += (performance.now() - clock.since) / 1000;
  const total = clock.total;
  clock = null;
  return total;
}

document.addEventListener("visibilitychange", () => {
  if (!clock) return;
  if (document.hidden && clock.since !== null) {
    clock.total += (performance.now() - clock.since) / 1000;
    clock.since = null;
  } else if (!document.hidden && clock.since === null) {
    clock.since = performance.now();
  }
});

function question(index) {
  quiz.index = index;
  saveDraft();
  const item = quiz.items[index];
  const last = index === quiz.items.length - 1;
  const previous = quiz.answers[item.id] || {};
  const problem = h("p", { class: "problem", role: "alert" });

  let inputs;
  let read; // returns the answer, or null if it is not complete
  if (item.kind === "numeric") {
    const value = h("input", { type: "text", inputmode: "decimal", autocomplete: "off" });
    value.value = previous.text || "";
    const unit = h("select", {},
      h("option", { value: "" }, "Choose a unit"),
      UNITS.map((u) => h("option", { value: u }, u)));
    unit.value = previous.unit || "";
    inputs = h("div", { class: "numeric" },
      h("label", {}, "Your answer", value),
      h("label", {}, "Unit", unit));
    read = () => {
      const text = value.value.trim();
      const number = Number(text);
      if (!text || !Number.isFinite(number) || !unit.value) return null;
      return { send: { value: number, unit: unit.value }, keep: { text, unit: unit.value } };
    };
  } else {
    inputs = item.options.map((option) => h("label", { class: "option" },
      h("input", { type: "radio", name: "option", value: option.label,
        checked: previous.option === option.label }),
      h("span", {}, option.text)));
    read = () => {
      const checked = view.querySelector("input[name=option]:checked");
      return checked ? { send: { option: checked.value }, keep: { option: checked.value } } : null;
    };
  }

  // Saves the answer on screen (if there is one), then moves on.
  let busy = false;
  async function leave(next, required) {
    if (busy) return;
    const answer = read();
    if (!answer && required) {
      problem.textContent = item.kind === "numeric"
        ? "Enter a number and choose a unit."
        : "Choose one answer.";
      return;
    }
    busy = true;
    quiz.seconds[item.id] = Math.min(3600, (quiz.seconds[item.id] || 0) + stopClock());
    try {
      if (answer) {
        await api("PUT", `/attempts/${quiz.attemptId}/responses/${item.id}`,
          { answer: answer.send, time_spent_s: quiz.seconds[item.id] });
        quiz.answers[item.id] = answer.keep;
        quiz.saved[item.id] = true;
        saveDraft();
      }
      await next();
    } catch (error) {
      if (error.status === 404 || error.code === "ATTEMPT_CLOSED") {
        dropDraft();
        throw error;
      }
      if (error.code === "NOT_SIGNED_IN") throw error;
      problem.textContent = `${error.message} Your answer is still here.`;
      busy = false;
      startClock();
    }
  }
  const move = (next, required) => run(() => leave(next, required));

  const wire = h("ol", { class: "wire", "aria-label": "Questions" }, quiz.items.map((q, i) => {
    const done = quiz.saved[q.id];
    const joined = i > 0 && done && quiz.saved[quiz.items[i - 1].id];
    return h("li", { class: joined ? "joined" : "" },
      h("button", { type: "button", class: done ? "done" : "",
        "aria-current": i === index ? "step" : false,
        "aria-label": `Question ${i + 1}${done ? ", answered" : ""}`,
        onclick: () => move(() => question(i), false) }, String(i + 1)));
  }));

  const form = h("form", {
    onsubmit: (event) => {
      event.preventDefault();
      move(last ? finish : () => question(index + 1), true);
    },
  },
  h("fieldset", {}, h("legend", {}, item.stem), inputs),
  problem,
  h("div", { class: "row" },
    h("button", { type: "button", class: "button quiet", disabled: index === 0,
      onclick: () => move(() => question(index - 1), false) }, "Back"),
    h("button", { type: "submit", class: "button" }, last ? "Submit answers" : "Next question")));

  show(h("div", { class: "narrow" },
    h("p", { class: "muted" }, `Question ${index + 1} of ${quiz.items.length}`),
    wire,
    form));
  startClock();
}

async function finish() {
  const missing = quiz.items.findIndex((q) => !quiz.saved[q.id]);
  if (missing !== -1) {
    question(missing);
    view.querySelector(".problem").textContent = "Answer this question before you submit.";
    return;
  }
  let result;
  try {
    result = await api("POST", `/attempts/${quiz.attemptId}/submit`);
  } catch (error) {
    if (error.code !== "ALREADY_SUBMITTED") throw error;
    result = error.body.result;
  }
  dropDraft();
  show(h("div", { class: "narrow panel" },
    h("h1", {}, "Answers submitted"),
    h("p", { class: "score" }, `${result.score} out of ${result.max}`),
    h("ul", {}, result.feedback.map((line) => h("li", {}, line))),
    button("See my progress", () => run(home))));
}

// ---- Teacher ----

async function teacherHome(classId) {
  if (!classId) {
    show(h("div", { class: "narrow panel" },
      h("h1", {}, "No class yet"),
      h("p", {}, "Ask your administrator to assign a class to you.")));
    return;
  }
  const path = `/classes/${encodeURIComponent(classId)}`;
  const [ideas, roster, diagnostic] = await Promise.all([
    api("GET", `${path}/ideas`),
    api("GET", `${path}/learners`),
    api("GET", "/diagnostic"),
  ]);
  teacherView(classId, ideas, roster.learners, diagnostic.items);
}

function teacherView(classId, ideas, learners, items) {
  const submitted = learners.filter((l) => l.submitted).length;
  const ideaText = Object.fromEntries(ideas.ideas.map((i) => [i.code, i.text]));
  const stems = new Map(items.map((item, i) => [item.id, `Q${i + 1}: ${item.stem}`]));
  // Only show competencies that someone in the class has been tested on.
  const columns = (learners[0]?.competencies || []).filter((c) =>
    learners.some((l) => l.competencies.some((x) =>
      x.competency === c.competency && x.evidence_count > 0)));
  const untested = (learners[0]?.competencies || []).filter((c) =>
    !columns.some((x) => x.competency === c.competency));

  let filter = null;
  const table = h("div", { class: "table-wrap" });
  const caption = h("p", { class: "muted", "aria-live": "polite" });

  function drawTable() {
    const rows = filter ? learners.filter((l) => l.suspected.includes(filter)) : learners;
    caption.textContent = filter
      ? `${rows.length} learners flagged for "${ideaText[filter]}". Select the gap again to show everyone.`
      : `All ${rows.length} learners, by roll number.`;
    table.replaceChildren(h("table", {},
      h("thead", {}, h("tr", {},
        h("th", { scope: "col" }, "Roll"),
        h("th", { scope: "col" }, "Name"),
        columns.map((c) => h("th", { scope: "col" }, c.name)),
        h("th", { scope: "col" }, "Lab"),
        h("th", { scope: "col" }, "Gaps to revisit"))),
      h("tbody", {}, rows.map((l) => h("tr", {},
        h("td", {}, String(l.roll_number)),
        h("td", {}, l.name),
        columns.map((column) => {
          const c = l.competencies.find((x) => x.competency === column.competency);
          return c.evidence_count
            ? h("td", {}, `${asPercent(c.p_known)}%`,
              h("span", { class: "muted" }, STATUS[c.status]))
            : h("td", { class: "muted" }, "Not tested");
        }),
        h("td", {}, l.lab === "passed" ? "Passed" : l.lab ? "Not passed yet" : "Not done"),
        h("td", {}, !l.submitted ? "No diagnostic yet"
          : l.suspected.map((code) => ideaText[code] || code).join(", ") || "None flagged"))))));
  }

  const buttons = [];
  const gapList = ideas.ideas.map((idea) => {
    const fill = h("span", { class: "fill" });
    fill.style.width = `${(100 * idea.suspected) / ideas.learners}%`;
    const seen = idea.evidence_items.filter((id) => stems.has(id));
    const gap = h("button", {
      type: "button", class: "gap", "aria-pressed": "false",
      onclick: () => {
        filter = filter === idea.code ? null : idea.code;
        buttons.forEach(([code, b]) => b.setAttribute("aria-pressed", String(code === filter)));
        drawTable();
      },
    },
    h("span", { class: "meter-head" },
      h("strong", {}, idea.text),
      h("span", {}, `${idea.suspected} of ${ideas.learners} learners`)),
    h("span", { class: "track", "aria-hidden": "true" }, fill),
    seen.map((id) => h("span", { class: "evidence" }, stems.get(id))));
    buttons.push([idea.code, gap]);
    return h("li", {}, gap);
  });

  const picker = user.classes.length > 1
    ? h("label", { class: "field" }, "Class",
      h("select", { onchange: (e) => run(() => teacherHome(e.target.value)) },
        user.classes.map((c) => h("option", { value: c, selected: c === classId }, c))))
    : null;

  let gaps;
  if (!submitted) gaps = h("p", {}, `No one in ${classId} has submitted the diagnostic yet.`);
  else if (!gapList.length) gaps = h("p", {}, "No common gap is flagged for this class.");
  else gaps = h("ul", { class: "gaps" }, gapList);

  show(
    picker,
    h("h1", {}, `Class ${classId}`),
    h("p", {}, `${submitted} of ${learners.length} learners have submitted the diagnostic.`),
    h("h2", {}, "Where the class is stuck"),
    gapList.length ? h("p", { class: "muted" }, "Select a gap to see which learners share it.") : null,
    gaps,
    h("h2", {}, "Learners"),
    caption,
    table,
    untested.length && submitted
      ? h("p", { class: "muted" },
        `Not tested yet: ${untested.map((c) => c.name).join(", ")}.`)
      : null);
  drawTable();
}

// ---- Start ----

run(async () => {
  try {
    user = await api("GET", "/me");
  } catch (error) {
    if (error.status === 401) return signedOut();
    throw error;
  }
  await home();
});
