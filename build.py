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
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>⛵</text></svg>">
  <link rel="stylesheet" href="https://use.typekit.net/kgl6zac.css">
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0; min-height: 100vh; display: grid; place-items: center;
      background: #f3f7fa; color: #4a73b9;
      font: 400 18px/1.55 "benton-modern-text", Georgia, serif; -webkit-font-smoothing: antialiased;
    }
    main { width: 100%; max-width: 440px; padding: 32px 22px; text-align: center; }
    img { width: 100%; max-width: 360px; height: auto; display: block; margin: 0 auto 22px;
          border-radius: 4px; box-shadow: 0 18px 40px -24px rgba(40,70,110,.5); }
    .eyebrow { font-size: 19px; line-height: 1.3; font-variant-caps: all-small-caps; letter-spacing: .12em; margin: 0 0 2px; color: #4a73b9; }
    h1 { font: italic 400 54px/1.1 "benton-modern-text", Georgia, serif; margin: 0 0 14px; }
    p { color: #50699a; margin: 0 0 24px; }
    form { display: flex; gap: 10px; }
    input {
      flex: 1; min-width: 0; height: 48px; font: 400 16px/1.4 "benton-modern-text", Georgia, serif; color: inherit;
      padding: 0 14px; border: 1.5px solid #d6e1ec; border-radius: 6px; background: #fff;
    }
    input::placeholder { color: #5b729b; opacity: 1; }
    input:focus { outline: none; border-color: #4a73b9; box-shadow: 0 0 0 4px rgba(74,115,185,.18); }
    button {
      font: 400 18px/1 "benton-modern-text", Georgia, serif; font-variant-caps: all-small-caps; letter-spacing: .08em;
      height: 48px; padding: 0 20px 3px; border-radius: 6px; border: 0; background: #4a73b9; color: #fff; cursor: pointer;
    }
    button:hover { background: #3a5d9c; }
    button[disabled] { opacity: .6; cursor: default; }
    .err { color: #9a3b2e; font-size: 16px; margin: 14px 0 0; min-height: 1.6em; }
  </style>
</head>
<body>
  <main id="lock" hidden>
    <img src="img/sailboat-1200.webp" width="1200" height="787" alt="A watercolor sailboat at sea">
    <p class="eyebrow">Welcome aboard</p>
    <h1>Baby Grant!</h1>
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
      err.textContent = "That password doesn’t match. Check your invitation and try again.";
      go.disabled = false; go.textContent = "Open";
    });
  })();
  </script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
