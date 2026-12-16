import { NOT_FOUND_MESSAGE, SESSION_ENDED_MESSAGE, api, onSessionExpired } from "./api.js";
import { emailFromToken, hasSession, signIn, signOut, validateCredentials } from "./auth.js";
import { daysUntil, formatTimestamp, formatToday, parseIsoDate, toLocalInput } from "./dates.js";
import {
  adviceView,
  agendaItems,
  checklistSection,
  interviewsSection,
  detailsSkeleton,
  detailsView,
  el,
  emptyFilter,
  emptyFolder,
  emptySearch,
  folderCard,
  insightsView,
  ledgerBar,
  ledgerFigures,
  skeletonList,
} from "./render.js";
import { STATUSES, STATUS_DESCRIPTIONS, statusSlug } from "./status.js";

const byId = (id) => document.getElementById(id);

const els = {
  today: byId("today"),
  sessionBar: byId("session-bar"),
  sessionEmail: byId("session-email"),
  sessionAvatar: byId("session-avatar"),
  profileButton: byId("profile-button"),
  profileDialog: byId("profile-dialog"),
  profileForm: byId("profile-form"),
  profileAvatar: byId("profile-avatar"),
  profileEmail: byId("profile-email"),
  profileSubmit: byId("profile-submit"),
  profileCancel: byId("profile-cancel"),
  passwordForm: byId("password-form"),
  passwordSubmit: byId("password-submit"),
  logoutButton: byId("logout-button"),
  authView: byId("auth-view"),
  authNotice: byId("auth-notice"),
  tabs: [byId("tab-signin"), byId("tab-register")],
  panels: { signin: byId("panel-signin"), register: byId("panel-register") },
  signinForm: byId("signin-form"),
  registerForm: byId("register-form"),
  appView: byId("app-view"),
  banner: byId("banner"),
  bannerMessage: byId("banner-message"),
  bannerRetry: byId("banner-retry"),
  ledgerTitle: byId("ledger-title"),
  ledgerTotal: byId("ledger-total"),
  ledgerFigures: byId("ledger-figures"),
  ledgerBar: byId("ledger-bar"),
  dueSoon: byId("due-soon"),
  overdue: byId("overdue"),
  overdueFigure: byId("overdue-figure"),
  agendaList: byId("agenda-list"),
  agendaEmpty: byId("agenda-empty"),
  insightsBody: byId("insights-body"),
  interviewDialog: byId("interview-dialog"),
  interviewForm: byId("interview-form"),
  interviewTitle: byId("interview-title"),
  interviewIntro: byId("interview-intro"),
  interviewSubmit: byId("interview-submit"),
  interviewCancel: byId("interview-cancel"),
  newApplication: byId("new-application"),
  filterList: byId("filter-list"),
  legendList: byId("legend-list"),
  drawerTitle: byId("drawer-title"),
  drawerCount: byId("drawer-count"),
  listRegion: byId("list-region"),
  searchInput: byId("search-input"),
  sortSelect: byId("sort-select"),
  detailsPanel: byId("details-panel"),
  detailsPlaceholder: byId("details-placeholder"),
  details: byId("details"),
  detailsDialog: byId("details-dialog"),
  detailsDialogBody: byId("details-dialog-body"),
  detailsClose: byId("details-close"),
  formDialog: byId("form-dialog"),
  formTitle: byId("form-title"),
  formIntro: byId("form-intro"),
  applicationForm: byId("application-form"),
  formSubmit: byId("form-submit"),
  formCancel: byId("form-cancel"),
  notesCount: byId("notes-count"),
  deleteDialog: byId("delete-dialog"),
  deleteMessage: byId("delete-message"),
  deleteError: byId("delete-error"),
  deleteConfirm: byId("delete-confirm"),
  deleteCancel: byId("delete-cancel"),
  toastRegion: byId("toast-region"),
};

const wideScreen = window.matchMedia("(min-width: 960px)");
const dialogReturns = new WeakMap();
const TOAST_MS = 4000;
const SEARCH_DELAY_MS = 250;
const PRIORITIES = ["Dream", "Target", "Backup"];
const INTERVIEW_KINDS = ["Phone screen", "Technical", "HR", "Onsite", "Final"];

let sessionGeneration = 0;
let state = emptyState();
let bannerRetry = null;
let searchTimer = 0;

function emptyState() {
  return {
    email: null,
    profile: null,
    filter: "All",
    query: "",
    sort: "deadline",
    all: [],
    visible: [],
    loaded: false,
    listTicket: 0,
    detailsTicket: 0,
    selectedId: null,
    selected: null,
    history: [],
    checklist: [],
    interviews: [],
    editingInterview: null,
    agendaTicket: 0,
    insightsTicket: 0,
    detailsTrigger: null,
    formMode: "create",
    busy: false,
  };
}

function asArray(value) {
  return Array.isArray(value) ? value : [];
}

function isStale(generation) {
  return generation !== sessionGeneration;
}

function toast(message, tone = "success") {
  const item = el("p", { className: `toast toast-${tone}`, text: message });
  els.toastRegion.append(item);
  window.setTimeout(() => {
    item.classList.add("toast-leaving");
    window.setTimeout(() => item.remove(), 240);
  }, TOAST_MS);
}

function showBanner(message, retry) {
  els.bannerMessage.textContent = message;
  bannerRetry = retry || null;
  els.bannerRetry.hidden = !retry;
  els.banner.hidden = false;
}

function hideBanner() {
  els.banner.hidden = true;
  els.bannerMessage.textContent = "";
  bannerRetry = null;
}

async function withBusy(button, busyLabel, task) {
  const label = button.textContent;
  button.disabled = true;
  button.textContent = busyLabel;
  button.closest("form")?.setAttribute("aria-busy", "true");
  try {
    return await task();
  } finally {
    button.disabled = false;
    button.textContent = label;
    button.closest("form")?.removeAttribute("aria-busy");
  }
}

function fieldFor(form, name) {
  const field = form.elements.namedItem(name);
  return field instanceof HTMLElement ? field : null;
}

function clearFormErrors(form) {
  for (const node of form.querySelectorAll("[data-error-for]")) {
    node.textContent = "";
  }
  for (const field of form.querySelectorAll("[aria-invalid]")) {
    field.removeAttribute("aria-invalid");
  }
  const formError = form.querySelector(".form-error");
  if (formError) {
    formError.textContent = "";
    formError.hidden = true;
  }
}

function showFormError(form, message) {
  const formError = form.querySelector(".form-error");
  if (formError) {
    formError.textContent = message;
    formError.hidden = false;
  }
}

function showFieldErrors(form, errors) {
  const leftovers = [];
  let firstInvalid = null;
  for (const [name, message] of Object.entries(errors)) {
    const field = fieldFor(form, name);
    const slot = form.querySelector(`[data-error-for="${name}"]`);
    if (field && slot) {
      slot.textContent = message;
      field.setAttribute("aria-invalid", "true");
      firstInvalid = firstInvalid || field;
    } else {
      leftovers.push(message);
    }
  }
  if (leftovers.length) {
    showFormError(form, leftovers.join(" "));
  }
  firstInvalid?.focus();
}

function openDialog(dialog, trigger, cardId) {
  dialogReturns.set(dialog, { trigger: trigger || document.activeElement, cardId: cardId || null });
  if (!dialog.open) {
    dialog.showModal();
  }
}

function restoreFocus(dialog) {
  const target = dialogReturns.get(dialog);
  dialogReturns.delete(dialog);
  if (!target || els.appView.hidden) {
    return;
  }
  if (target.trigger instanceof HTMLElement && target.trigger.isConnected && !target.trigger.closest("[hidden]")) {
    target.trigger.focus();
    return;
  }
  const card = target.cardId ? findCard(target.cardId) : null;
  const detailsTitle = state.selectedId ? byId("details-title") : null;
  (card || detailsTitle || els.drawerTitle).focus();
}

function closeAllDialogs() {
  for (const dialog of [els.detailsDialog, els.formDialog, els.deleteDialog, els.interviewDialog, els.profileDialog]) {
    dialogReturns.delete(dialog);
    if (dialog.open) {
      dialog.close();
    }
  }
}

function findCard(id) {
  return els.listRegion.querySelector(`.folder[data-id="${CSS.escape(String(id))}"]`);
}

function selectTab(name, moveFocus) {
  for (const tab of els.tabs) {
    const active = tab.dataset.tab === name;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    els.panels[tab.dataset.tab].hidden = !active;
    if (active && moveFocus) {
      tab.focus();
    }
  }
}

function handleTabKeys(event) {
  const index = els.tabs.indexOf(event.currentTarget);
  const moves = { ArrowRight: 1, ArrowLeft: -1, Home: -index, End: els.tabs.length - 1 - index };
  if (!(event.key in moves)) {
    return;
  }
  event.preventDefault();
  const next = els.tabs[(index + moves[event.key] + els.tabs.length) % els.tabs.length];
  selectTab(next.dataset.tab, true);
}

function setAuthNotice(message) {
  els.authNotice.textContent = message || "";
  els.authNotice.hidden = !message;
}

function showAuth(notice) {
  els.appView.hidden = true;
  els.sessionBar.hidden = true;
  els.authView.hidden = false;
  setAuthNotice(notice);
  selectTab("signin", false);
  if (notice) {
    fieldFor(els.signinForm, "email")?.focus();
  }
}

function resetEverything() {
  sessionGeneration += 1;
  state = emptyState();
  closeAllDialogs();
  hideBanner();
  els.toastRegion.replaceChildren();
  els.listRegion.replaceChildren();
  els.ledgerFigures.replaceChildren();
  els.ledgerBar.replaceChildren();
  els.ledgerTotal.textContent = "";
  els.agendaList.replaceChildren();
  els.agendaEmpty.hidden = true;
  els.insightsBody.replaceChildren();
  els.dueSoon.textContent = "0";
  els.overdue.textContent = "0";
  els.sessionEmail.textContent = "";
  els.sessionAvatar.textContent = "";
  els.profileButton.removeAttribute("title");
  window.clearTimeout(searchTimer);
  els.searchInput.value = "";
  els.sortSelect.value = "deadline";
  els.details.replaceChildren();
  els.details.hidden = true;
  els.detailsPlaceholder.hidden = false;
  for (const form of [els.signinForm, els.registerForm, els.applicationForm, els.interviewForm, els.profileForm, els.passwordForm]) {
    form.reset();
    clearFormErrors(form);
  }
  updateNotesCount();
}

function endSession(message) {
  signOut();
  resetEverything();
  showAuth(message);
}

function enterApp(email) {
  hideBanner();
  state.email = email || emailFromToken();
  for (const form of [els.signinForm, els.registerForm]) {
    form.reset();
    clearFormErrors(form);
  }
  setAuthNotice("");
  els.authView.hidden = true;
  els.appView.hidden = false;
  els.sessionBar.hidden = false;
  updateSessionBar();
  loadProfile();
  renderFilters();
  renderLedger();
  closeDetails({ restore: false });
  loadApplications();
}

function initialsFor(name, email) {
  const words = String(name || "").trim().split(/\s+/).filter(Boolean);
  if (words.length) {
    return words.slice(0, 2).map((word) => word.charAt(0).toUpperCase()).join("");
  }
  const letter = String(email || "").trim().charAt(0);
  return letter ? letter.toUpperCase() : "?";
}

function updateSessionBar() {
  const name = state.profile?.full_name || "";
  const email = state.profile?.email || state.email || "";
  els.sessionEmail.textContent = name || email || "Signed in";
  els.sessionAvatar.textContent = initialsFor(name, email);
  els.profileButton.setAttribute("aria-label", `Open your profile${name || email ? `, ${name || email}` : ""}`);
  if (email) {
    els.profileButton.title = email;
  }
}

async function loadProfile() {
  const generation = sessionGeneration;
  try {
    const profile = await api.getProfile();
    if (isStale(generation)) {
      return;
    }
    state.profile = profile;
    state.email = profile.email;
    updateSessionBar();
  } catch (error) {
    if (!isStale(generation) && !error.sessionEnded) {
      updateSessionBar();
    }
  }
}

function fillProfileForm() {
  const form = els.profileForm;
  const profile = state.profile || {};
  fieldFor(form, "full_name").value = profile.full_name || "";
  fieldFor(form, "university").value = profile.university || "";
  fieldFor(form, "major").value = profile.major || "";
  fieldFor(form, "graduation_year").value = profile.graduation_year ?? "";
  fieldFor(form, "target_role").value = profile.target_role || "";
  els.profileEmail.textContent = profile.email || state.email || "";
  els.profileAvatar.textContent = initialsFor(profile.full_name, profile.email || state.email);
}

async function openProfile(trigger) {
  clearFormErrors(els.profileForm);
  clearFormErrors(els.passwordForm);
  els.passwordForm.reset();
  if (!state.profile) {
    await loadProfile();
  }
  fillProfileForm();
  openDialog(els.profileDialog, trigger);
  fieldFor(els.profileForm, "full_name").focus();
}

function readProfileForm() {
  const form = els.profileForm;
  const values = {
    full_name: fieldFor(form, "full_name").value.trim(),
    university: fieldFor(form, "university").value.trim(),
    major: fieldFor(form, "major").value.trim(),
    target_role: fieldFor(form, "target_role").value.trim(),
  };
  const errors = {};
  for (const [name, value] of Object.entries(values)) {
    if (value.length > 120) {
      errors[name] = "Keep this to 120 characters or fewer.";
    }
  }
  const yearText = fieldFor(form, "graduation_year").value.trim();
  if (!yearText) {
    values.graduation_year = null;
  } else if (!/^\d{4}$/.test(yearText) || Number(yearText) < 1990 || Number(yearText) > 2100) {
    errors.graduation_year = "Enter a year between 1990 and 2100.";
  } else {
    values.graduation_year = Number(yearText);
  }
  return { values, errors };
}

async function handleProfileSubmit(event) {
  event.preventDefault();
  const form = els.profileForm;
  clearFormErrors(form);
  const { values, errors } = readProfileForm();
  if (Object.keys(errors).length) {
    showFieldErrors(form, errors);
    return;
  }
  const generation = sessionGeneration;
  await withBusy(els.profileSubmit, "Saving…", async () => {
    try {
      const profile = await api.updateProfile(values);
      if (isStale(generation)) {
        return;
      }
      state.profile = profile;
      updateSessionBar();
      els.profileDialog.close();
      toast("Profile saved.");
    } catch (error) {
      if (isStale(generation) || error.sessionEnded) {
        return;
      }
      if (error.status === 422 && Object.keys(error.fieldErrors).length) {
        showFieldErrors(form, error.fieldErrors);
      } else {
        showFormError(form, error.message);
      }
    }
  });
}

async function handlePasswordSubmit(event) {
  event.preventDefault();
  const form = els.passwordForm;
  clearFormErrors(form);
  const current = fieldFor(form, "current_password").value;
  const next = fieldFor(form, "new_password").value;
  const confirm = fieldFor(form, "confirm_password").value;
  const errors = {};
  if (!current) {
    errors.current_password = "Enter your current password.";
  }
  if (next.length < 8 || next.length > 128) {
    errors.new_password = "Use 8 to 128 characters.";
  } else if (next === current) {
    errors.new_password = "Choose a password that differs from the current one.";
  }
  if (!errors.new_password && confirm !== next) {
    errors.confirm_password = "The two new passwords do not match.";
  }
  if (Object.keys(errors).length) {
    showFieldErrors(form, errors);
    return;
  }
  const generation = sessionGeneration;
  await withBusy(els.passwordSubmit, "Changing…", async () => {
    try {
      await api.changePassword(current, next);
      if (isStale(generation)) {
        return;
      }
      form.reset();
      toast("Password changed. Use the new one next time you sign in.");
      els.passwordSubmit.focus();
    } catch (error) {
      if (isStale(generation) || error.sessionEnded) {
        return;
      }
      if (error.status === 400 && /current password/i.test(error.message)) {
        showFieldErrors(form, { current_password: error.message });
      } else if (error.status === 422 && Object.keys(error.fieldErrors).length) {
        showFieldErrors(form, error.fieldErrors);
      } else {
        showFormError(form, error.message);
      }
    }
  });
}

async function handleSignIn(event) {
  event.preventDefault();
  const form = els.signinForm;
  clearFormErrors(form);
  const email = fieldFor(form, "email").value.trim().toLowerCase();
  const password = fieldFor(form, "password").value;
  const errors = validateCredentials(email, password, { checkLength: false });
  if (Object.keys(errors).length) {
    showFieldErrors(form, errors);
    return;
  }
  await withBusy(byId("signin-submit"), "Signing in…", async () => {
    try {
      await signIn(email, password);
      enterApp(email);
    } catch (error) {
      if (error.status === 401) {
        showFormError(form, "Email or password is incorrect.");
        fieldFor(form, "password").select();
      } else if (error.status === 422) {
        showFieldErrors(form, error.fieldErrors);
      } else {
        showFormError(form, error.message);
      }
    }
  });
}

async function handleRegister(event) {
  event.preventDefault();
  const form = els.registerForm;
  clearFormErrors(form);
  const email = fieldFor(form, "email").value.trim().toLowerCase();
  const password = fieldFor(form, "password").value;
  const errors = validateCredentials(email, password);
  if (Object.keys(errors).length) {
    showFieldErrors(form, errors);
    return;
  }
  await withBusy(byId("register-submit"), "Creating account…", async () => {
    let registered = false;
    try {
      await api.register(email, password);
      registered = true;
      await signIn(email, password);
      enterApp(email);
      toast("Account created. Your dossier is ready.");
    } catch (error) {
      if (registered) {
        selectTab("signin", false);
        fieldFor(els.signinForm, "email").value = email;
        setAuthNotice("Account created. Sign in to open your dossier.");
        fieldFor(els.signinForm, "password").focus();
      } else if (error.status === 409) {
        showFieldErrors(form, { email: "An account with this email already exists. Sign in instead." });
      } else if (error.status === 422) {
        showFieldErrors(form, error.fieldErrors);
      } else {
        showFormError(form, error.message);
      }
    }
  });
}

function handleLogout() {
  signOut();
  resetEverything();
  showAuth("You are signed out. Sign in to open your dossier again.");
}

function statusCounts(list) {
  const counts = Object.fromEntries(STATUSES.map((status) => [status, 0]));
  for (const application of list) {
    if (application.status in counts) {
      counts[application.status] += 1;
    }
  }
  return counts;
}

function renderLedger() {
  const counts = statusCounts(state.all);
  const total = state.all.length;
  const dueSoon = state.all.filter((application) => {
    if (application.status !== "Planned" && application.status !== "Applied") {
      return false;
    }
    const days = daysUntil(application.deadline);
    return days !== null && days >= 0 && days <= 14;
  }).length;
  const overdue = state.all.filter((application) => {
    const days = daysUntil(application.deadline);
    return application.status === "Planned" && days !== null && days < 0;
  }).length;

  els.ledgerFigures.replaceChildren(...ledgerFigures(counts));
  els.ledgerBar.replaceChildren(...ledgerBar(counts, total));
  els.ledgerTotal.textContent = state.loaded ? `${total} ${total === 1 ? "file" : "files"} on record` : "Counting files…";
  els.dueSoon.textContent = String(dueSoon);
  els.overdue.textContent = String(overdue);
  els.overdueFigure.classList.toggle("is-alarm", overdue > 0);

  for (const button of els.filterList.querySelectorAll("button[data-filter]")) {
    const count = button.querySelector(".filter-count");
    const value = button.dataset.filter === "All" ? total : counts[button.dataset.filter];
    count.textContent = state.loaded ? String(value) : "";
  }
}

function renderFilters() {
  const options = ["All", ...STATUSES];
  els.filterList.replaceChildren(
    ...options.map((option) =>
      el("li", {}, [
        el(
          "button",
          {
            type: "button",
            className: `filter filter-${option === "All" ? "all" : statusSlug(option)}`,
            dataset: { filter: option },
            "aria-pressed": String(option === state.filter),
          },
          [el("span", { text: option }), el("span", { className: "filter-count", "aria-hidden": "true" })],
        ),
      ]),
    ),
  );
}

function setFilter(value) {
  state.filter = value;
  for (const button of els.filterList.querySelectorAll("button[data-filter]")) {
    button.setAttribute("aria-pressed", String(button.dataset.filter === value));
  }
  loadApplications({ skeleton: true });
}

function scheduleSearch() {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(() => {
    const query = els.searchInput.value.trim();
    if (query !== state.query) {
      state.query = query;
      loadApplications();
    }
  }, SEARCH_DELAY_MS);
}

function clearSearch() {
  window.clearTimeout(searchTimer);
  els.searchInput.value = "";
  state.query = "";
  loadApplications({ skeleton: true });
  els.searchInput.focus();
}

function setSort(value) {
  state.sort = value;
  loadApplications();
}

function renderList() {
  const filterName = state.filter === "All" ? "All applications" : `${state.filter} applications`;
  els.drawerTitle.textContent = filterName;
  const count = state.visible.length;
  els.drawerCount.textContent = `${count} ${count === 1 ? "file" : "files"}`;

  if (!count) {
    let empty;
    if (state.query) {
      empty = emptySearch(state.query, { onClear: clearSearch });
    } else if (state.filter === "All") {
      empty = emptyFolder({ onCreate: (event) => openForm("create", event.currentTarget) });
    } else {
      empty = emptyFilter(state.filter, { onShowAll: () => setFilter("All") });
    }
    els.listRegion.replaceChildren(empty);
    return;
  }
  const list = el(
    "ul",
    { className: "folder-list", role: "list" },
    state.visible.map((application) => folderCard(application, state.selectedId)),
  );
  els.listRegion.replaceChildren(list);
}

async function loadApplications({ skeleton = false } = {}) {
  const generation = sessionGeneration;
  const ticket = ++state.listTicket;
  const filter = state.filter;
  const query = state.query;
  const sort = state.sort;
  hideBanner();
  els.listRegion.setAttribute("aria-busy", "true");
  if (skeleton || !state.loaded) {
    els.listRegion.replaceChildren(skeletonList());
    els.drawerCount.textContent = "";
  } else {
    els.listRegion.classList.add("is-refreshing");
  }
  try {
    const narrowed = filter !== "All" || Boolean(query);
    const [all, visible] = narrowed
      ? await Promise.all([
          api.listApplications(),
          api.listApplications({ status: filter === "All" ? null : filter, query, sort }),
        ])
      : await api.listApplications({ sort }).then((list) => [list, list]);
    if (isStale(generation) || ticket !== state.listTicket) {
      return;
    }
    state.all = asArray(all);
    state.visible = asArray(visible);
    state.loaded = true;
    renderLedger();
    renderList();
    loadAgenda();
    loadInsights();
  } catch (error) {
    if (isStale(generation) || ticket !== state.listTicket || error.sessionEnded) {
      return;
    }
    els.drawerCount.textContent = "";
    els.listRegion.replaceChildren(
      el("p", { className: "list-error", text: "The list could not be loaded. Nothing on file was changed." }),
    );
    showBanner(error.message, () => loadApplications({ skeleton: true }));
  } finally {
    if (!isStale(generation) && ticket === state.listTicket) {
      els.listRegion.removeAttribute("aria-busy");
      els.listRegion.classList.remove("is-refreshing");
    }
  }
}

async function loadAgenda() {
  const generation = sessionGeneration;
  const ticket = ++state.agendaTicket;
  try {
    const upcoming = asArray(await api.upcomingInterviews());
    if (isStale(generation) || ticket !== state.agendaTicket) {
      return;
    }
    els.agendaList.replaceChildren(...agendaItems(upcoming));
    els.agendaEmpty.textContent = "No interviews scheduled. Add one from a file you have applied to.";
    els.agendaEmpty.hidden = upcoming.length > 0;
  } catch (error) {
    if (isStale(generation) || ticket !== state.agendaTicket || error.sessionEnded) {
      return;
    }
    els.agendaList.replaceChildren();
    els.agendaEmpty.textContent = "Upcoming interviews could not be loaded.";
    els.agendaEmpty.hidden = false;
  }
}

async function loadInsights() {
  const generation = sessionGeneration;
  const ticket = ++state.insightsTicket;
  try {
    const analytics = await api.analytics();
    if (isStale(generation) || ticket !== state.insightsTicket) {
      return;
    }
    els.insightsBody.replaceChildren(...insightsView(analytics || {}));
  } catch (error) {
    if (isStale(generation) || ticket !== state.insightsTicket || error.sessionEnded) {
      return;
    }
    els.insightsBody.replaceChildren(el("p", { className: "agenda-empty", text: "Insights could not be loaded." }));
  }
}

function markSelectedCard() {
  for (const card of els.listRegion.querySelectorAll(".folder[data-id]")) {
    if (card.dataset.id === state.selectedId) {
      card.setAttribute("aria-current", "true");
    } else {
      card.removeAttribute("aria-current");
    }
  }
}

function placeDetails() {
  const host = wideScreen.matches ? els.detailsPanel : els.detailsDialogBody;
  if (els.details.parentElement !== host) {
    host.append(els.details);
  }
}

function revealDetails() {
  placeDetails();
  els.detailsPlaceholder.hidden = true;
  els.details.hidden = false;
  if (!wideScreen.matches && !els.detailsDialog.open) {
    openDialog(els.detailsDialog, state.detailsTrigger, state.selectedId);
  }
}

function closeDetails({ restore = true } = {}) {
  state.detailsTicket += 1;
  const closedId = state.selectedId;
  state.selectedId = null;
  state.selected = null;
  state.history = [];
  state.checklist = [];
  state.interviews = [];
  els.details.replaceChildren();
  els.details.hidden = true;
  els.detailsPlaceholder.hidden = false;
  markSelectedCard();
  if (els.detailsDialog.open) {
    if (!restore) {
      dialogReturns.delete(els.detailsDialog);
    }
    els.detailsDialog.close();
  } else if (restore && closedId) {
    (findCard(closedId) || els.drawerTitle).focus();
  }
}

function focusDetailsHeading() {
  if (wideScreen.matches) {
    byId("details-title")?.focus();
  }
}

const detailHandlers = {
  onStatus: (status, button) => changeStatus(status, button),
  onNextMove: (button, output) => suggestNextMove(button, output),
  onEdit: (button) => openForm("edit", button),
  onInterviewAdd: (button) => openInterviewForm(null, button),
  onInterviewEdit: (interview, button) => openInterviewForm(interview, button),
  onInterviewRemove: (interview, button) => removeInterview(interview, button),
  onChecklistAdd: (label, input) => addChecklistItem(label, input),
  onChecklistToggle: (item, checkbox) => toggleChecklistItem(item, checkbox),
  onChecklistRemove: (item, button) => removeChecklistItem(item, button),
  onDelete: (button) => openDeleteDialog(button),
};

function renderDetails(options = {}) {
  els.details.replaceChildren(
    ...detailsView(state.selected, state.history, detailHandlers, {
      ...options,
      checklist: state.checklist,
      interviews: state.interviews,
    }),
  );
  if (options.previousStatus && options.previousStatus !== state.selected.status) {
    els.details.querySelector(".stamp-large")?.classList.add("stamp-pressed");
  }
}

function handleMissing() {
  closeDetails({ restore: false });
  toast(NOT_FOUND_MESSAGE, "error");
  loadApplications();
  els.drawerTitle.focus();
}

async function openDetails(id, trigger, options = {}) {
  const generation = sessionGeneration;
  const ticket = ++state.detailsTicket;
  state.selectedId = String(id);
  if (trigger) {
    state.detailsTrigger = trigger;
  }
  markSelectedCard();
  revealDetails();
  if (!options.quiet) {
    els.details.replaceChildren(...detailsSkeleton());
  }
  els.details.setAttribute("aria-busy", "true");
  try {
    const [application, history, checklist, interviews] = await Promise.all([
      api.getApplication(id),
      api.getHistory(id),
      api.listChecklist(id),
      api.listInterviews(id),
    ]);
    if (isStale(generation) || ticket !== state.detailsTicket) {
      return;
    }
    state.selected = application;
    state.history = asArray(history);
    state.checklist = asArray(checklist);
    state.interviews = asArray(interviews);
    renderDetails({ statusMessage: options.statusMessage });
    if (trigger) {
      focusDetailsHeading();
    }
  } catch (error) {
    if (isStale(generation) || ticket !== state.detailsTicket || error.sessionEnded) {
      return;
    }
    if (error.status === 404) {
      handleMissing();
      return;
    }
    els.details.replaceChildren(
      el("div", { className: "inline-alert inline-alert-block", role: "alert" }, [
        el("p", { text: error.message }),
        el("button", {
          type: "button",
          className: "button button-ghost",
          text: "Try again",
          onclick: () => openDetails(id, null),
        }),
      ]),
    );
  } finally {
    if (ticket === state.detailsTicket) {
      els.details.removeAttribute("aria-busy");
    }
  }
}

function setActionButtonsDisabled(disabled) {
  for (const button of els.details.querySelectorAll("[data-transition]")) {
    button.disabled = disabled;
  }
}

async function changeStatus(nextStatus, button) {
  const application = state.selected;
  if (!application || state.busy) {
    return;
  }
  const generation = sessionGeneration;
  const previousStatus = application.status;
  state.busy = true;
  setActionButtonsDisabled(true);
  const label = button?.textContent;
  if (button) {
    button.textContent = "Saving…";
  }
  try {
    const updated = await api.changeStatus(application.id, nextStatus);
    const history = await api.getHistory(application.id).catch(() => state.history);
    if (isStale(generation) || String(updated.id) !== state.selectedId) {
      return;
    }
    state.selected = updated;
    state.history = asArray(history);
    renderDetails({ previousStatus });
    byId("details-title")?.focus();
    toast(`Status changed: ${previousStatus} → ${updated.status}.`);
    loadApplications();
  } catch (error) {
    if (isStale(generation) || error.sessionEnded) {
      return;
    }
    if (error.status === 404) {
      handleMissing();
    } else if (error.status === 409 || error.status === 422) {
      await openDetails(application.id, null, { quiet: true, statusMessage: error.message });
      byId("status-feedback")?.focus();
      loadApplications();
    } else {
      if (button) {
        button.textContent = label;
      }
      setActionButtonsDisabled(false);
      showBanner(error.message, error.isRetryable ? () => changeStatus(nextStatus, null) : null);
    }
  } finally {
    state.busy = false;
  }
}

async function suggestNextMove(button, output) {
  const application = state.selected;
  if (!application) {
    return;
  }
  const generation = sessionGeneration;
  const ticket = state.detailsTicket;
  button.disabled = true;
  output.setAttribute("aria-busy", "true");
  output.replaceChildren(el("p", { className: "loading-line", text: "Reading the file and drafting one suggestion…" }));
  try {
    const result = await api.suggestNextMove(application.id);
    if (isStale(generation) || ticket !== state.detailsTicket) {
      return;
    }
    output.replaceChildren(...adviceView(result));
    button.textContent = "Suggest again";
  } catch (error) {
    if (isStale(generation) || ticket !== state.detailsTicket || error.sessionEnded) {
      return;
    }
    if (error.status === 404) {
      handleMissing();
      return;
    }
    output.replaceChildren(
      el("div", { className: "inline-alert inline-alert-block", role: "alert" }, [
        el("p", { text: `No suggestion this time. ${error.message}` }),
        el("button", {
          type: "button",
          className: "button button-ghost",
          text: "Try again",
          onclick: () => suggestNextMove(button, output),
        }),
      ]),
    );
  } finally {
    if (button.isConnected) {
      button.disabled = false;
    }
    output.removeAttribute("aria-busy");
  }
}

function replaceInterviews() {
  const section = els.details.querySelector("#interviews-section");
  if (section && state.selected) {
    section.replaceWith(interviewsSection(state.selected, state.interviews, detailHandlers));
  }
}

function defaultInterviewTime() {
  const date = new Date();
  date.setDate(date.getDate() + 1);
  date.setHours(10, 0, 0, 0);
  return toLocalInput(date);
}

function openInterviewForm(interview, trigger) {
  if (!state.selected) {
    return;
  }
  const form = els.interviewForm;
  form.reset();
  clearFormErrors(form);
  state.editingInterview = interview;
  els.interviewTitle.textContent = interview ? "Edit interview" : "Schedule an interview";
  els.interviewIntro.textContent = `${state.selected.company}, ${state.selected.position}.`;
  els.interviewSubmit.textContent = interview ? "Save changes" : "Save interview";
  fieldFor(form, "scheduled_at").value = interview ? toLocalInput(interview.scheduled_at) : defaultInterviewTime();
  fieldFor(form, "kind").value = interview ? interview.kind : "Technical";
  fieldFor(form, "interviewer").value = interview?.interviewer || "";
  fieldFor(form, "location").value = interview?.location || "";
  fieldFor(form, "notes").value = interview?.notes || "";
  openDialog(els.interviewDialog, trigger);
  fieldFor(form, "scheduled_at").focus();
}

function readInterviewForm() {
  const form = els.interviewForm;
  const when = fieldFor(form, "scheduled_at").value;
  const moment = when ? new Date(when) : null;
  const values = {
    kind: fieldFor(form, "kind").value,
    interviewer: fieldFor(form, "interviewer").value.trim(),
    location: fieldFor(form, "location").value.trim(),
    notes: fieldFor(form, "notes").value.trim(),
  };
  const errors = {};
  if (!when) {
    errors.scheduled_at = "Choose the date and time of the interview.";
  } else if (Number.isNaN(moment.getTime())) {
    errors.scheduled_at = "Enter a real date and time.";
  } else {
    values.scheduled_at = moment.toISOString();
  }
  if (!INTERVIEW_KINDS.includes(values.kind)) {
    errors.kind = "Choose the interview type.";
  }
  if (values.interviewer.length > 120) {
    errors.interviewer = "Keep this to 120 characters or fewer.";
  }
  if (values.location.length > 200) {
    errors.location = "Keep this to 200 characters or fewer.";
  }
  if (values.notes.length > 1000) {
    errors.notes = "Notes can be up to 1000 characters.";
  }
  return { values, errors };
}

async function refreshInterviews(applicationId) {
  const interviews = asArray(await api.listInterviews(applicationId));
  if (state.selected && String(state.selected.id) === String(applicationId)) {
    state.interviews = interviews;
    replaceInterviews();
  }
}

async function handleInterviewSubmit(event) {
  event.preventDefault();
  const form = els.interviewForm;
  clearFormErrors(form);
  const application = state.selected;
  if (!application) {
    els.interviewDialog.close();
    return;
  }
  const { values, errors } = readInterviewForm();
  if (Object.keys(errors).length) {
    showFieldErrors(form, errors);
    return;
  }
  const generation = sessionGeneration;
  const editing = state.editingInterview;
  await withBusy(els.interviewSubmit, "Saving…", async () => {
    try {
      if (editing) {
        await api.updateInterview(application.id, editing.id, values);
      } else {
        await api.addInterview(application.id, values);
      }
      if (isStale(generation)) {
        return;
      }
      dialogReturns.delete(els.interviewDialog);
      els.interviewDialog.close();
      toast(editing ? "Interview updated." : `Interview scheduled for ${formatTimestamp(values.scheduled_at)}.`);
      await refreshInterviews(application.id).catch(() => null);
      byId("interview-add")?.focus();
      loadAgenda();
    } catch (error) {
      if (isStale(generation) || error.sessionEnded) {
        return;
      }
      if (error.status === 422) {
        showFieldErrors(form, error.fieldErrors);
        if (!Object.keys(error.fieldErrors).length) {
          showFormError(form, error.message);
        }
      } else if (error.status === 404 && error.message === NOT_FOUND_MESSAGE) {
        els.interviewDialog.close();
        handleMissing();
      } else {
        showFormError(form, error.message);
        if (error.status === 404) {
          refreshInterviews(application.id).catch(() => null);
        }
      }
    }
  });
}

async function removeInterview(interview, button) {
  const application = state.selected;
  if (!application) {
    return;
  }
  if (!window.confirm(`Remove the ${interview.kind} interview on ${formatTimestamp(interview.scheduled_at)}?`)) {
    return;
  }
  const generation = sessionGeneration;
  button.disabled = true;
  try {
    await api.deleteInterview(application.id, interview.id);
    if (isStale(generation)) {
      return;
    }
    toast("Interview removed.");
    await refreshInterviews(application.id).catch(() => null);
    byId("interview-add")?.focus();
    loadAgenda();
  } catch (error) {
    if (isStale(generation) || error.sessionEnded) {
      return;
    }
    button.disabled = false;
    if (error.status === 404 && error.message === NOT_FOUND_MESSAGE) {
      handleMissing();
      return;
    }
    toast(error.message, "error");
    refreshInterviews(application.id).catch(() => null);
  }
}

function replaceChecklist(message = "") {
  const section = els.details.querySelector("#checklist-section");
  if (section) {
    section.replaceWith(checklistSection(state.checklist, detailHandlers, message));
  }
}

function checklistContext() {
  const application = state.selected;
  return application ? { application, generation: sessionGeneration, ticket: state.detailsTicket } : null;
}

function checklistStale(context) {
  return isStale(context.generation) || context.ticket !== state.detailsTicket;
}

async function recoverChecklist(context, error, draft = "") {
  if (checklistStale(context) || error.sessionEnded) {
    return;
  }
  if (error.status === 404 && error.message === NOT_FOUND_MESSAGE) {
    handleMissing();
    return;
  }
  if (error.status === 404) {
    state.checklist = asArray(await api.listChecklist(context.application.id).catch(() => state.checklist));
  }
  replaceChecklist(error.message);
  const input = byId("checklist-input");
  if (input) {
    input.value = draft;
    input.focus();
  }
}

async function addChecklistItem(label, input) {
  const context = checklistContext();
  if (!context) {
    return;
  }
  const text = String(label || "").trim();
  if (!text || text.length > 80) {
    replaceChecklist(text ? "Keep each item to 80 characters or fewer." : "Type what you need to prepare, then choose Add.");
    const field = byId("checklist-input");
    field.value = text;
    field.focus();
    return;
  }
  input.disabled = true;
  try {
    const item = await api.addChecklistItem(context.application.id, text);
    if (checklistStale(context)) {
      return;
    }
    const typed = byId("checklist-input")?.value || "";
    state.checklist = [...state.checklist, item];
    replaceChecklist();
    const field = byId("checklist-input");
    if (field) {
      field.value = typed.trim() === text ? "" : typed;
      field.focus();
    }
  } catch (error) {
    await recoverChecklist(context, error, input.value === text ? text : input.value);
  } finally {
    input.disabled = false;
  }
}

async function toggleChecklistItem(item, checkbox) {
  const context = checklistContext();
  if (!context) {
    return;
  }
  const done = checkbox.checked;
  checkbox.disabled = true;
  try {
    const updated = await api.updateChecklistItem(context.application.id, item.id, { done });
    if (checklistStale(context)) {
      return;
    }
    state.checklist = state.checklist.map((entry) => (entry.id === updated.id ? updated : entry));
    replaceChecklist();
    byId(`check-${updated.id}`)?.focus();
  } catch (error) {
    checkbox.checked = !done;
    checkbox.disabled = false;
    await recoverChecklist(context, error);
  }
}

async function removeChecklistItem(item, button) {
  const context = checklistContext();
  if (!context) {
    return;
  }
  button.disabled = true;
  try {
    await api.deleteChecklistItem(context.application.id, item.id);
    if (checklistStale(context)) {
      return;
    }
    state.checklist = state.checklist.filter((entry) => entry.id !== item.id);
    replaceChecklist();
    byId("checklist-input")?.focus();
    toast(`Removed “${item.label}”.`);
  } catch (error) {
    button.disabled = false;
    await recoverChecklist(context, error);
  }
}

function updateNotesCount() {
  const notes = fieldFor(els.applicationForm, "notes");
  const length = notes.value.length;
  els.notesCount.textContent = `${length} / 2000`;
  els.notesCount.classList.toggle("is-over", length > 2000);
}

function openForm(mode, trigger) {
  const form = els.applicationForm;
  form.reset();
  clearFormErrors(form);
  state.formMode = mode;
  const editing = mode === "edit" && state.selected;
  els.formTitle.textContent = editing ? "Edit application" : "New application";
  els.formIntro.textContent = editing
    ? "Update the facts on this file. Status changes happen from the file itself."
    : "Every new file starts as Planned. You can move it forward once you apply.";
  els.formSubmit.textContent = editing ? "Save changes" : "Add application";
  if (editing) {
    fieldFor(form, "company").value = state.selected.company;
    fieldFor(form, "position").value = state.selected.position;
    fieldFor(form, "deadline").value = state.selected.deadline;
    fieldFor(form, "notes").value = state.selected.notes || "";
    fieldFor(form, "website").value = state.selected.website || "";
  }
  fieldFor(form, "priority").value = editing && PRIORITIES.includes(state.selected.priority) ? state.selected.priority : "Target";
  updateNotesCount();
  openDialog(els.formDialog, trigger);
  fieldFor(form, "company").focus();
}

function readApplicationForm() {
  const form = els.applicationForm;
  const values = {
    company: fieldFor(form, "company").value.trim(),
    position: fieldFor(form, "position").value.trim(),
    deadline: fieldFor(form, "deadline").value,
    notes: fieldFor(form, "notes").value.trim(),
    priority: fieldFor(form, "priority").value,
    website: fieldFor(form, "website").value.trim(),
  };
  const errors = {};
  if (!values.company) {
    errors.company = "Enter the company name.";
  } else if (values.company.length > 120) {
    errors.company = "Keep the company name to 120 characters or fewer.";
  }
  if (!values.position) {
    errors.position = "Enter the position you are applying for.";
  } else if (values.position.length > 120) {
    errors.position = "Keep the position to 120 characters or fewer.";
  }
  if (!values.deadline) {
    errors.deadline = "Choose the application deadline.";
  } else if (parseIsoDate(values.deadline) === null) {
    errors.deadline = "Enter a real date.";
  }
  if (!PRIORITIES.includes(values.priority)) {
    errors.priority = "Choose Dream, Target or Backup.";
  }
  if (values.notes.length > 2000) {
    errors.notes = "Notes can be up to 2000 characters.";
  }
  if (values.website.length > 255) {
    errors.website = "Keep the website to 255 characters or fewer.";
  }
  return { values, errors };
}

async function handleApplicationSubmit(event) {
  event.preventDefault();
  const form = els.applicationForm;
  clearFormErrors(form);
  const { values, errors } = readApplicationForm();
  if (Object.keys(errors).length) {
    showFieldErrors(form, errors);
    return;
  }
  const generation = sessionGeneration;
  const editing = state.formMode === "edit" && state.selected;
  const editingId = editing ? state.selected.id : null;
  await withBusy(els.formSubmit, "Saving…", async () => {
    try {
      if (editing) {
        const updated = await api.updateApplication(editingId, values);
        if (isStale(generation)) {
          return;
        }
        els.formDialog.close();
        toast("Changes saved.");
        if (String(updated.id) === state.selectedId) {
          state.selected = updated;
          renderDetails();
        }
        loadApplications();
      } else {
        const created = await api.createApplication(values);
        if (isStale(generation)) {
          return;
        }
        dialogReturns.delete(els.formDialog);
        els.formDialog.close();
        toast("Application added.");
        if (state.query) {
          window.clearTimeout(searchTimer);
          els.searchInput.value = "";
          state.query = "";
        }
        if (state.filter !== "All" && state.filter !== created.status) {
          state.filter = "All";
          renderFilters();
        }
        await loadApplications();
        if (isStale(generation)) {
          return;
        }
        state.detailsTrigger = findCard(created.id) || els.newApplication;
        openDetails(created.id, state.detailsTrigger);
      }
    } catch (error) {
      if (isStale(generation) || error.sessionEnded) {
        return;
      }
      if (error.status === 422) {
        showFieldErrors(form, error.fieldErrors);
        if (!Object.keys(error.fieldErrors).length) {
          showFormError(form, error.message);
        }
      } else if (error.status === 404) {
        els.formDialog.close();
        handleMissing();
      } else {
        showFormError(form, error.message);
      }
    }
  });
}

function openDeleteDialog(trigger) {
  if (!state.selected) {
    return;
  }
  els.deleteMessage.textContent = `Delete the application to ${state.selected.company}? Its status history will be deleted too.`;
  els.deleteError.textContent = "";
  els.deleteError.hidden = true;
  openDialog(els.deleteDialog, trigger);
  els.deleteCancel.focus();
}

async function confirmDelete() {
  const application = state.selected;
  if (!application) {
    els.deleteDialog.close();
    return;
  }
  const generation = sessionGeneration;
  await withBusy(els.deleteConfirm, "Deleting…", async () => {
    try {
      await api.deleteApplication(application.id);
      if (isStale(generation)) {
        return;
      }
      dialogReturns.delete(els.deleteDialog);
      els.deleteDialog.close();
      closeDetails({ restore: false });
      toast("Application deleted.");
      await loadApplications();
      els.drawerTitle.focus();
    } catch (error) {
      if (isStale(generation) || error.sessionEnded) {
        return;
      }
      if (error.status === 404) {
        dialogReturns.delete(els.deleteDialog);
        els.deleteDialog.close();
        handleMissing();
        return;
      }
      els.deleteError.textContent = error.message;
      els.deleteError.hidden = false;
    }
  });
}

function renderLegend() {
  els.legendList.replaceChildren(
    ...STATUSES.map((status) =>
      el("div", { className: "legend-row" }, [
        el("dt", {}, [el("span", { className: `stamp stamp-${statusSlug(status)}`, text: status })]),
        el("dd", { text: STATUS_DESCRIPTIONS[status] }),
      ]),
    ),
  );
}

function handleViewportChange() {
  if (!state.selectedId) {
    placeDetails();
    return;
  }
  if (wideScreen.matches) {
    dialogReturns.delete(els.detailsDialog);
    placeDetails();
    if (els.detailsDialog.open) {
      els.detailsDialog.close();
    }
  } else {
    closeDetails({ restore: false });
    placeDetails();
  }
}

function wireEvents() {
  for (const tab of els.tabs) {
    tab.addEventListener("click", () => selectTab(tab.dataset.tab, false));
    tab.addEventListener("keydown", handleTabKeys);
  }
  els.signinForm.addEventListener("submit", handleSignIn);
  els.registerForm.addEventListener("submit", handleRegister);
  els.logoutButton.addEventListener("click", handleLogout);
  els.profileButton.addEventListener("click", (event) => openProfile(event.currentTarget));
  els.profileCancel.addEventListener("click", () => els.profileDialog.close());
  els.profileDialog.addEventListener("close", () => restoreFocus(els.profileDialog));
  els.profileForm.addEventListener("submit", handleProfileSubmit);
  els.passwordForm.addEventListener("submit", handlePasswordSubmit);
  els.bannerRetry.addEventListener("click", () => {
    const retry = bannerRetry;
    hideBanner();
    retry?.();
  });
  els.newApplication.addEventListener("click", (event) => openForm("create", event.currentTarget));
  els.filterList.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-filter]");
    if (button && button.dataset.filter !== state.filter) {
      setFilter(button.dataset.filter);
    }
  });
  els.searchInput.addEventListener("input", scheduleSearch);
  els.searchInput.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && els.searchInput.value) {
      event.preventDefault();
      clearSearch();
    }
  });
  els.sortSelect.addEventListener("change", () => setSort(els.sortSelect.value));
  els.listRegion.addEventListener("click", (event) => {
    const card = event.target.closest(".folder[data-id]");
    if (card) {
      openDetails(card.dataset.id, card);
    }
  });
  els.detailsClose.addEventListener("click", () => els.detailsDialog.close());
  els.detailsDialog.addEventListener("close", () => {
    if (state.selectedId && !wideScreen.matches) {
      state.detailsTicket += 1;
      state.selectedId = null;
      state.selected = null;
      els.details.replaceChildren();
      els.details.hidden = true;
      markSelectedCard();
    }
    restoreFocus(els.detailsDialog);
  });
  els.formDialog.addEventListener("close", () => restoreFocus(els.formDialog));
  els.deleteDialog.addEventListener("close", () => restoreFocus(els.deleteDialog));
  els.interviewDialog.addEventListener("close", () => restoreFocus(els.interviewDialog));
  els.interviewCancel.addEventListener("click", () => els.interviewDialog.close());
  els.interviewForm.addEventListener("submit", handleInterviewSubmit);
  els.agendaList.addEventListener("click", (event) => {
    const entry = event.target.closest("button[data-application-id]");
    if (entry) {
      openDetails(entry.dataset.applicationId, entry);
    }
  });
  els.formCancel.addEventListener("click", () => els.formDialog.close());
  els.deleteCancel.addEventListener("click", () => els.deleteDialog.close());
  els.deleteConfirm.addEventListener("click", confirmDelete);
  els.applicationForm.addEventListener("submit", handleApplicationSubmit);
  fieldFor(els.applicationForm, "notes").addEventListener("input", updateNotesCount);
  wideScreen.addEventListener("change", handleViewportChange);
}

function start() {
  els.today.textContent = formatToday();
  els.today.setAttribute("datetime", new Date().toISOString().slice(0, 10));
  onSessionExpired(() => endSession(SESSION_ENDED_MESSAGE));
  renderLegend();
  wireEvents();
  placeDetails();
  if (hasSession()) {
    enterApp(emailFromToken());
  } else {
    showAuth();
  }
}

start();
