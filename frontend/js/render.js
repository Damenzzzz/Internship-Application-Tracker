import { calendarParts, dueLabel, formatDeadline, formatTimestamp, formatWeek, relativeDay } from "./dates.js";
import {
  NEXT_ACTIONS,
  ROUTE_STOPS,
  STATUSES,
  STATUS_DESCRIPTIONS,
  describeRoute,
  isFinal,
  stageIndex,
  statusSlug,
} from "./status.js";

export function el(tag, options = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(options)) {
    if (value === null || value === undefined || value === false) {
      continue;
    }
    if (key === "text") {
      node.textContent = String(value);
    } else if (key === "className") {
      node.className = value;
    } else if (key === "dataset") {
      Object.assign(node.dataset, value);
    } else if (key.startsWith("on") && typeof value === "function") {
      node.addEventListener(key.slice(2), value);
    } else {
      node.setAttribute(key, value === true ? "" : String(value));
    }
  }
  for (const child of [].concat(children)) {
    if (child === null || child === undefined || child === false) {
      continue;
    }
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function hiddenText(text) {
  return el("span", { className: "visually-hidden", text });
}

export function stamp(status, { large = false } = {}) {
  return el("span", { className: `stamp stamp-${statusSlug(status)}${large ? " stamp-large" : ""}` }, [
    hiddenText("Status: "),
    status,
  ]);
}

function routeTicks(status) {
  const reached = stageIndex(status);
  const ticks = ROUTE_STOPS.map((stop, index) =>
    el("i", { className: index <= reached ? "tick tick-on" : "tick" }),
  );
  return el(
    "span",
    { className: `ticks${status === "Rejected" ? " ticks-closed" : ""}`, "aria-hidden": "true" },
    ticks,
  );
}

function companyInitial(company) {
  const letter = String(company || "").trim().charAt(0);
  return letter ? letter.toUpperCase() : "?";
}

function logoUrl(website) {
  return `/api/logos/${encodeURIComponent(website)}`;
}

function companyLogo(website, { lazy = true } = {}) {
  const image = el("img", {
    className: "company-logo",
    src: logoUrl(website),
    alt: "",
    width: 32,
    height: 32,
    loading: lazy ? "lazy" : null,
    decoding: "async",
  });
  const holder = () => image.closest("[data-logo]");
  image.addEventListener("load", () => holder()?.classList.add("has-logo"), { once: true });
  image.addEventListener("error", () => image.remove(), { once: true });
  return image;
}

function folderTab(application) {
  return el("span", { className: "folder-tab", "aria-hidden": "true", dataset: { logo: "" } }, [
    el("span", { className: "folder-initial", text: companyInitial(application.company) }),
    application.website ? companyLogo(application.website) : null,
  ]);
}

function websiteLink(website) {
  if (!website) {
    return el("dd", { className: "muted-value", text: "Not added" });
  }
  return el("dd", {}, [
    el("a", {
      className: "website-link",
      href: `https://${website}`,
      target: "_blank",
      rel: "noopener noreferrer",
      text: website,
    }, [hiddenText(" (opens in a new tab)")]),
  ]);
}

export const PRIORITY_NOTES = {
  Dream: "The role I want most",
  Target: "A realistic, good fit",
  Backup: "A safety option",
};

function priorityMark(priority) {
  if (!priority || priority === "Target") {
    return null;
  }
  return el("span", { className: `priority priority-${priority.toLowerCase()}` }, [hiddenText("Priority "), priority]);
}

export function folderCard(application, selectedId) {
  const due = dueLabel(application.deadline, application.status, isFinal(application.status));
  const isSelected = String(application.id) === String(selectedId);
  return el("li", { className: "folder-item" }, [
    el(
      "button",
      {
        type: "button",
        className: "folder",
        dataset: { id: String(application.id), status: statusSlug(application.status) },
        "aria-current": isSelected ? "true" : null,
      },
      [
        folderTab(application),
        el("span", { className: "folder-body" }, [
          el("span", { className: "folder-company", text: application.company }),
          el("span", { className: "folder-position", text: application.position }),
          el("span", { className: "folder-meta" }, [
            el("span", { className: "folder-deadline" }, [hiddenText("Deadline "), formatDeadline(application.deadline)]),
            due ? el("span", { className: `due due-${due.tone}`, text: due.text }) : null,
            priorityMark(application.priority),
          ]),
        ]),
        el("span", { className: "folder-side" }, [stamp(application.status), routeTicks(application.status)]),
      ],
    ),
  ]);
}

export function skeletonList(count = 4) {
  const items = Array.from({ length: count }, () =>
    el("li", { className: "folder-item" }, [
      el("span", { className: "folder folder-skeleton", "aria-hidden": "true" }, [
        el("span", { className: "folder-tab" }),
        el("span", { className: "folder-body" }, [
          el("span", { className: "bone bone-wide" }),
          el("span", { className: "bone" }),
          el("span", { className: "bone bone-short" }),
        ]),
      ]),
    ]),
  );
  return el("div", { className: "loading-block" }, [
    el("p", { className: "loading-line", text: "Loading applications…" }),
    el("ul", { className: "folder-list", role: "list" }, items),
  ]);
}

export function emptyFolder({ onCreate }) {
  return el("div", { className: "empty" }, [
    el("img", {
      className: "empty-art",
      src: "/static/img/empty-folder.svg",
      alt: "",
      width: "220",
      height: "170",
    }),
    el("h3", { className: "empty-title", text: "No applications yet" }),
    el("p", {
      className: "empty-text",
      text: "Open a file for the first internship you are considering. Add the company, the role and the deadline, then move it forward as replies arrive.",
    }),
    el("button", { type: "button", className: "button button-primary", text: "Add your first application", onclick: onCreate }),
  ]);
}

export function emptySearch(query, { onClear }) {
  return el("div", { className: "empty empty-filtered" }, [
    el("p", { className: "empty-title", text: `No files match “${query}”.` }),
    el("p", { className: "empty-text", text: "Search looks at the company name and the position. Try a shorter word." }),
    el("button", { type: "button", className: "button button-ghost", text: "Clear search", onclick: onClear }),
  ]);
}

export function emptyFilter(status, { onShowAll }) {
  return el("div", { className: "empty empty-filtered" }, [
    el("p", { className: "empty-title", text: `No applications with status ${status}.` }),
    el("p", { className: "empty-text", text: STATUS_DESCRIPTIONS[status] ? `${status} means: ${STATUS_DESCRIPTIONS[status].toLowerCase()}.` : "" }),
    el("button", { type: "button", className: "button button-ghost", text: "Show all", onclick: onShowAll }),
  ]);
}

export function ledgerFigures(counts) {
  return STATUSES.map((status) =>
    el("div", { className: `figure figure-${statusSlug(status)}` }, [
      el("dt", { text: status }),
      el("dd", { text: String(counts[status] || 0) }),
    ]),
  );
}

export function ledgerBar(counts, total) {
  if (!total) {
    return [el("span", { className: "bar-empty" })];
  }
  return STATUSES.filter((status) => counts[status]).map((status) => {
    const segment = el("span", { className: `bar-segment bar-${statusSlug(status)}` });
    segment.style.flexGrow = String(counts[status]);
    return segment;
  });
}

const STOP_STATE_TEXT = {
  done: "completed",
  current: "current stage",
  ahead: "not reached yet",
  stopped: "rejected at this stage",
  closed: "closed",
};

function routeCaption(status, route) {
  if (status === "Rejected") {
    return route.stoppedAt >= 0
      ? `Closed at the ${ROUTE_STOPS[route.stoppedAt].toLowerCase()} stage. Not selected.`
      : "Closed. Not selected.";
  }
  if (status === "Accepted" || status === "Declined") {
    return `File closed. ${STATUS_DESCRIPTIONS[status]}.`;
  }
  return `Stage ${route.reached + 1} of ${ROUTE_STOPS.length}. ${STATUS_DESCRIPTIONS[status] || ""}.`;
}

function progressFor(route) {
  const value = route.reached < 0 ? 0 : route.reached / (ROUTE_STOPS.length - 1);
  return String(value);
}

export function routeView(status, history, previousStatus) {
  const route = describeRoute(status, history);
  const stops = ROUTE_STOPS.map((stop, index) => {
    let state;
    if (status === "Rejected") {
      state = index < route.stoppedAt ? "done" : index === route.stoppedAt ? "stopped" : "closed";
    } else {
      state = index < route.reached ? "done" : index === route.reached ? "current" : "ahead";
    }
    const label = index === ROUTE_STOPS.length - 1 && route.outcome && route.outcome !== "Rejected" ? route.outcome : stop;
    return el("li", { className: `stop stop-${state}`, dataset: { state } }, [
      el("span", { className: "stop-dot", "aria-hidden": "true" }),
      el("span", { className: "stop-label", text: label }),
      hiddenText(`, ${STOP_STATE_TEXT[state]}`),
    ]);
  });
  const list = el("ol", { className: `route${status === "Rejected" ? " route-closed" : ""}`, "aria-label": "Application route" }, stops);
  const target = progressFor(route);
  if (previousStatus && previousStatus !== status) {
    list.style.setProperty("--progress", progressFor(describeRoute(previousStatus, history)));
    list.classList.add("route-advancing");
    requestAnimationFrame(() => requestAnimationFrame(() => list.style.setProperty("--progress", target)));
  } else {
    list.style.setProperty("--progress", target);
  }
  return el("figure", { className: "route-figure" }, [
    list,
    el("figcaption", { className: "route-caption", text: routeCaption(status, route) }),
  ]);
}

export function historyList(history) {
  if (!history.length) {
    return el("p", { className: "muted", text: "No history recorded yet." });
  }
  const items = history.map((entry) => {
    const change = entry.from_status
      ? [
          el("span", { text: entry.from_status }),
          el("span", { className: "arrow", "aria-hidden": "true", text: " → " }),
          hiddenText(" to "),
          el("span", { text: entry.to_status }),
        ]
      : [`Created as ${entry.to_status}`];
    return el("li", { className: `entry entry-${statusSlug(entry.to_status)}` }, [
      el("p", { className: "entry-change" }, change),
      el("time", { className: "entry-time", datetime: entry.changed_at, text: formatTimestamp(entry.changed_at) }),
    ]);
  });
  return el("ol", { className: "history" }, items);
}

export function detailsSkeleton() {
  return [
    el("p", { className: "loading-line", text: "Opening the file…" }),
    el("span", { className: "bone bone-title", "aria-hidden": "true" }),
    el("span", { className: "bone bone-wide", "aria-hidden": "true" }),
    el("span", { className: "bone bone-route", "aria-hidden": "true" }),
    el("span", { className: "bone", "aria-hidden": "true" }),
    el("span", { className: "bone bone-short", "aria-hidden": "true" }),
  ];
}

export function detailsView(application, history, handlers, options = {}) {
  const due = dueLabel(application.deadline, application.status, isFinal(application.status));
  const actions = NEXT_ACTIONS[application.status] || [];
  const fileNumber = String(application.id).padStart(4, "0");

  const head = el("header", { className: "file-head" }, [
    el("p", { className: "file-number" }, [hiddenText("File number "), `No. ${fileNumber}`]),
    el("div", { className: "file-title" }, [
      application.website
        ? el("span", { className: "file-seal", "aria-hidden": "true", dataset: { logo: "" } }, [
            companyLogo(application.website, { lazy: false }),
          ])
        : null,
      el("h2", { className: "file-company", id: "details-title", tabindex: "-1", text: application.company }),
    ]),
    el("p", { className: "file-position", text: application.position }),
    el("div", { className: "file-stamp" }, [
      stamp(application.status, { large: true }),
      el("p", { className: "file-stamp-note", text: STATUS_DESCRIPTIONS[application.status] || "" }),
    ]),
  ]);

  const facts = el("dl", { className: "facts" }, [
    el("div", {}, [
      el("dt", { text: "Deadline" }),
      el("dd", {}, [
        formatDeadline(application.deadline),
        due ? el("span", { className: `due due-${due.tone}`, text: due.text }) : null,
      ]),
    ]),
    el("div", {}, [
      el("dt", { text: "Priority" }),
      el("dd", {}, [
        el("span", { className: `priority-name priority-${String(application.priority || "Target").toLowerCase()}`, text: application.priority || "Target" }),
        el("span", { className: "fact-note", text: PRIORITY_NOTES[application.priority] || "" }),
      ]),
    ]),
    el("div", {}, [el("dt", { text: "Opened" }), el("dd", { text: formatTimestamp(application.created_at) })]),
    el("div", {}, [el("dt", { text: "Last updated" }), el("dd", { text: formatTimestamp(application.updated_at) })]),
    el("div", {}, [el("dt", { text: "Website" }), websiteLink(application.website)]),
  ]);

  const notes = el("section", { className: "file-section", "aria-labelledby": "notes-title" }, [
    el("h3", { id: "notes-title", text: "Notes" }),
    application.notes
      ? el("p", { className: "notes", text: application.notes })
      : el("p", { className: "muted", text: "No notes yet. Use Edit to add contacts, links or interview prep." }),
  ]);

  const actionButtons = actions.length
    ? el(
        "div",
        { className: "action-row" },
        actions.map((action) =>
          el("button", {
            type: "button",
            className: `button button-${action.tone}`,
            dataset: { transition: action.to },
            text: action.label,
            onclick: (event) => handlers.onStatus(action.to, event.currentTarget),
          }),
        ),
      )
    : el("p", { className: "final-note", text: "Final status. No further changes." });

  const nextStep = el("section", { className: "file-section", "aria-labelledby": "next-step-title" }, [
    el("h3", { id: "next-step-title", text: "Next step" }),
    actionButtons,
    el("p", { className: "inline-alert", id: "status-feedback", role: "alert", hidden: !options.statusMessage, text: options.statusMessage || "" }),
  ]);

  const adviceOutput = el("div", { className: "advice", id: "advice-output", "aria-live": "polite" });
  const nextMove = el("section", { className: "file-section next-move", "aria-labelledby": "next-move-title" }, [
    el("h3", { id: "next-move-title", text: "Next Move" }),
    el("p", {
      className: "muted",
      text: "Optional. Ask for one suggestion based on this file's status and deadline. Only those two facts leave the server.",
    }),
    el("button", {
      type: "button",
      className: "button button-ghost",
      id: "next-move-button",
      text: "Suggest my next move",
      onclick: (event) => handlers.onNextMove(event.currentTarget, adviceOutput),
    }),
    adviceOutput,
  ]);

  const historySection = el("section", { className: "file-section", "aria-labelledby": "history-title" }, [
    el("h3", { id: "history-title", text: "History" }),
    historyList(history),
  ]);

  const tools = el("footer", { className: "file-tools" }, [
    el("button", { type: "button", className: "button button-ghost", text: "Edit", onclick: (event) => handlers.onEdit(event.currentTarget) }),
    el("button", { type: "button", className: "button button-danger-ghost", text: "Delete", onclick: (event) => handlers.onDelete(event.currentTarget) }),
  ]);

  return [
    head,
    routeView(application.status, history, options.previousStatus),
    facts,
    nextStep,
    interviewsSection(application, options.interviews || [], handlers),
    notes,
    checklistSection(options.checklist || [], handlers),
    nextMove,
    historySection,
    tools,
  ];
}

function locationNode(location) {
  if (/^https?:\/\/\S+$/i.test(location)) {
    return el("a", { href: location, target: "_blank", rel: "noopener noreferrer", text: location });
  }
  return location;
}

export function interviewsSection(application, interviews, handlers) {
  const planned = application.status === "Planned";
  const now = Date.now();
  const items = interviews.map((interview) => {
    const past = new Date(interview.scheduled_at).getTime() < now;
    return el("li", { className: `interview${past ? " is-past" : ""}` }, [
      el("div", { className: "interview-head" }, [
        el("time", { className: "interview-when", datetime: interview.scheduled_at, text: formatTimestamp(interview.scheduled_at) }),
        el("span", { className: "interview-relative", text: relativeDay(interview.scheduled_at) }),
        el("span", { className: "interview-kind", text: interview.kind }),
      ]),
      interview.interviewer ? el("p", { className: "interview-line" }, [hiddenText("Interviewer: "), interview.interviewer]) : null,
      interview.location ? el("p", { className: "interview-line interview-location" }, [hiddenText("Where: "), locationNode(interview.location)]) : null,
      interview.notes ? el("p", { className: "interview-notes", text: interview.notes }) : null,
      el("div", { className: "interview-actions" }, [
        el("button", {
          type: "button",
          className: "button button-quiet button-small",
          "aria-label": `Edit the ${interview.kind} interview`,
          text: "Edit",
          onclick: (event) => handlers.onInterviewEdit(interview, event.currentTarget),
        }),
        el("button", {
          type: "button",
          className: "button button-danger-ghost button-small",
          "aria-label": `Remove the ${interview.kind} interview`,
          text: "Remove",
          onclick: (event) => handlers.onInterviewRemove(interview, event.currentTarget),
        }),
      ]),
    ]);
  });

  let body;
  if (items.length) {
    body = el("ol", { className: "interview-list", role: "list" }, items);
  } else if (planned) {
    body = el("p", { className: "muted", text: "Interviews can be scheduled once you have applied." });
  } else {
    body = el("p", { className: "muted", text: "No interviews on file yet." });
  }

  return el("section", { className: "file-section", id: "interviews-section", "aria-labelledby": "interviews-title" }, [
    el("h3", { id: "interviews-title", text: "Interviews" }),
    body,
    planned
      ? null
      : el("button", {
          type: "button",
          className: "button button-ghost button-small interview-add",
          id: "interview-add",
          text: "Schedule interview",
          onclick: (event) => handlers.onInterviewAdd(event.currentTarget),
        }),
  ]);
}

export function agendaItems(upcoming) {
  return upcoming.map((item) => {
    const parts = calendarParts(item.scheduled_at);
    return el("li", { className: "agenda-item" }, [
      el(
        "button",
        {
          type: "button",
          className: "agenda-entry",
          dataset: { applicationId: String(item.application_id) },
          "aria-label": `${item.kind} interview with ${item.company}, ${formatTimestamp(item.scheduled_at)}. Open the file.`,
        },
        [
          el("span", { className: "agenda-date", "aria-hidden": "true" }, [
            el("span", { className: "agenda-day", text: parts.day }),
            el("span", { className: "agenda-month", text: parts.month }),
          ]),
          el("span", { className: "agenda-text", "aria-hidden": "true" }, [
            el("span", { className: "agenda-company", text: item.company }),
            el("span", { className: "agenda-meta", text: `${item.kind} · ${parts.time} · ${relativeDay(item.scheduled_at)}` }),
          ]),
        ],
      ),
    ]);
  });
}

const SUGGESTED_DOCUMENTS = ["CV", "Cover letter", "Transcript", "Portfolio", "References"];

export function checklistSection(items, handlers, message = "") {
  const doneCount = items.filter((item) => item.done).length;
  const progress = items.length
    ? el("div", { className: "checklist-progress" }, [
        el("p", { className: "checklist-count", text: `${doneCount} of ${items.length} ready` }),
        el("span", { className: "checklist-meter", "aria-hidden": "true" }, [
          el("span", { className: "checklist-meter-fill", style: `width: ${Math.round((doneCount / items.length) * 100)}%` }),
        ]),
      ])
    : el("p", { className: "muted", text: "Track what this application needs: a CV, a cover letter, a transcript or anything else." });

  const list = items.length
    ? el(
        "ul",
        { className: "checklist", role: "list" },
        items.map((item) =>
          el("li", { className: `check-item${item.done ? " is-done" : ""}` }, [
            el("input", {
              type: "checkbox",
              id: `check-${item.id}`,
              checked: item.done,
              onchange: (event) => handlers.onChecklistToggle(item, event.currentTarget),
            }),
            el("label", { for: `check-${item.id}`, text: item.label }),
            el("button", {
              type: "button",
              className: "check-remove",
              "aria-label": `Remove ${item.label}`,
              text: "×",
              onclick: (event) => handlers.onChecklistRemove(item, event.currentTarget),
            }),
          ]),
        ),
      )
    : null;

  const input = el("input", {
    id: "checklist-input",
    type: "text",
    maxlength: "80",
    autocomplete: "off",
    placeholder: "Add a document or task",
  });
  const form = el(
    "form",
    {
      className: "checklist-form",
      novalidate: true,
      onsubmit: (event) => {
        event.preventDefault();
        handlers.onChecklistAdd(input.value, input);
      },
    },
    [
      el("label", { for: "checklist-input", className: "visually-hidden", text: "New checklist item" }),
      input,
      el("button", { type: "submit", className: "button button-ghost button-small", text: "Add" }),
    ],
  );

  const present = new Set(items.map((item) => item.label.toLowerCase()));
  const missing = SUGGESTED_DOCUMENTS.filter((label) => !present.has(label.toLowerCase()));
  const suggestions = missing.length
    ? el("div", { className: "chip-row" }, [
        el("span", { className: "chip-row-label", text: "Quick add" }),
        ...missing.map((label) =>
          el("button", {
            type: "button",
            className: "chip",
            "aria-label": `Add ${label}`,
            text: `+ ${label}`,
            onclick: () => handlers.onChecklistAdd(label, input),
          }),
        ),
      ])
    : null;

  return el("section", { className: "file-section", id: "checklist-section", "aria-labelledby": "checklist-title" }, [
    el("h3", { id: "checklist-title", text: "Documents" }),
    progress,
    list,
    form,
    suggestions,
    el("p", { className: "inline-alert", id: "checklist-feedback", role: "alert", hidden: !message, text: message }),
  ]);
}

export function adviceView(result) {
  const source = result?.source === "claude" ? "Claude" : "Rule-based";
  return [
    el("p", { className: "advice-text", text: String(result?.advice || "No suggestion was returned.") }),
    el("p", { className: "advice-source" }, [hiddenText("Source: "), el("span", { className: "badge", text: source })]),
  ];
}

function percent(part, whole) {
  return whole ? Math.round((part / whole) * 100) : 0;
}

export function insightsView(analytics) {
  const funnel = analytics.funnel || [];
  const weekly = analytics.weekly || [];
  const applied = funnel[0]?.count || 0;
  if (!applied) {
    return [
      el("p", {
        className: "agenda-empty",
        text: "Insights appear once you mark your first application as applied.",
      }),
    ];
  }

  const funnelList = el(
    "ol",
    { className: "funnel", role: "list", "aria-label": "How far your applications got" },
    funnel.map((step, index) => {
      const share = percent(step.count, applied);
      const summary = index === 0 ? `${step.count} applied` : `${step.count}, ${share}% of applied`;
      return el("li", { className: "funnel-row", title: `${step.stage}: ${summary}` }, [
        el("span", { className: "funnel-stage", text: step.stage }),
        el("span", { className: "funnel-track", "aria-hidden": "true" }, [
          el("span", { className: "funnel-fill", style: `width: ${Math.max(share, step.count ? 2 : 0)}%` }),
        ]),
        el("span", { className: "funnel-value" }, [
          String(step.count),
          index === 0 ? null : el("span", { className: "funnel-share", text: ` ${share}%` }),
          hiddenText(index === 0 ? " applied" : " of applied"),
        ]),
      ]);
    }),
  );

  const sent = weekly.reduce((sum, week) => sum + week.count, 0);
  const highest = Math.max(1, ...weekly.map((week) => week.count));
  const weeks = el(
    "ol",
    { className: "weekly", role: "list", "aria-label": "Applications sent per week" },
    weekly.map((week) => {
      const label = `Week of ${formatWeek(week.week_start)}: ${week.count} sent`;
      return el("li", { className: "weekly-week", title: label }, [
        el("span", { className: "weekly-column", "aria-hidden": "true" }, [
          el("span", {
            className: "weekly-bar",
            style: `height: ${week.count ? Math.max(8, percent(week.count, highest)) : 0}%`,
          }),
        ]),
        el("span", { className: "weekly-label", "aria-hidden": "true", text: formatWeek(week.week_start) }),
        hiddenText(label),
      ]);
    }),
  );

  return [
    el("div", { className: "insight" }, [
      el("p", { className: "insight-title", text: "How far applications got" }),
      funnelList,
    ]),
    el("div", { className: "insight" }, [
      el("p", { className: "insight-title" }, [`Sent per week · ${sent} in the last ${weekly.length} weeks`]),
      weeks,
    ]),
  ];
}
