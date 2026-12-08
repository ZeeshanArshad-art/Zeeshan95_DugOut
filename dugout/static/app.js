"use strict";
const $ = (id) => document.getElementById(id);
const state = {
  pool: [],
  byId: new Map(),
  picks: new Set(),
  role: "",
  order: 0,
  busy: false,
};
const positions = {
  WK: "Wicket-keepers",
  BAT: "Batters",
  AR: "All-rounders",
  BOWL: "Bowlers",
};

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
async function api(path, options) {
  const res = await fetch(path, options);
  const data = await res.json();
  if (!res.ok) {
    const detail = data.detail?.problems || data.detail;
    throw new Error(
      Array.isArray(detail)
        ? detail.map((item) => item.msg || item).join(" · ")
        : detail,
    );
  }
  return data;
}
function showError(error) {
  $("alert").hidden = false;
  $("alert").textContent = error.message;
}
function restore(team) {
  $("teamName").value = team.team_name;
  $("owner").value = team.owner;
  state.picks = new Set(team.player_ids);
  state.role = "";
  $("search").value = $("club").value = "";
  render(team.captain, team.vice_captain);
  $("roster").scrollTop = 0;
}
function toggle(id) {
  if (state.picks.has(id)) state.picks.delete(id);
  else if (state.picks.size < state.config.size) state.picks.add(id);
  render();
}
function renderPool() {
  const query = $("search").value.trim().toLowerCase();
  const club = $("club").value;
  const pool = state.pool.filter(
    (p) =>
      (!state.role || p.role === state.role) &&
      (!club || p.franchise === club) &&
      (p.name + " " + p.player_id).toLowerCase().includes(query),
  );
  if (state.order) pool.sort((a, b) => state.order * (a.credits - b.credits));
  $("count").textContent = pool.length + " of " + state.pool.length;
  $("sort").textContent =
    "Credits " + (state.order === 1 ? "↑" : state.order === -1 ? "↓" : "↕");
  for (const btn of $("roles").children) {
    btn.classList.toggle("active", btn.value === state.role);
    btn.setAttribute("aria-pressed", btn.value === state.role);
  }
  const list = document.createDocumentFragment();
  for (const p of pool) {
    const picked = state.picks.has(p.player_id);
    const row = el("div", undefined, "row" + (picked ? " picked" : ""));
    const bio = el("div");
    bio.append(
      el("strong", p.name),
      el("small", p.franchise + " · " + p.player_id),
    );
    const pick = el("button", picked ? "−" : "+", "pick");
    const full = !picked && state.picks.size >= state.config.size;
    pick.setAttribute("aria-label", (picked ? "Remove " : "Add ") + p.name);
    pick.title = full
      ? "Remove a player from the XI first"
      : pick.getAttribute("aria-label");
    pick.disabled = full;
    pick.onclick = () => toggle(p.player_id);
    row.append(
      bio,
      el("span", p.role, "role " + p.role),
      el("b", p.credits.toFixed(1)),
      pick,
    );
    list.append(row);
  }
  if (!pool.length)
    list.append(el("p", "No players match these filters.", "empty"));
  $("roster").replaceChildren(list);
}
function render(captain = $("captain").value, vice = $("vice").value) {
  const players = [...state.picks].map((id) => state.byId.get(id));
  const { size, limits, budget, club_limit } = state.config;
  const cost = players.reduce((sum, p) => sum + p.credits, 0);
  const clubs = new Map();
  for (const p of players)
    clubs.set(p.franchise, (clubs.get(p.franchise) || 0) + 1);
  $("selected").textContent = players.length + "/" + size;
  $("spent").textContent = cost.toFixed(1);
  $("left").textContent = (budget - cost).toFixed(1);
  $("notice").hidden = true;
  const problems = [];
  if (players.length < size)
    problems.push("Pick " + (size - players.length) + " more");
  if (cost > budget) problems.push((cost - budget).toFixed(1) + " over budget");
  for (const [club, count] of clubs)
    if (count > club_limit) problems.push(club + " exceeds " + club_limit);
  for (const [name, code] of [
    ["captain", captain],
    ["vice", vice],
  ]) {
    const menu = $(name);
    menu.replaceChildren(new Option("Select player", ""));
    for (const p of players) menu.add(new Option(p.name, p.player_id));
    menu.value = state.picks.has(code) ? code : "";
  }
  $("squad").replaceChildren();
  for (const [role, [min, max]] of Object.entries(limits)) {
    const tier = el("div", undefined, "tier");
    tier.setAttribute("aria-label", positions[role]);
    const group = players.filter((p) => p.role === role);
    if (group.length < min || group.length > max)
      problems.push(role + " needs " + min + "–" + max);
    if (!group.length)
      tier.append(
        el("span", positions[role] + " · " + min + "–" + max, "empty-slot"),
      );
    for (const p of group) {
      const id = p.player_id;
      const shirt = el("button", undefined, "shirt");
      shirt.type = "button";
      shirt.title =
        "Remove " + p.name + " · " + p.role + " · " + p.credits + " cr";
      shirt.setAttribute("aria-label", shirt.title);
      const parts = p.name.split(" ");
      const initials = parts[0][0] + (parts.length > 1 ? parts.at(-1)[0] : "");
      shirt.append(
        el("span", initials, "jersey"),
        el(
          "span",
          parts.length > 1 ? initials[0] + ". " + parts.at(-1) : p.name,
          "surname",
        ),
      );
      if (id === captain || id === vice)
        shirt.append(el("em", id === captain ? "C" : "VC"));
      shirt.onclick = () => toggle(id);
      tier.append(shirt);
    }
    $("squad").append(tier);
  }
  if (!$("captain").value || !$("vice").value)
    problems.push("Choose both leaders");
  else if (captain === vice) problems.push("Choose different leaders");
  if (!$("teamName").value.trim() || !$("owner").value.trim())
    problems.push("Enter team and owner");
  $("valid").textContent = problems.length
    ? problems.slice(0, 2).join(" · ")
    : "✓ All selection rules met";
  $("valid").classList.toggle("ok", !problems.length);
  $("register").disabled = state.busy || problems.length > 0;
  renderPool();
}
async function register(event) {
  event.preventDefault();
  if (state.busy || $("register").disabled) return;
  const team = {
    team_name: $("teamName").value,
    owner: $("owner").value,
    player_ids: [...state.picks],
    captain: $("captain").value,
    vice_captain: $("vice").value,
  };
  state.busy = true;
  $("register").disabled = true;
  try {
    const saved = await api("/teams", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(team),
    });
    $("notice").className = "";
    $("notice").textContent =
      "Saved " +
      saved.team_name +
      " as team #" +
      saved.team_id +
      ". Open Saved teams to view it.";
  } catch (error) {
    $("notice").className = "error";
    $("notice").textContent = error.message;
  } finally {
    state.busy = false;
    $("register").disabled = !$("valid").classList.contains("ok");
    $("notice").hidden = false;
  }
}
async function savedTeams() {
  const teams = await api("/builder-teams");
  $("records").replaceChildren();
  if (!teams.length)
    $("records").append(
      el(
        "p",
        "Register your first XI in Team builder to see it here.",
        "empty",
      ),
    );
  for (const team of teams.reverse()) {
    const card = el("article", undefined, "card");
    card.append(
      el("div", "Team #" + team.team_id + " · " + team.owner, "meta"),
      el("h2", team.team_name),
      el(
        "b",
        team.credits_used.toFixed(1) +
          " credits · " +
          team.credits_left.toFixed(1) +
          " left",
      ),
      el(
        "p",
        "Captain: " +
          team.captain_name +
          " · Vice-captain: " +
          team.vice_captain_name,
      ),
      el(
        "p",
        team.player_ids.map((id) => state.byId.get(id)?.name || id).join(", "),
      ),
    );
    const button = el("button", "Load into builder →", "load");
    button.disabled = team.player_ids.some((id) => !state.byId.has(id));
    button.onclick = () => {
      restore(team);
      showPage("builder");
      window.scrollTo(0, 0);
    };
    card.append(button);
    $("records").append(card);
  }
}
async function matches() {
  const rows = await api("/matches");
  $("scores").replaceChildren();
  for (const [index, match] of rows.entries()) {
    const card = el("article", undefined, "card");
    card.append(
      el(
        "div",
        "Match " + (index + 1) + " · " + match.date + " · " + match.venue,
        "meta",
      ),
    );
    for (const side of match.innings) {
      const line = el("div", undefined, "cardline");
      const score = el("strong", side.runs + "/" + side.wickets);
      score.append(el("small", "  (" + side.overs + " ov)"));
      line.append(
        el("span", side.team + (side.super_over ? " • Super over" : "")),
        score,
      );
      card.append(line);
    }
    card.append(
      el("strong", match.result, "result"),
      el("div", "Top scorers", "meta"),
      el("p", match.top_scorers.map((p) => p.name + " " + p.runs).join(" · ")),
    );
    $("scores").append(card);
  }
}
async function showPage(page) {
  $("alert").hidden = true;
  for (const button of document.querySelectorAll("nav button")) {
    const active = button.dataset.page === page;
    button.classList.toggle("active", active);
    $(button.dataset.page).hidden = !active;
  }
  try {
    if (page === "saved") await savedTeams();
    if (page === "matches") await matches();
  } catch (error) {
    showError(error);
  }
}
async function init() {
  [state.config, state.pool] = await Promise.all([
    api("/builder-config"),
    api("/players").then((response) => response.players),
  ]);
  state.byId = new Map(state.pool.map((p) => [p.player_id, p]));
  for (const club of [...new Set(state.pool.map((p) => p.franchise))].sort())
    $("club").add(new Option(club, club));
  for (const role of ["", ...Object.keys(state.config.limits)]) {
    const button = el("button", role || "All");
    button.value = role;
    button.title = positions[role] || "All roles";
    button.onclick = () => {
      state.role = role;
      renderPool();
      $("roster").scrollTop = 0;
    };
    $("roles").append(button);
  }
  for (const button of document.querySelectorAll("nav button"))
    button.onclick = () => showPage(button.dataset.page);
  for (const id of ["search", "club"])
    $(id).oninput = () => {
      renderPool();
      $("roster").scrollTop = 0;
    };
  $("sort").onclick = () => {
    state.order = state.order === -1 ? 1 : -1;
    renderPool();
    $("roster").scrollTop = 0;
  };
  for (const id of ["captain", "vice", "teamName", "owner"])
    $(id).oninput = () => render();
  $("team").onsubmit = register;
  $("reset").onclick = () => restore(state.config.starter);
  $("clear").onclick = () => {
    state.picks.clear();
    render();
  };
  const cfg = state.config;
  $("rules").textContent =
    "Choose " +
    cfg.size +
    " distinct players for at most " +
    cfg.budget +
    " credits, with up to " +
    cfg.club_limit +
    " from one franchise. " +
    Object.entries(cfg.limits)
      .map(([role, limit]) => positions[role] + " " + limit.join("–"))
      .join(", ") +
    ". Choose two different members of the XI as captain and vice-captain.";
  restore(cfg.starter);
}
init().catch(showError);
