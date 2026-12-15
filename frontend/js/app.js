const API_BASE_URL = window.API_BASE_URL || "";
const MAX_SELECTED_HOURS = 3;

const state = {
  user: null,
  selectedHours: new Set(),
  slotMap: new Map(),
  slotsRequestId: 0,
  quoteRequestId: 0,
  staffRequestId: 0,
};

const el = {
  message: document.getElementById("message"),
  navGuest: document.getElementById("nav-guest"),
  navUser: document.getElementById("nav-user"),
  navUserName: document.getElementById("nav-user-name"),
  pageProfile: document.getElementById("page-profile"),
  pageUserInitial: document.getElementById("page-user-initial"),
  pageUserLabel: document.getElementById("page-user-label"),
  navBookingsLink: document.getElementById("nav-bookings-link"),
  navBookLink: document.getElementById("nav-book-link"),
  navStaffLink: document.getElementById("nav-staff-link"),
  sidebarToggle: document.getElementById("sidebar-toggle"),
  homeBookLink: document.getElementById("home-book-link"),
  homeBookingsLink: document.getElementById("home-bookings-link"),
  homeStaffLink: document.getElementById("home-staff-link"),
  logoutBtn: document.getElementById("logout-btn"),
  courtsList: document.getElementById("courts-list"),
  authStatus: document.getElementById("auth-status"),
  userInfo: document.getElementById("user-info"),
  loginForm: document.getElementById("login-form"),
  registerForm: document.getElementById("register-form"),
  courtSelect: document.getElementById("court-select"),
  dateInput: document.getElementById("date-input"),
  slots: document.getElementById("slots"),
  selectedCount: document.getElementById("selected-count"),
  quote: document.getElementById("quote"),
  bookBtn: document.getElementById("book-btn"),
  myBookings: document.getElementById("my-bookings"),
  staffGuard: document.getElementById("staff-guard"),
  staffSection: document.getElementById("staff-section"),
  staffScope: document.getElementById("staff-scope"),
  staffDateField: document.getElementById("staff-date-field"),
  staffDateInput: document.getElementById("staff-date-input"),
  staffDateLabel: document.getElementById("staff-date-label"),
  staffBookedGroup: document.getElementById("staff-booked-group"),
  staffBookedList: document.getElementById("staff-booked-list"),
  staffCancelledGroup: document.getElementById("staff-cancelled-group"),
  staffCancelledList: document.getElementById("staff-cancelled-list"),
};

function showMessage(text, type) {
  if (!el.message) {
    return;
  }
  el.message.textContent = text;
  el.message.className = "message " + (type === "error" ? "error" : "success");
  el.message.hidden = false;
  const rect = el.message.getBoundingClientRect();
  if (rect.top < 0 || rect.bottom > window.innerHeight) {
    el.message.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
}

function clearMessage() {
  if (!el.message) {
    return;
  }
  el.message.textContent = "";
  el.message.hidden = true;
}

function setFlashMessage(text, type) {
  try {
    sessionStorage.setItem("aadukalam_flash", JSON.stringify({ text, type }));
  } catch (_ignored) {
    // Ignore storage quota or private mode failures.
  }
}

function consumeFlashMessage() {
  try {
    const raw = sessionStorage.getItem("aadukalam_flash");
    if (!raw) {
      return;
    }
    sessionStorage.removeItem("aadukalam_flash");
    const parsed = JSON.parse(raw);
    if (parsed && parsed.text) {
      showMessage(parsed.text, parsed.type || "success");
    }
  } catch (_ignored) {
    // Ignore malformed flash payload.
  }
}

function postLoginDestination(role) {
  const next = new URLSearchParams(window.location.search).get("next");
  if (role === "staff") {
    return "staff.html";
  }
  if (next === "book.html" || next === "bookings.html" || next === "index.html") {
    return next;
  }
  const courtMatch = /^book\.html\?court_id=(\d+)$/.exec(next || "");
  if (courtMatch) {
    return "book.html?court_id=" + courtMatch[1];
  }
  return "index.html";
}

function formatApiError(data, status) {
  if (!data || typeof data !== "object") {
    return "Request failed (HTTP " + status + ")";
  }
  const base = data.error || "Request failed";
  if (data.details && typeof data.details === "object") {
    const parts = Object.entries(data.details).map(
      ([field, msg]) => field + ": " + msg
    );
    if (parts.length > 0) {
      return base + " (" + parts.join("; ") + ")";
    }
  }
  return base;
}

async function apiFetch(url, options = {}) {
  if (!API_BASE_URL) {
    throw new Error("Set API_BASE_URL in js/config.js to the backend URL.");
  }

  const method = (options.method || "GET").toUpperCase();
  let data = options.data;
  if (data === undefined && typeof options.body === "string") {
    try {
      data = JSON.parse(options.body);
    } catch (_ignored) {
      data = options.body;
    }
  }

  const headers = { "Content-Type": "application/json", ...options.headers };
  const requestBody =
    data === undefined
      ? undefined
      : typeof data === "string"
        ? data
        : JSON.stringify(data);
  let response;
  try {
    response = await fetch(API_BASE_URL.replace(/\/$/, "") + url, {
      method,
      credentials: "include",
      headers,
      body: requestBody,
    });
  } catch (_err) {
    throw new Error(
      "Could not reach the backend server at " + API_BASE_URL + "."
    );
  }

  let responseData;
  try {
    responseData = await response.json();
  } catch (_err) {
    throw new Error("Backend returned an invalid response (HTTP " + response.status + ").");
  }
  if (!response.ok) {
    throw new Error(formatApiError(responseData, response.status));
  }
  return responseData;
}

function renderAuthState() {
  if (el.navGuest && el.navUser) {
    if (state.user) {
      el.navUserName.textContent = state.user.name + " (" + state.user.role + ")";
      el.navUser.hidden = false;
      el.navGuest.hidden = true;
    } else {
      el.navUserName.textContent = "";
      el.navUser.hidden = true;
      el.navGuest.hidden = false;
    }
  }

  if (el.navStaffLink) {
    el.navStaffLink.hidden = !(state.user && state.user.role === "staff");
  }
  if (el.navBookingsLink) {
    el.navBookingsLink.hidden = !(state.user && state.user.role === "customer");
  }
  if (el.navBookLink) {
    el.navBookLink.hidden = Boolean(state.user && state.user.role === "staff");
  }
  if (el.pageProfile) {
    el.pageProfile.hidden = !state.user;
  }
  if (el.pageUserInitial && state.user) {
    el.pageUserInitial.textContent = state.user.name.charAt(0).toUpperCase();
  }
  if (el.pageUserLabel && state.user) {
    el.pageUserLabel.textContent = state.user.name;
  }
  if (el.homeBookLink) {
    el.homeBookLink.hidden = Boolean(state.user && state.user.role === "staff");
  }
  if (el.homeBookingsLink) {
    el.homeBookingsLink.hidden = !(state.user && state.user.role === "customer");
  }
  if (el.homeStaffLink) {
    el.homeStaffLink.hidden = !(state.user && state.user.role === "staff");
  }

  if (el.authStatus && el.userInfo) {
    if (state.user) {
      el.userInfo.textContent =
        "Logged in as " + state.user.name + " (" + state.user.role + ")";
      el.authStatus.hidden = false;
      if (el.loginForm) {
        el.loginForm.hidden = true;
      }
      if (el.registerForm) {
        el.registerForm.hidden = true;
      }
    } else {
      el.userInfo.textContent = "";
      el.authStatus.hidden = true;
      if (el.loginForm) {
        el.loginForm.hidden = false;
      }
      if (el.registerForm) {
        el.registerForm.hidden = false;
      }
    }
  }
}

async function checkSession() {
  try {
    const data = await apiFetch("/api/auth/me");
    state.user = data.user;
  } catch (_err) {
    state.user = null;
  }
  renderAuthState();
}

async function loadCourtsOverview() {
  if (!el.courtsList) {
    return;
  }
  const data = await apiFetch("/api/courts");
  el.courtsList.replaceChildren();
  for (const court of data.courts) {
    const card = document.createElement("div");
    card.className = "court-card";

    const info = document.createElement("div");
    const title = document.createElement("h3");
    title.textContent = court.name;
    const meta = document.createElement("p");
    meta.className = "court-meta";
    meta.textContent = court.sport + " · Base rate " + formatRupees(court.price_per_hour) + "/hour";
    info.appendChild(title);
    info.appendChild(meta);

    const link = document.createElement("a");
    link.href = "book.html?court_id=" + encodeURIComponent(String(court.id));
    link.className = "btn btn-primary";
    link.textContent = "Book this court";

    card.appendChild(info);
    card.appendChild(link);
    el.courtsList.appendChild(card);
  }
}

async function loadCourtsSelect() {
  if (!el.courtSelect) {
    return;
  }
  const data = await apiFetch("/api/courts");
  el.courtSelect.replaceChildren();
  for (const court of data.courts) {
    const opt = document.createElement("option");
    opt.value = String(court.id);
    opt.textContent =
      court.name + " – " + formatRupees(court.price_per_hour) + "/hour";
    el.courtSelect.appendChild(opt);
  }

  const params = new URLSearchParams(window.location.search);
  const requestedCourt = params.get("court_id");
  if (
    requestedCourt &&
    Array.from(el.courtSelect.options).some((opt) => opt.value === requestedCourt)
  ) {
    el.courtSelect.value = requestedCourt;
  }
}

function updateQuotePlaceholder() {
  if (!el.quote) {
    return;
  }
  if (el.selectedCount) {
    const count = state.selectedHours.size;
    el.selectedCount.textContent =
      count + (count === 1 ? " hour selected" : " hours selected");
  }
  if (state.selectedHours.size === 0) {
    state.quoteRequestId += 1;
    el.quote.className = "quote-line";
    el.quote.textContent = "Choose up to 3 available one-hour slots.";
  }
}

async function loadQuote() {
  if (!el.quote || !el.courtSelect || !el.dateInput) {
    return;
  }
  if (state.selectedHours.size === 0) {
    updateQuotePlaceholder();
    return;
  }
  const courtId = el.courtSelect.value;
  const playDate = el.dateInput.value;
  const selectedHours = Array.from(state.selectedHours).sort((a, b) => a - b);
  if (!courtId || !playDate) {
    return;
  }

  for (const hr of selectedHours) {
    if (state.slotMap.has(hr) && !state.slotMap.get(hr)) {
      state.quoteRequestId += 1;
      el.quote.className = "quote-line error";
      el.quote.textContent =
        "Slot conflict: " + slotLabel(hr) + " is already booked.";
      return;
    }
  }

  const requestId = ++state.quoteRequestId;
  el.quote.className = "quote-line";
  el.quote.textContent = "Loading quote…";
  try {
    const url = buildSelectedQuoteUrl(courtId, playDate, selectedHours);
    const quote = await apiFetch(url);
    if (requestId !== state.quoteRequestId) {
      return;
    }
    el.quote.className = "quote-line";
    el.quote.textContent = quoteSummary(quote);
  } catch (err) {
    if (requestId !== state.quoteRequestId) {
      return;
    }
    el.quote.className = "quote-line error";
    el.quote.textContent = err.message;
  }
}

async function loadSlots() {
  if (!el.slots || !el.courtSelect || !el.dateInput) {
    return;
  }
  const courtId = el.courtSelect.value;
  const playDate = el.dateInput.value;
  state.selectedHours.clear();
  state.slotMap.clear();
  state.quoteRequestId += 1;
  updateQuotePlaceholder();

  if (!courtId || !playDate) {
    state.slotsRequestId += 1;
    el.slots.replaceChildren();
    const empty = document.createElement("p");
    empty.className = "slots-empty";
    empty.textContent = "Select a court and date to view available slots.";
    el.slots.appendChild(empty);
    return;
  }

  const requestId = ++state.slotsRequestId;
  el.slots.textContent = "Loading…";

  try {
    const params = new URLSearchParams({ date: playDate });
    const data = await apiFetch("/api/courts/" + courtId + "/slots?" + params.toString());
    if (requestId !== state.slotsRequestId) {
      return;
    }

    const slotOwners = new Map();
    if (state.user && state.user.role === "staff") {
      try {
        const adminData = await apiFetch("/api/admin/bookings?" + params.toString());
        if (requestId !== state.slotsRequestId) {
          return;
        }
        for (const booking of adminData.bookings) {
          if (booking.court_id === Number(courtId) && booking.status === "booked") {
            for (let hr = booking.start_hour; hr < booking.start_hour + booking.hours; hr++) {
              slotOwners.set(hr, booking.customer_name);
            }
          }
        }
      } catch (_ignored) {
        // Staff tooltip fetch is non-fatal on the booking page.
      }
    }

    if (requestId !== state.slotsRequestId) {
      return;
    }
    el.slots.replaceChildren();

    for (const slot of data.slots) {
      state.slotMap.set(slot.hour, Boolean(slot.available));
      const btn = document.createElement("button");
      btn.type = "button";
      btn.dataset.hour = String(slot.hour);
      btn.textContent = slotLabel(slot.hour);

      if (slot.available) {
        btn.className = "slot-btn available";
        btn.addEventListener("click", () => {
          if (state.selectedHours.has(slot.hour)) {
            state.selectedHours.delete(slot.hour);
            btn.classList.remove("selected");
          } else if (state.selectedHours.size >= MAX_SELECTED_HOURS) {
            el.quote.className = "quote-line error";
            el.quote.textContent = "You can book up to 3 one-hour slots at a time.";
            return;
          } else {
            state.selectedHours.add(slot.hour);
            btn.classList.add("selected");
          }
          clearMessage();
          updateQuotePlaceholder();
          loadQuote();
        });
      } else {
        btn.className = "slot-btn booked";
        btn.disabled = true;
        if (slotOwners.has(slot.hour)) {
          btn.title = "Booked by " + slotOwners.get(slot.hour);
        }
      }
      el.slots.appendChild(btn);
    }
  } catch (err) {
    if (requestId !== state.slotsRequestId) {
      return;
    }
    el.slots.replaceChildren();
    showMessage(err.message, "error");
  }
}

function createBookingListItem(booking, showCustomer) {
  const li = document.createElement("li");
  li.dataset.id = String(booking.id);

  const summary = document.createElement("span");
  const durationLabel = booking.hours === 1 ? "1 h" : booking.hours + " h";
  const emailPart = booking.customer_email ? " (" + booking.customer_email + ")" : "";
  const customerPart = showCustomer
    ? " – Customer: " + booking.customer_name + emailPart
    : "";
  summary.textContent =
    "#" +
    booking.id +
    " " +
    booking.court_name +
    customerPart +
    ", " +
    booking.play_date +
    ", " +
    slotLabel(booking.start_hour) +
    " (" +
    durationLabel +
    ") – " +
    formatRupees(booking.amount) +
    " – " +
    booking.status;
  li.appendChild(summary);

  if (booking.status === "booked") {
    const cancelBtn = document.createElement("button");
    cancelBtn.type = "button";
    cancelBtn.className = "cancel-btn";
    cancelBtn.textContent = "Cancel";
    cancelBtn.addEventListener("click", () => cancelBooking(booking.id));
    li.appendChild(cancelBtn);
  }

  return li;
}

async function loadMyBookings() {
  if (!el.myBookings) {
    return;
  }
  el.myBookings.replaceChildren();
  if (!state.user) {
    const empty = document.createElement("li");
    empty.textContent = "Log in to view your bookings. ";
    const loginLink = document.createElement("a");
    loginLink.href = "login.html";
    loginLink.textContent = "Go to login";
    empty.appendChild(loginLink);
    el.myBookings.appendChild(empty);
    return;
  }

  try {
    const data = await apiFetch("/api/bookings/mine");
    if (data.bookings.length === 0) {
      const empty = document.createElement("li");
      empty.textContent = "No bookings yet.";
      el.myBookings.appendChild(empty);
      return;
    }

    for (const booking of data.bookings) {
      el.myBookings.appendChild(createBookingListItem(booking, false));
    }
  } catch (err) {
    showMessage(err.message, "error");
  }
}

function renderStaffList(listEl, items, emptyText) {
  listEl.replaceChildren();
  if (items.length === 0) {
    const empty = document.createElement("li");
    empty.textContent = emptyText;
    listEl.appendChild(empty);
    return;
  }
  for (const booking of items) {
    listEl.appendChild(createBookingListItem(booking, true));
  }
}

async function loadStaffBookings() {
  if (!el.staffSection) {
    return;
  }
  el.staffBookedList.replaceChildren();
  el.staffCancelledList.replaceChildren();

  if (!state.user || state.user.role !== "staff") {
    el.staffSection.hidden = true;
    if (el.staffGuard) {
      el.staffGuard.hidden = false;
    }
    el.staffDateLabel.textContent = "";
    return;
  }

  if (el.staffGuard) {
    el.staffGuard.hidden = true;
  }
  el.staffSection.hidden = false;

  const scope = el.staffScope ? el.staffScope.value : "all";
  if (el.staffDateField) {
    el.staffDateField.hidden = scope !== "date";
  }
  const playDate = el.staffDateInput ? el.staffDateInput.value : "";

  if (scope === "date" && !playDate) {
    state.staffRequestId += 1;
    el.staffDateLabel.textContent = "Select a date to view bookings for that date.";
    el.staffBookedGroup.hidden = false;
    el.staffCancelledGroup.hidden = false;
    renderStaffList(el.staffBookedList, [], "No date selected.");
    renderStaffList(el.staffCancelledList, [], "No date selected.");
    return;
  }

  const requestId = ++state.staffRequestId;
  const params = new URLSearchParams();
  if (scope === "booked" || scope === "cancelled") {
    params.set("status", scope);
  } else if (scope === "date" && playDate) {
    params.set("date", playDate);
  }

  const query = params.toString();
  const url = "/api/admin/bookings/all" + (query ? "?" + query : "");

  try {
    const data = await apiFetch(url);
    if (requestId !== state.staffRequestId) {
      return;
    }
    const booked = data.bookings.filter((b) => b.status === "booked");
    const cancelled = data.bookings.filter((b) => b.status === "cancelled");

    const scopeLabel =
      scope === "date" && playDate ? "Date " + playDate : "All dates";
    el.staffDateLabel.textContent =
      scopeLabel +
      ": " +
      booked.length +
      " currently booked, " +
      cancelled.length +
      " cancelled (" +
      data.count +
      " total).";

    el.staffBookedGroup.hidden = scope === "cancelled";
    el.staffCancelledGroup.hidden = scope === "booked";

    if (!el.staffBookedGroup.hidden) {
      renderStaffList(
        el.staffBookedList,
        booked,
        "No active bookings found."
      );
    }
    if (!el.staffCancelledGroup.hidden) {
      renderStaffList(
        el.staffCancelledList,
        cancelled,
        "No cancelled bookings found."
      );
    }
  } catch (err) {
    if (requestId !== state.staffRequestId) {
      return;
    }
    showMessage(err.message, "error");
  }
}

async function cancelBooking(bookingId) {
  clearMessage();
  try {
    const cancelled = await apiFetch("/api/bookings/" + bookingId + "/cancel", {
      method: "POST",
    });
    showMessage("Cancelled booking #" + cancelled.id + ".", "success");
    await Promise.all([loadSlots(), loadMyBookings(), loadStaffBookings()]);
  } catch (err) {
    showMessage(err.message, "error");
  }
}

if (el.loginForm) {
  el.loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearMessage();
    const email = document.getElementById("login-email").value;
    const password = document.getElementById("login-password").value;

    try {
      const data = await apiFetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      state.user = data.user;
      setFlashMessage("Welcome back, " + state.user.name + ".", "success");
      window.location.href = postLoginDestination(state.user.role);
    } catch (err) {
      showMessage(err.message, "error");
    }
  });
}

if (el.registerForm) {
  el.registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearMessage();
    const name = document.getElementById("reg-name").value;
    const email = document.getElementById("reg-email").value;
    const password = document.getElementById("reg-password").value;

    try {
      const data = await apiFetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, email, password }),
      });
      setFlashMessage(
        "Account created for " + data.user.name + ". Please log in.",
        "success"
      );
      window.location.href = "login.html";
    } catch (err) {
      showMessage(err.message, "error");
    }
  });
}

if (el.logoutBtn) {
  el.logoutBtn.addEventListener("click", async () => {
    clearMessage();
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
      state.user = null;
      setFlashMessage("Logged out.", "success");
      window.location.replace("login.html");
    } catch (err) {
      showMessage(err.message, "error");
    }
  });
}

if (el.sidebarToggle) {
  const sidebarOverlay = document.createElement("div");
  sidebarOverlay.className = "sidebar-overlay";
  sidebarOverlay.setAttribute("aria-hidden", "true");
  document.body.appendChild(sidebarOverlay);

  const closeSidebar = () => {
    document.body.classList.remove("sidebar-open");
    el.sidebarToggle.setAttribute("aria-expanded", "false");
    el.sidebarToggle.setAttribute("aria-label", "Open navigation");
  };

  el.sidebarToggle.addEventListener("click", () => {
    const isOpen = document.body.classList.toggle("sidebar-open");
    el.sidebarToggle.setAttribute("aria-expanded", String(isOpen));
    el.sidebarToggle.setAttribute("aria-label", isOpen ? "Close navigation" : "Open navigation");
  });
  sidebarOverlay.addEventListener("click", closeSidebar);
  document.querySelectorAll(".site-nav a").forEach((link) => {
    link.addEventListener("click", closeSidebar);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeSidebar();
    }
  });
}

if (el.bookBtn) {
  el.bookBtn.addEventListener("click", async () => {
    clearMessage();
    if (!state.user) {
      showMessage("Please log in or create an account to book a court.", "error");
      return;
    }
    if (state.selectedHours.size === 0) {
      showMessage("Please select at least one available time slot.", "error");
      return;
    }

    const payload = {
      court_id: Number(el.courtSelect.value),
      date: el.dateInput.value,
      selected_hours: Array.from(state.selectedHours).sort((a, b) => a - b),
    };

    el.bookBtn.disabled = true;
    try {
      const booking = await apiFetch("/api/bookings/batch", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      showMessage(
        "Booked " + booking.bookings.length + " slot(s)! Total " + formatRupees(booking.total) + ".",
        "success"
      );
      await Promise.all([loadSlots(), loadMyBookings()]);
    } catch (err) {
      showMessage(err.message, "error");
    } finally {
      el.bookBtn.disabled = false;
    }
  });
}

if (el.courtSelect) {
  el.courtSelect.addEventListener("change", loadSlots);
}
if (el.dateInput) {
  el.dateInput.addEventListener("change", loadSlots);
}
if (el.staffScope) {
  el.staffScope.addEventListener("change", loadStaffBookings);
}
if (el.staffDateInput) {
  el.staffDateInput.addEventListener("change", loadStaffBookings);
}

async function init() {
  consumeFlashMessage();

  if (!API_BASE_URL) {
    showMessage("Set API_BASE_URL in js/config.js to the backend URL.", "error");
    return;
  }

  if (el.dateInput) {
    el.dateInput.value = todayISO();
  }
  if (el.staffDateInput) {
    el.staffDateInput.value = todayISO();
  }

  try {
    await checkSession();
    if ((el.loginForm || el.registerForm) && state.user) {
      window.location.replace(
        state.user.role === "staff" ? "staff.html" : "index.html"
      );
      return;
    }
    if (el.bookBtn && !state.user) {
      const courtId = new URLSearchParams(window.location.search).get("court_id");
      const next = /^\d+$/.test(courtId || "")
        ? "book.html?court_id=" + courtId
        : "book.html";
      window.location.replace("login.html?next=" + encodeURIComponent(next));
      return;
    }
    if (el.bookBtn && state.user.role === "staff") {
      window.location.replace("staff.html");
      return;
    }
    if (el.myBookings && !state.user) {
      window.location.replace("login.html?next=bookings.html");
      return;
    }
    if (el.myBookings && state.user.role === "staff") {
      window.location.replace("staff.html");
      return;
    }
    if (el.staffSection && !state.user) {
      window.location.replace("login.html?next=staff.html");
      return;
    }
    if (el.staffSection && state.user.role !== "staff") {
      window.location.replace("index.html");
      return;
    }

    await Promise.all([
      loadCourtsOverview(),
      loadCourtsSelect(),
    ]);
    await Promise.all([
      loadSlots(),
      loadMyBookings(),
      loadStaffBookings(),
    ]);
  } catch (err) {
    showMessage(err.message, "error");
  }
}

init();
