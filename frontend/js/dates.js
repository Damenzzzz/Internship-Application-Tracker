const DAY_MS = 24 * 60 * 60 * 1000;

const deadlineFormat = new Intl.DateTimeFormat("en-GB", {
  weekday: "short",
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

const stampFormat = new Intl.DateTimeFormat("en-GB", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

const weekFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });

const todayFormat = new Intl.DateTimeFormat("en-GB", {
  weekday: "long",
  day: "numeric",
  month: "long",
  year: "numeric",
});

export function parseIsoDate(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value || ""));
  if (!match) {
    return null;
  }
  const [, year, month, day] = match.map(Number);
  const utc = Date.UTC(year, month - 1, day);
  const check = new Date(utc);
  if (check.getUTCFullYear() !== year || check.getUTCMonth() !== month - 1 || check.getUTCDate() !== day) {
    return null;
  }
  return utc;
}

function todayUtc() {
  const now = new Date();
  return Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
}

export function daysUntil(deadline) {
  const target = parseIsoDate(deadline);
  if (target === null) {
    return null;
  }
  return Math.round((target - todayUtc()) / DAY_MS);
}

export function formatDeadline(deadline) {
  const target = parseIsoDate(deadline);
  return target === null ? "No valid date" : deadlineFormat.format(new Date(target));
}

export function formatTimestamp(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Unknown time" : stampFormat.format(date);
}

const dayFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric" });
const monthFormat = new Intl.DateTimeFormat("en-GB", { month: "short" });
const timeFormat = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit" });

export function calendarParts(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return { day: "?", month: "", time: "" };
  }
  return { day: dayFormat.format(date), month: monthFormat.format(date), time: timeFormat.format(date) };
}

export function relativeDay(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  const days = Math.round((Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) - todayUtc()) / DAY_MS);
  if (days === 0) {
    return date.getTime() < Date.now() ? "Earlier today" : "Today";
  }
  if (days === 1) {
    return "Tomorrow";
  }
  if (days === -1) {
    return "Yesterday";
  }
  return days > 0 ? `In ${plural(days, "day")}` : `${plural(-days, "day")} ago`;
}

export function toLocalInput(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  const pad = (number) => String(number).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function formatToday() {
  return todayFormat.format(new Date());
}

function plural(count, word) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

export function dueLabel(deadline, status, isFinalStatus) {
  if (isFinalStatus) {
    return null;
  }
  const days = daysUntil(deadline);
  if (days === null) {
    return null;
  }
  if (days > 1) {
    return { text: `Due in ${plural(days, "day")}`, tone: days <= 3 ? "soon" : "calm" };
  }
  if (days === 1) {
    return { text: "Due tomorrow", tone: "soon" };
  }
  if (days === 0) {
    return { text: "Due today", tone: "soon" };
  }
  if (status === "Planned") {
    return { text: `Overdue by ${plural(-days, "day")}`, tone: "late" };
  }
  return { text: `Deadline passed ${plural(-days, "day")} ago`, tone: "calm" };
}

export function formatWeek(value) {
  const start = parseIsoDate(value);
  return start === null ? "" : weekFormat.format(new Date(start));
}
