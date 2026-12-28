# Baby Shower site

A one-page baby shower site for the link on the paper invitations:

- **Details:** date, time and place, with Add to Calendar (Google, Apple and Outlook) and Directions buttons.
- **RSVP by name search:** a guest types their name, picks their invitation, sees how many seats it has, and enters whether they're coming and how many from their group. They can come back later and change their answer.
- **Registry:** a button to your Babylist registry. Babylist doesn't let other sites embed its registry pages, so this links out.

There's no build step. It's one `index.html` file, plus a small Google Apps Script that connects it to your invite-list Google Sheet.

```
src/index.html        the readable site (shower details are in the SHOWER block near the bottom)
build.py              encrypts src/index.html with the password and writes index.html
index.html            the published, password-locked page (generated; don't edit by hand)
apps-script/Code.gs   the RSVP backend; paste it into your Google Sheet
.password             the site password, used by build.py (never published)
```

## Password

The whole page is encrypted with the password printed on the invitations, which is kept in `.password`. Guests see a "Welcome aboard, baby Grant!" screen and type the password. Capitals and spaces don't matter, and their browser remembers it after the first time. The published `index.html` holds only scrambled text, so the date, address and phone number can't be read from the page source or from GitHub.

`src/` and `.password` are git-ignored so they never reach the public repo. They live only on this Mac, so keep them backed up.

**After any change to `src/index.html`, rebuild:**

```bash
cd ~/src/BabyShower && python3 build.py
```

To change the password, edit `.password` and rebuild. Guests who already opened the site will be asked for the new one.

## 1. Fill in the details

Open `src/index.html`, scroll to `const SHOWER = {` and edit the baby name, date, times, venue, address, RSVP-by date and your Babylist link. Everything on the page updates from that block.

## 2. Connect RSVPs to your Google Sheet

The invite list stays in Google Sheets and is the source of truth. The site asks the sheet for matching names and only gets back each invitation's **name, seat count and current RSVP**. Addresses and other columns never leave the sheet.

**Sheet layout.** The script works with the guest list layout from the Claude spreadsheet. It finds the header row by itself, even if it isn't row 1, and uses these columns:

| Column | Used for |
| --- | --- |
| **Invite** (Yes / Maybe / No) | Only **Yes** households can find themselves. Switch a Maybe to Yes and they can RSVP right away. |
| **Household** | The name guests see, for example "The Smith Family". |
| **Adult names**, **Kid names** | Extra names to search by, so a first name or a last name both find the household. |
| **Total** | Seats on the invitation, which is the most that household can RSVP for. |

Other columns (Town, Notes, Group and so on) are ignored and never sent to the website.

**Where the list lives.** You keep editing the guest list in the Claude spreadsheet ("Baby shower guest list"). The website reads a copy in the Google Sheet "Baby Shower RSVPs" (in your Google Drive), because a Google script can't read a Claude spreadsheet. After you change the list, ask Claude to "re-copy the guest list to the Google Sheet." That replaces only the **Guest list** tab. RSVPs in the **RSVPs** tab are kept and matched by household name, so if you rename a household after it has RSVP'd, rename it in the RSVPs tab too.

**Set up the script (about 5 minutes):**

1. In the Baby Shower RSVPs Google Sheet, open **Extensions → Apps Script**.
2. Delete what's there, paste in all of `apps-script/Code.gs`, and save.
3. Choose **testSetup** in the function menu and click **Run**. Approve the permissions prompt (it's your own script). The log should say "Found N invitations…", and an **RSVPs** tab appears in the sheet.
4. Click **Deploy → New deployment**, choose the gear icon, then **Web app**:
   - Execute as: **Me**
   - Who has access: **Anyone**
5. Copy the **Web app URL** (it ends in `/exec`) and paste it into `rsvpEndpoint` in `src/index.html`, then run `python3 build.py`.

Replies land in the **RSVPs** tab with one row per invitation: Invite, Seats, Attending, Count, Message and Updated. If a guest changes their answer, the same row is updated. For a running headcount, put `=SUM(RSVPs!D:D)` in any cell.

> If you edit `Code.gs` later, use **Deploy → Manage deployments → Edit → New version** so the URL stays the same.

## 3. Preview locally

```bash
cd ~/src/BabyShower && python3 -m http.server 8765
```

Then open http://localhost:8765 and enter the password. Until `rsvpEndpoint` is set, the local preview uses a pretend guest list (try "rivera", "smith" or "sam"). Once the site is live, guests see "RSVPs aren't connected yet" until the URL is set.

## 4. Publish on baby-miller.com (GitHub Pages)

This uses the same setup as the Blue Hydrangea Stitcher site.

1. Create a GitHub repo and push:
   ```bash
   cd ~/src/BabyShower && gh repo create BabyShower --public --source . --push
   ```
   GitHub Pages on a free account needs a public repo. That's fine: only the encrypted page is pushed, never `src/` or `.password`.
2. In the repo, go to **Settings → Pages** and set Source to **Deploy from a branch**, `main`, `/ (root)`.
3. The `CNAME` file already holds `baby-miller.com`. In **Settings → Pages → Custom domain**, enter `baby-miller.com` and save.
4. In GoDaddy, go to **My Products → baby-miller.com → DNS** and set these records:
   - Delete GoDaddy's default `A` record for `@` (the "Parked" one) and any `www` record that's already there.
   - Add four `A` records, Name `@`, values `185.199.108.153`, `185.199.109.153`, `185.199.110.153` and `185.199.111.153`.
   - Add a `CNAME` record, Name `www`, value `amandammiller.github.io`.
   - DNS changes can take from a few minutes to a few hours to work.
5. Once the DNS check passes, tick **Enforce HTTPS**.

**Prefer Cloudflare Pages?** It works too. Create a Pages project from the GitHub repo with no build command and output directory `/`, then add the custom domain in Pages. It's easiest if the domain is registered at Cloudflare.
