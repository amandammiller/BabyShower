#!/usr/bin/env python3
"""Encrypt src/index.html with the site password and write the published index.html.

    python3 build.py

The password comes from the SITE_PASSWORD environment variable, or the .password file
(git-ignored), or a prompt. Guests' typing is forgiven: case and spaces don't matter.

How it works: PBKDF2-SHA256 turns the password into two keys. The page is encrypted with
AES-256-CBC and signed with HMAC-SHA256, so a wrong password is detected and nothing is
readable without the right one. The browser reverses this with Web Crypto. Only Python's
standard library and the openssl command are needed.
"""
import base64, getpass, hashlib, hmac, json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "index.html"
OUT = ROOT / "index.html"
ITERATIONS = 250_000


def normalize(pw: str) -> str:
    return "".join(pw.split()).lower()


def password() -> str:
    if os.environ.get("SITE_PASSWORD"):
        return os.environ["SITE_PASSWORD"]
    f = ROOT / ".password"
    if f.exists():
        return f.read_text().strip()
    return getpass.getpass("Site password: ")


def encrypt(plaintext: bytes, pw: str) -> dict:
    salt, iv = os.urandom(16), os.urandom(16)
    keys = hashlib.pbkdf2_hmac("sha256", normalize(pw).encode(), salt, ITERATIONS, dklen=64)
    enc_key, mac_key = keys[:32], keys[32:]
    ct = subprocess.run(
        ["openssl", "enc", "-aes-256-cbc", "-K", enc_key.hex(), "-iv", iv.hex(), "-nosalt"],
        input=plaintext, capture_output=True, check=True,
    ).stdout
    mac = hmac.new(mac_key, iv + ct, hashlib.sha256).digest()
    b64 = lambda b: base64.b64encode(b).decode()
    return {"salt": b64(salt), "iv": b64(iv), "ct": b64(ct), "mac": b64(mac), "iter": ITERATIONS}


def main():
    pw = password()
    if len(normalize(pw)) < 6:
        sys.exit("Password is too short.")
    data = encrypt(SRC.read_bytes(), pw)
    OUT.write_text(LOCK_PAGE.replace("__DATA__", json.dumps(data)))
    print(f"Wrote {OUT.name}: {len(data['ct']) // 1024} KB encrypted.")


LOCK_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Welcome aboard, baby Grant!</title>
  <meta name="description" content="Enter the password from your invitation.">
  <meta property="og:title" content="Welcome aboard, baby Grant!">
  <meta property="og:description" content="Enter the password from your invitation.">
  <meta property="og:type" content="website">
  <meta name="robots" content="noindex">
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🌙</text></svg>">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,500;1,400&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0; min-height: 100vh; display: grid; place-items: center;
      background: #f5f8fc; color: #1e2b3c;
      font: 400 17px/1.6 "Inter", system-ui, sans-serif; -webkit-font-smoothing: antialiased;
    }
    main { width: 100%; max-width: 420px; padding: 32px 22px; text-align: center; }
    svg { width: 150px; height: auto; display: block; margin: 0 auto 16px; }
    h1 { font: 500 44px/1.1 "EB Garamond", Garamond, Georgia, serif; margin: 0 0 10px; }
    h1 .name { color: #264872; }
    .nowrap { white-space: nowrap; }
    p { color: #5f6b7a; margin: 0 0 24px; }
    form { display: flex; gap: 10px; }
    input {
      flex: 1; min-width: 0; font: inherit; color: inherit; padding: 12px 14px;
      border: 1.5px solid #dbe3ee; border-radius: 12px; background: #fff;
    }
    input:focus { outline: none; border-color: #3a5f8f; box-shadow: 0 0 0 4px rgba(58,95,143,.18); }
    button {
      font: 600 15px/1 "Inter", sans-serif; padding: 12px 22px; border-radius: 999px;
      border: 0; background: #3a5f8f; color: #fff; cursor: pointer;
    }
    button:hover { background: #264872; }
    button[disabled] { opacity: .6; cursor: default; }
    .err { color: #9a3b2e; font-size: 15px; margin: 14px 0 0; min-height: 1.6em; }
  </style>
</head>
<body>
  <main id="lock" hidden>
    <svg viewBox="0 0 200 130" aria-hidden="true">
      <path d="M118 18a44 44 0 1 0 38 66A36 36 0 1 1 118 18z" fill="#cddbee"/>
      <g fill="#8eaad0">
        <path d="M44 22l2.4 6.6L53 31l-6.6 2.4L44 40l-2.4-6.6L35 31l6.6-2.4z"/>
        <path d="M170 30l1.6 4.4 4.4 1.6-4.4 1.6L170 42l-1.6-4.4-4.4-1.6 4.4-1.6z"/>
        <circle cx="160" cy="62" r="2.2"/><circle cx="30" cy="60" r="1.8"/>
      </g>
      <path d="M58 118h104a20 20 0 0 0 0-40 28 28 0 0 0-52-8 22 22 0 0 0-34 14 17 17 0 0 0-18 34z"
            fill="#fff" stroke="#d3deec" stroke-width="2"/>
    </svg>
    <h1>Welcome aboard, <span class="nowrap"><span class="name">baby Grant</span>!</span></h1>
    <p>Enter the password from your invitation.</p>
    <form id="f">
      <input id="pw" type="password" autocomplete="current-password" placeholder="Password" aria-label="Password" autofocus>
      <button id="go" type="submit">Open</button>
    </form>
    <p class="err" id="err" role="alert"></p>
  </main>

  <script>
  (() => {
    const DATA = __DATA__;
    const KEY = "baby-grant-pw";
    const b = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
    const norm = (s) => s.replace(/\s+/g, "").toLowerCase();

    async function unlock(pw) {
      const s = crypto.subtle;
      const base = await s.importKey("raw", new TextEncoder().encode(norm(pw)), "PBKDF2", false, ["deriveBits"]);
      const bits = new Uint8Array(await s.deriveBits(
        { name: "PBKDF2", salt: b(DATA.salt), iterations: DATA.iter, hash: "SHA-256" }, base, 512));
      const iv = b(DATA.iv), ct = b(DATA.ct);
      const signed = new Uint8Array(iv.length + ct.length); signed.set(iv); signed.set(ct, iv.length);
      const macKey = await s.importKey("raw", bits.slice(32), { name: "HMAC", hash: "SHA-256" }, false, ["verify"]);
      if (!(await s.verify("HMAC", macKey, b(DATA.mac), signed))) return null;
      const aesKey = await s.importKey("raw", bits.slice(0, 32), "AES-CBC", false, ["decrypt"]);
      return new TextDecoder().decode(await s.decrypt({ name: "AES-CBC", iv }, aesKey, ct));
    }

    function show(html) {
      document.open();
      document.write(html);
      document.close();
    }

    const insecure = !window.crypto || !crypto.subtle;

    (async () => {
      const saved = localStorage.getItem(KEY);
      if (saved) {
        const html = await unlock(saved).catch(() => null);
        if (html) return show(html);
        localStorage.removeItem(KEY);
      }
      document.getElementById("lock").hidden = false;
      document.getElementById("pw").focus();
    })();

    document.getElementById("f").addEventListener("submit", async (e) => {
      e.preventDefault();
      const pw = document.getElementById("pw").value;
      const go = document.getElementById("go"), err = document.getElementById("err");
      if (!pw.trim()) return;
      if (insecure) {
        err.textContent = "This page needs a secure connection. Try again in a few minutes, or open it with https://.";
        return;
      }
      go.disabled = true; go.textContent = "Opening…"; err.textContent = "";
      const html = await unlock(pw).catch(() => null);
      if (html) {
        localStorage.setItem(KEY, pw);
        return show(html);
      }
      err.textContent = "That password doesn't match. Check your invitation and try again.";
      go.disabled = false; go.textContent = "Open";
    });
  })();
  </script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
