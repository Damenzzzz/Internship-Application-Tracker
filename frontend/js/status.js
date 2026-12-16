export const STATUSES = [
  "Planned",
  "Applied",
  "Interview",
  "Offer",
  "Accepted",
  "Declined",
  "Rejected",
];

export const STATUS_DESCRIPTIONS = {
  Planned: "Preparing to apply",
  Applied: "Application sent, waiting for a reply",
  Interview: "In the interview process",
  Offer: "Offer received, decision pending",
  Accepted: "Offer accepted",
  Declined: "Offer declined",
  Rejected: "Not selected",
};

const FINAL_STATUSES = new Set(["Accepted", "Declined", "Rejected"]);

export const NEXT_ACTIONS = {
  Planned: [{ to: "Applied", label: "Mark as applied", tone: "primary" }],
  Applied: [
    { to: "Interview", label: "Move to interview", tone: "primary" },
    { to: "Rejected", label: "Mark as rejected", tone: "danger" },
  ],
  Interview: [
    { to: "Offer", label: "Record an offer", tone: "primary" },
    { to: "Rejected", label: "Mark as rejected", tone: "danger" },
  ],
  Offer: [
    { to: "Accepted", label: "Accept offer", tone: "primary" },
    { to: "Declined", label: "Decline offer", tone: "quiet" },
  ],
  Accepted: [],
  Declined: [],
  Rejected: [],
};

export const ROUTE_STOPS = ["Planned", "Applied", "Interview", "Offer", "Decision"];

const STAGE_INDEX = {
  Planned: 0,
  Applied: 1,
  Interview: 2,
  Offer: 3,
  Accepted: 4,
  Declined: 4,
};

export function isFinal(status) {
  return FINAL_STATUSES.has(status);
}

export function isKnownStatus(status) {
  return STATUSES.includes(status);
}

export function statusSlug(status) {
  return isKnownStatus(status) ? status.toLowerCase() : "unknown";
}

export function stageIndex(status) {
  return status in STAGE_INDEX ? STAGE_INDEX[status] : -1;
}

export function describeRoute(status, history) {
  const entries = Array.isArray(history) ? history : [];
  if (status !== "Rejected") {
    return { reached: stageIndex(status), stoppedAt: -1, outcome: isFinal(status) ? status : null };
  }
  const rejection = [...entries].reverse().find((entry) => entry.to_status === "Rejected");
  const stoppedAt = rejection ? stageIndex(rejection.from_status) : -1;
  return { reached: stoppedAt, stoppedAt, outcome: "Rejected" };
}
