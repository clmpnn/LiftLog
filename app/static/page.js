// The pages work without this file. It adds two conveniences.

// 1. Times arrive in UTC. Show them in the reader's own time zone. Leave out
//    the date when it is the same day as the one the page compares with, and
//    the year when it is this year.
const now = new Date();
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

// 2. A double tap would send a form twice and save the same set twice.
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
