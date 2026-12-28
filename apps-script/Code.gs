/**
 * Baby shower RSVP backend: a Google Apps Script attached to your invite-list spreadsheet.
 *
 * Paste this whole file into Extensions → Apps Script in the guest-list Google Sheet,
 * then deploy it as a web app (see README.md, "Connect RSVPs").
 *
 * What it does
 *   • Search:  the website sends what a guest typed; this returns up to 5 matching invitations,
 *              each with only its display name, seat count and current RSVP. It never sends
 *              addresses, emails or the whole list.
 *   • RSVP:    saves the guest's reply to an "RSVPs" tab (one row per invitation, updated
 *              if they change their answer). Your invite list tab is never edited.
 */

// ---------- Settings: match these to your sheet ----------
const GUEST_TAB = "";   // name of the tab with your invite list; "" = the first tab

// The script finds the header row (within the first 20 rows) and the columns by their
// header text, ignoring case. For each setting, the first word that matches a header wins.
const NAME_HEADERS   = ["household", "name on invite", "invitation", "name"]; // shown to the guest
const SEATS_HEADERS  = ["total", "seats", "party size", "count"];            // seats per invitation
const SEARCH_HEADERS = ["adult names", "kid names", "also search", "nickname"]; // extra names to match (optional, all used)
const STATUS_HEADER  = "invite";  // optional column: only rows with one of these values can RSVP
const CAN_RSVP       = ["yes", "maybe"];

const RSVP_TAB = "RSVPs";
const MAX_RESULTS = 5;
// ----------------------------------------------------------

function doGet(e) {
  const p = (e && e.parameter) || {};
  try {
    if (p.action === "search") return json_({ ok: true, results: search_(p.q || "") });
    return json_({ ok: true, hello: "Baby shower RSVP service is running." });
  } catch (err) {
    console.error(err);
    return json_({ ok: false, error: "Something went wrong. Please try again." });
  }
}

function doPost(e) {
  const p = (e && e.parameter) || {};
  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(10000);
    if (p.action !== "rsvp") return json_({ ok: false, error: "Unknown request." });
    return json_(saveRsvp_(p));
  } catch (err) {
    console.error(err);
    return json_({ ok: false, error: "Something went wrong saving your RSVP. Please try again." });
  } finally {
    try { lock.releaseLock(); } catch (_) {}
  }
}

// ---------- Guest list ----------

function guests_() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sh = GUEST_TAB ? ss.getSheetByName(GUEST_TAB) : ss.getSheets()[0];
  if (!sh) throw new Error(`No tab named "${GUEST_TAB}"`);
  const values = sh.getDataRange().getDisplayValues();

  const findIn = (headers, words) => {
    for (const w of words) {
      const i = headers.findIndex((h) => h.includes(w));
      if (i >= 0) return i;
    }
    return -1;
  };

  // Find the header row: the first row that has both a name and a seats column.
  let headerRow = -1, headers = [];
  for (let r = 0; r < Math.min(20, values.length); r++) {
    const hs = values[r].map((h) => String(h).trim().toLowerCase());
    if (findIn(hs, NAME_HEADERS) >= 0 && findIn(hs, SEATS_HEADERS) >= 0) { headerRow = r; headers = hs; break; }
  }
  if (headerRow < 0) throw new Error("Couldn't find a header row with a name column and a seats column.");

  const nameCol = findIn(headers, NAME_HEADERS);
  const seatsCol = findIn(headers, SEATS_HEADERS);
  const searchCols = SEARCH_HEADERS.map((w) => headers.findIndex((h) => h.includes(w))).filter((i) => i >= 0);
  const statusCol = headers.indexOf(STATUS_HEADER);

  const list = [];
  for (let r = headerRow + 1; r < values.length; r++) {
    const row = values[r];
    const name = String(row[nameCol]).trim();
    const seats = parseInt(row[seatsCol], 10);
    if (!name || !(seats > 0)) continue;
    if (statusCol >= 0 && !CAN_RSVP.includes(String(row[statusCol]).trim().toLowerCase())) continue;
    list.push({
      id: r + 1, // sheet row number
      name,
      seats,
      also: searchCols.map((i) => row[i]).join(" "),
    });
  }
  return list;
}

const STOP = new Set(["the", "and", "family", "mr", "mrs", "ms", "dr", "&"]);
const words_ = (s) =>
  String(s).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9'\- ]+/g, " ").split(/[\s\-]+/).filter((w) => w && !STOP.has(w));

function search_(q) {
  const toks = words_(q).filter((t) => t.length >= 2);
  if (!toks.length) return [];

  const scored = guests_().map((g) => {
    const ws = words_(`${g.name} ${g.also}`);
    const score = toks.filter((t) => ws.some((w) => w.startsWith(t))).length;
    return { g, score };
  }).filter((x) => x.score > 0);
  if (!scored.length) return [];

  const best = Math.max(...scored.map((x) => x.score));
  const replies = rsvps_();
  return scored
    .filter((x) => x.score === best)
    .slice(0, MAX_RESULTS)
    .map(({ g }) => publicInvite_(g, replies));
}

function publicInvite_(g, replies) {
  const r = replies.get(key_(g.name));
  return {
    id: g.id,
    name: g.name,
    seats: g.seats,
    rsvp: r ? { attending: r.attending, count: r.count } : null,
  };
}

// ---------- RSVPs tab ----------

// One row per household, matched by its name, so re-copying or re-sorting the guest list is safe.
const RSVP_HEADERS = ["Invite", "Seats", "Attending", "Count", "Message", "Updated"];
const key_ = (name) => String(name).trim().toLowerCase();

function rsvpSheet_() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let sh = ss.getSheetByName(RSVP_TAB);
  if (!sh) {
    sh = ss.insertSheet(RSVP_TAB);
    sh.appendRow(RSVP_HEADERS);
    sh.setFrozenRows(1);
    sh.getRange(1, 1, 1, RSVP_HEADERS.length).setFontWeight("bold");
  }
  return sh;
}

function rsvps_() {
  const sh = rsvpSheet_();
  const map = new Map();
  const values = sh.getDataRange().getValues();
  for (let i = 1; i < values.length; i++) {
    const [invite, seats, attending, count, message] = values[i];
    if (invite) map.set(key_(invite), { line: i + 1, attending, count: Number(count) || 0, message });
  }
  return map;
}

function saveRsvp_(p) {
  const g = guests_().find((x) => x.name === p.name);
  if (!g) return { ok: false, error: "We couldn't find that invitation. Please search again." };

  const attending = p.attending === "Yes" ? "Yes" : p.attending === "No" ? "No" : null;
  if (!attending) return { ok: false, error: "Please let us know if you can make it." };

  let count = attending === "Yes" ? parseInt(p.count, 10) : 0;
  if (attending === "Yes" && !(count >= 1)) count = 1;
  if (count > g.seats) {
    return { ok: false, error: `Your invitation is for ${g.seats} guest${g.seats === 1 ? "" : "s"}. Please choose up to ${g.seats}.` };
  }

  const sh = rsvpSheet_();
  const replies = rsvps_();
  const prev = replies.get(key_(g.name));
  const msg = String(p.message || "").slice(0, 2000);
  const message = msg || (prev ? prev.message : "");
  const row = [g.name, g.seats, attending, count, message, new Date()];

  if (prev) sh.getRange(prev.line, 1, 1, row.length).setValues([row]);
  else sh.appendRow(row);

  replies.set(key_(g.name), { attending, count });
  return { ok: true, invite: publicInvite_(g, replies) };
}

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

/** Run this once from the Apps Script editor to check your columns are found. */
function testSetup() {
  const list = guests_();
  console.log(`Found ${list.length} invitations, ${list.reduce((a, g) => a + g.seats, 0)} seats total.`);
  console.log("First few:", JSON.stringify(list.slice(0, 3).map((g) => ({ name: g.name, seats: g.seats }))));
  rsvpSheet_();
  console.log(`"${RSVP_TAB}" tab is ready.`);
}
