"use strict";

// The virtual Ohm's law lab. The server holds the resistance and computes every reading.
// Uses h, show, api, run, button and home from app.js.

const SVG = "http://www.w3.org/2000/svg";

function s(tag, attrs = {}, ...children) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  node.append(...children.flat());
  return node;
}

// A supply, an ammeter in series, the hidden resistor, and a voltmeter across it.
function circuit() {
  const supply = s("text", { x: 68, y: 112 });
  const ammeter = s("text", { x: 180, y: 86, "text-anchor": "middle" });
  const voltmeter = s("text", { x: 180, y: 262, "text-anchor": "middle" });
  const meter = (x, y, letter) => [
    s("circle", { cx: x, cy: y, r: 20, class: "part" }),
    s("text", { x, y: y + 6, "text-anchor": "middle", class: "symbol" }, letter),
  ];
  const svg = s("svg", { viewBox: "0 0 360 272", class: "circuit", role: "img",
    "aria-label": "Circuit: a supply, an ammeter in series with resistor R, and a voltmeter across R" },
  s("path", { class: "conductor", d: "M40 96 V40 H320 V170 H40 V118" }),
  s("path", { class: "conductor", d: "M110 170 V220 H250 V170" }),
  s("circle", { cx: 110, cy: 170, r: 4, class: "joint" }),
  s("circle", { cx: 250, cy: 170, r: 4, class: "joint" }),
  s("path", { class: "plate", d: "M20 96 H60" }),
  s("path", { class: "plate short", d: "M29 118 H51" }),
  s("rect", { x: 140, y: 156, width: 80, height: 28, class: "part" }),
  s("text", { x: 180, y: 175, "text-anchor": "middle", class: "symbol" }, "R = ?"),
  meter(180, 40, "A"),
  meter(180, 220, "V"),
  supply, ammeter, voltmeter);
  return {
    svg,
    set(volts, amps) {
      supply.textContent = `${volts.toFixed(1)} V`;
      voltmeter.textContent = `${volts.toFixed(1)} V`;
      ammeter.textContent = amps === undefined ? "Not recorded" : `${amps.toFixed(2)} A`;
    },
  };
}

// Current against voltage. The best-fit line appears only after submitting.
function graph(readings, resistance) {
  const left = 54, right = 348, top = 12, bottom = 214;
  const highest = Math.max(0.19, ...readings.map((r) => r.current));
  const yMax = Math.ceil(highest / 0.2) * 0.2;
  const x = (v) => left + (v / 6) * (right - left);
  const y = (i) => bottom - (i / yMax) * (bottom - top);

  const grid = [];
  for (let step = 0; step <= 4; step += 1) {
    const current = (yMax * step) / 4;
    grid.push(s("line", { x1: left, x2: right, y1: y(current), y2: y(current), class: "grid" }),
      s("text", { x: left - 7, y: y(current) + 4, "text-anchor": "end" }, current.toFixed(2)));
  }
  for (let v = 0; v <= 6; v += 1) {
    grid.push(s("text", { x: x(v), y: bottom + 17, "text-anchor": "middle" }, String(v)));
  }

  let fit = [];
  if (resistance) {
    const end = Math.min(6, yMax * resistance);
    fit = [s("line", { x1: x(0), y1: y(0), x2: x(end), y2: y(end / resistance), class: "fit" })];
  }

  const points = readings.map((r) => {
    const label = `${r.voltage.toFixed(1)} V, ${r.current.toFixed(2)} A`;
    return s("g", { class: "point" }, s("title", {}, label),
      s("circle", { cx: x(r.voltage), cy: y(r.current), r: 11, class: "target" }),
      s("circle", { cx: x(r.voltage), cy: y(r.current), r: 4.5, class: "mark" }));
  });

  return s("svg", { viewBox: "0 0 360 256", class: "graph", role: "img",
    "aria-label": "Graph of current against voltage. The same values are in the table." },
  grid, fit, points,
  s("text", { x: (left + right) / 2, y: 250, "text-anchor": "middle" }, "Voltage (V)"),
  s("text", { x: 12, y: (top + bottom) / 2, "text-anchor": "middle",
    transform: `rotate(-90 12 ${(top + bottom) / 2})` }, "Current (A)"));
}

async function openLab(fresh = false) {
  labView(await api("POST", `/lab/sessions${fresh ? "?new=true" : ""}`));
}

function labView(session) {
  const readings = [...session.readings];
  const path = `/lab/sessions/${session.session_id}`;
  let done = false;

  const drawing = circuit();
  const slider = h("input", { type: "range", min: session.v_min, max: session.v_max,
    step: 0.5, id: "voltage" });
  slider.value = "1";
  const volts = () => Number(slider.value);
  const setting = h("output", { for: "voltage" });
  const record = h("button", { type: "button", class: "button" }, "Record reading");
  const problem = h("p", { class: "problem", role: "alert" });
  const needed = h("p", { class: "muted", "aria-live": "polite" });
  const table = h("div", { class: "table-wrap" });
  const plot = h("div", { class: "panel" });
  const estimate = h("input", { type: "text", inputmode: "decimal", autocomplete: "off" });
  const check = h("button", { type: "submit", class: "button" }, "Submit resistance");
  const answerProblem = h("p", { class: "problem", role: "alert" });
  const outcome = h("div", { role: "status" });

  function showSetting(amps) {
    setting.textContent = `${volts().toFixed(1)} V`;
    drawing.set(volts(), amps);
  }

  function update(resistance) {
    const voltages = new Set(readings.map((r) => r.voltage)).size;
    const ready = readings.length >= 5 && voltages >= 4;
    needed.textContent = ready
      ? "You have enough readings. Work out the resistance below, or record more."
      : `Take at least 5 readings at 4 or more different voltages. So far: ${readings.length} at ${voltages}.`;
    check.disabled = done || !ready;
    record.disabled = done || readings.length >= session.max_readings;
    plot.replaceChildren(graph(readings, resistance));
    table.replaceChildren(h("table", {},
      h("thead", {}, h("tr", {}, h("th", {}, "Reading"), h("th", {}, "Voltage (V)"),
        h("th", {}, "Current (A)"))),
      h("tbody", {}, readings.length
        ? readings.map((r) => h("tr", {}, h("td", {}, String(r.reading_no)),
          h("td", {}, r.voltage.toFixed(1)), h("td", {}, r.current.toFixed(2))))
        : h("tr", {}, h("td", { colspan: 3, class: "muted" }, "No readings yet.")))));
  }

  slider.addEventListener("input", () => showSetting());

  record.addEventListener("click", () => run(async () => {
    record.disabled = true;
    problem.textContent = "";
    try {
      const reading = await api("POST", `${path}/readings`, { voltage: volts() });
      readings.push(reading);
      if (reading.voltage === volts()) showSetting(reading.current);
    } catch (error) {
      if (error.code === "NOT_SIGNED_IN") throw error;
      problem.textContent = error.message;
    }
    update();
  }));

  const form = h("form", {
    class: "panel",
    onsubmit: (event) => {
      event.preventDefault();
      run(async () => {
        const text = estimate.value.trim();
        const value = Number(text);
        if (!text || !Number.isFinite(value) || value <= 0) {
          answerProblem.textContent = "Enter the resistance as a number above zero.";
          return;
        }
        answerProblem.textContent = "";
        check.disabled = true;
        let result;
        try {
          result = await api("POST", `${path}/submit`, { resistance: value });
        } catch (error) {
          if (error.code === "NOT_SIGNED_IN") throw error;
          answerProblem.textContent = error.message;
          check.disabled = false;
          return;
        }
        done = true;
        estimate.disabled = true;
        update(result.measured_resistance);
        outcome.replaceChildren(
          h("h3", {}, result.correct ? "Correct" : "Not quite"),
          h("p", {}, `Your readings give a resistance of about ${result.measured_resistance} Ω.`
            + (result.correct ? " The points lie close to one straight line, so the resistance stayed the same as the voltage changed."
              : " Work it out from several rows and compare them. Rows at higher voltages are more precise.")),
          h("div", { class: "actions" },
            button("Try a new resistor", () => run(() => openLab(true)), "quiet"),
            button("See my progress", () => run(home))));
      });
    },
  },
  h("label", { class: "field" }, "What is the resistance of R, in ohms (Ω)?", estimate),
  answerProblem, check, outcome);

  show(
    h("h1", {}, "Ohm's law lab"),
    h("p", {}, "Change the voltage, record the current, and find the resistance of R."),
    h("div", { class: "lab" },
      h("div", { class: "panel" }, drawing.svg,
        h("label", { class: "field", for: "voltage" }, "Supply voltage: ", setting),
        slider, problem,
        h("div", { class: "actions" }, record,
          button("Start again with a new resistor", () => run(() => openLab(true)), "quiet"))),
      plot),
    needed,
    h("div", { class: "lab" }, table, form),
    h("p", {}, button("Back to my progress", () => run(home), "quiet")));
  showSetting();
  update();
}
