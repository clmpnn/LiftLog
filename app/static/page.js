// The pages work without this file. It adds a few conveniences.

const now = new Date();

// 1. Times arrive in UTC. Show them in the reader's own time zone. Leave out
//    the date when it is the same day as the one the page compares with, and
//    the year when it is this year.
for (const element of document.querySelectorAll("time")) {
  const moment = new Date(element.dateTime);
  const compareWith = element.dataset.sameDayAs;
  const otherDay = compareWith === "now" ? now : new Date(compareWith);
  const format = { hour: "numeric", minute: "2-digit" };
  if (moment.toDateString() !== otherDay.toDateString()) {
    Object.assign(format, { weekday: "short", day: "numeric", month: "short" });
    if (moment.getFullYear() !== now.getFullYear()) format.year = "numeric";
  }
  element.textContent = moment.toLocaleString(undefined, format);
}

// 2. Fields for a time hold UTC as well. Show them in the reader's time zone too,
//    and send UTC back. A time that is left alone goes back exactly as it came.
//    (Safari before version 15 has no formdata event. There, they stay in UTC.)

/** Shift a value like 2026-12-26T18:05 from one time zone to the other. */
function shift(value, { toUtc }) {
  const moment = new Date(toUtc ? value : `${value}Z`);
  if (isNaN(moment)) return value;
  const offset = toUtc ? 0 : moment.getTimezoneOffset() * 60_000;
  return new Date(moment - offset).toISOString().slice(0, 16);
}

for (const field of document.querySelectorAll('input[type="datetime-local"]')) {
  if (!("onformdata" in window)) break;
  const utc = field.value;
  const local = shift(utc, { toUtc: false });
  field.value = local;
  field.labels[0].querySelector(".utc").remove();
  field.form.addEventListener("formdata", ({ formData }) => {
    const unchanged = field.value === local;
    formData.set(field.name, unchanged ? utc : shift(field.value, { toUtc: true }));
  });
}

// 3. The sets on the edit page end with empty rows for new ones. When the last
//    row is used, add another.
const rows = document.querySelector(".set-rows");
rows?.addEventListener("input", () => {
  const last = rows.lastElementChild;
  if ([...last.querySelectorAll("input")].every((input) => !input.value)) return;
  const number = rows.children.length;
  // The HTML of a row does not contain what was typed into it.
  const html = last.outerHTML.replaceAll(`sets.${number - 1}.`, `sets.${number}.`);
  last.insertAdjacentHTML("afterend", html);
});

// 4. A double tap would send a form twice and save the same set twice.
//    Ignore every submit after the first.
const forms = document.querySelectorAll("form");
for (const form of forms) {
  form.addEventListener("submit", (event) => {
    if (form.dataset.sent) event.preventDefault();
    form.dataset.sent = "yes";
  });
}
// Coming back with the Back button can restore the page as it was left.
addEventListener("pageshow", () => {
  for (const form of forms) delete form.dataset.sent;
});
