// Property inspector of the GitHub Monitor plugin (one page for every action).
// Every <select>/<input>/<textarea> with data-setting="name" (and data-default) is bound to the action's settings and
// saved at once with setSettings (the whole object). Rows with data-for="ci counts ..." show only for those actions.
// The token is never a setting: the Connect button sends it once to the plugin and clears the field; the plugin
// verifies it with GitHub and keeps it in the system's credential store. Messages (contracts/streamdock.md):
//   sendToPlugin {"request": "account"} -> {"account": {"connected", "login", "source", "expires"}}
//   sendToPlugin {"request": "connect", "token": "..."} -> {"account": {...}} or {"account": {...}, "error": "why"}
//   sendToPlugin {"request": "disconnect"} -> {"account": {...}}
//   sendToPlugin {"request": "repos"} -> {"repos": [{"id", "private", "archived", "actions"}]} or {"repos": [], "error"}
"use strict";

let socket = null;
let piUUID = null;
let actionUUID = null;
let settings = {};
let account = null;
let repos = null; // null until the plugin answered
let repoError = null;

const HELP = {
  ci: "The latest CI result of the repository's branch. Press the key to open the run.",
  overview: "How many of your repositories that use GitHub Actions fail or run CI. Press to open the first failing run.",
  counts: "A count from GitHub's search. Press to open the list.",
  repos: "Turn the knob for the next repository; press it to open the repository's Actions page.",
  queue: "Turn the knob to scroll; press it to open the pull request.",
  contributions: "Your streak and today's contributions; on a knob, turn to scroll back through the weeks.",
  alerts: "Open Dependabot alerts. The number stays hidden unless you show it (for streams).",
  releases: "Downloads of the matching release assets. Press to open the release.",
  status: "GitHub's public status page. Needs no token.",
  budget: "Your token's expiry and the hourly API budget left (shared with your other tools).",
};

function kind() {
  return (actionUUID || "").split(".").pop();
}

function send(message) {
  if (socket && socket.readyState === 1) socket.send(JSON.stringify(message));
}

function toPlugin(payload) {
  send({ event: "sendToPlugin", action: actionUUID, context: piUUID, payload: payload });
}

function saveSettings() {
  send({ event: "setSettings", context: piUUID, payload: settings });
}

function option(select, value, text) {
  const o = document.createElement("option");
  o.value = value;
  o.textContent = text;
  select.appendChild(o);
}

function fillRepos() {
  const select = document.getElementById("repo");
  const saved = settings.repo || "";
  select.textContent = "";
  const none = kind() === "alerts" ? "All my repositories with Actions" : kind() === "counts" ? "(for the repository count only)" : "Choose a repository";
  option(select, "", repos === null ? "Loading the list..." : none);
  (repos || []).filter((r) => !r.archived).forEach((r) => option(select, r.id, r.id + (r.private ? " (private)" : "")));
  if (saved && !(repos || []).some((r) => r.id === saved)) option(select, saved, saved + (repos === null ? "" : " (not found)"));
  select.value = saved;

  const box = document.getElementById("exclude");
  box.textContent = "";
  const excluded = Array.isArray(settings.exclude) ? settings.exclude : [];
  const listed = (repos || []).filter((r) => r.actions && !r.archived);
  if (repos !== null && listed.length === 0) box.textContent = repoError || "No repository uses GitHub Actions.";
  listed.forEach((r) => {
    const label = document.createElement("label");
    const check = document.createElement("input");
    check.type = "checkbox";
    check.value = r.id;
    check.checked = excluded.includes(r.id);
    check.dataset.exclude = "1";
    label.appendChild(check);
    label.appendChild(document.createTextNode(r.id));
    box.appendChild(label);
  });
}

function fillAccount() {
  const line = document.getElementById("account-line");
  const error = document.getElementById("account-error");
  if (!account) {
    line.textContent = "Checking...";
  } else if (account.connected) {
    const who = account.login ? "Connected as " + account.login : "Connected";
    const where = { environment: " (from GITHUB_MONITOR_TOKEN)", file: " (from credentials.env)", keyring: "", memory: " (simulated)" };
    line.textContent = who + (where[account.source] || "") + (account.expires ? ", expires " + account.expires : "") + ".";
  } else {
    line.textContent = "Not connected. Paste a fine-grained, read-only token and press Connect.";
  }
  document.getElementById("disconnect-row").hidden = !(account && account.connected && account.source === "keyring");
  error.hidden = !(account && account.error);
  error.textContent = account && account.error ? account.error : "";
  error.className = "status error";
}

function fill() {
  const k = kind();
  document.querySelectorAll("[data-for]").forEach((row) => {
    row.hidden = !row.dataset.for.split(" ").includes(k);
  });
  document.querySelectorAll("[data-setting]").forEach((el) => {
    const name = el.dataset.setting;
    const value = settings[name] === undefined ? el.dataset.default : String(settings[name]);
    if (el.id !== "repo" && !el.closest("[hidden]")) el.value = value;
  });
  document.getElementById("help-text").textContent = HELP[k] || "";
  fillRepos();
  fillAccount();
}

// Stream Dock calls this when the property inspector opens.
// eslint-disable-next-line no-unused-vars
function connectElgatoStreamDeckSocket(port, uuid, registerEvent, appInfo, actionInfo) {
  piUUID = uuid;
  try {
    const parsed = JSON.parse(actionInfo);
    actionUUID = parsed.action;
    settings = parsed.payload.settings || {};
  } catch (e) {
    settings = {};
  }
  fill();
  socket = new WebSocket("ws://127.0.0.1:" + port);
  socket.onopen = () => {
    send({ event: registerEvent, uuid: uuid });
    send({ event: "getSettings", context: uuid });
    toPlugin({ request: "account" });
    toPlugin({ request: "repos" });
  };
  socket.onmessage = (message) => {
    const data = JSON.parse(message.data);
    const payload = data.payload || {};
    if (data.event === "didReceiveSettings") {
      settings = payload.settings || {};
      fill();
    } else if (data.event === "sendToPropertyInspector") {
      if (payload.account) {
        account = Object.assign({}, payload.account, { error: payload.error || null });
        if (account.connected && !payload.error && repos !== null && repos.length === 0) toPlugin({ request: "repos" });
      }
      if (Array.isArray(payload.repos)) {
        repos = payload.repos;
        repoError = payload.error || null;
      }
      fill();
    }
  };
}

document.addEventListener("change", (event) => {
  const el = event.target;
  if (el.dataset && el.dataset.exclude) {
    const chosen = Array.from(document.querySelectorAll("#exclude input:checked")).map((c) => c.value);
    settings.exclude = chosen;
    saveSettings();
    return;
  }
  if (el.dataset && el.dataset.setting) {
    const value = el.value;
    if (el.dataset.setting === "showPrivate" || el.dataset.setting === "showTitles" || el.dataset.setting === "showCounts") {
      settings[el.dataset.setting] = value === "true";
    } else {
      settings[el.dataset.setting] = value;
    }
    saveSettings();
    fill();
  }
});

document.addEventListener("click", (event) => {
  if (event.target.id === "connect") {
    const field = document.getElementById("token");
    const token = field.value.trim();
    field.value = ""; // never kept on the page
    if (!token) return;
    account = Object.assign({}, account || {}, { error: null });
    document.getElementById("account-line").textContent = "Checking the token with GitHub...";
    toPlugin({ request: "connect", token: token });
  } else if (event.target.id === "disconnect") {
    toPlugin({ request: "disconnect" });
  } else if (event.target.id === "reload") {
    repos = null;
    fill();
    toPlugin({ request: "repos" });
  }
});
