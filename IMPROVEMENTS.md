# VendorVault — local improvements (2026-12-18)

Local improved copy prepared from the public GitHub repo
`Satyabhama-Pani/vendorvault` (source fetched file-by-file; screenshots and
databases skipped). **Nothing was pushed, deployed, or changed in
production** (Netlify / Render / Supabase untouched). The uploaded files in
`~/workspace/user/files/` were not modified, and the uploaded SQLite
databases were not opened.

The codebase was already in good shape (JWT + role checks, ownership checks
on contractor documents, PDF magic-byte/page validation, HTML escaping in
the frontend, responsive CSS with focus/reduced-motion support). The
changes below fix real bugs and harden the edges without changing the
API contract the deployed frontend relies on.

## Bugs fixed

1. **Deleting a document that had expiry notifications failed** —
   notifications referencing the document blocked the foreign key.
   `DELETE /documents/{id}` now deletes those notifications first
   (same as contractor deletion already did). Covered by a test.
2. **App crashed at import without Supabase secrets** — the Supabase
   client was created at module load, so local dev/tests and even
   `/health` needed storage credentials. Storage is now lazy
   (`get_supabase()`); only upload/download/delete need it, and they
   return a clean `503` when it is not configured.
3. **Upload/download masked real errors as 500/404** — `HTTPException`
   (e.g. the new 503) was swallowed by the generic handler. It is now
   re-raised.
4. **Debug `print()`s in reminder generation** logged document names and
   expiry dates to server logs; removed. Reminder commit is now guarded
   with rollback + 500.
5. **Mixed timezones** — reminders used Asia/Kolkata but dashboard stats,
   expiry status, and upload dates used the server date (UTC on Render),
   so "expiring soon" could disagree by a day. All business dates now use
   one `india_today()` helper.

## Backend hardening (`app/main.py`, `database.py`, `models.py`, `schemas.py`)

- **CORS:** `allow_methods`/`allow_headers` narrowed from `*` to what the
  frontend uses; a `*` or non-http(s) entry in `FRONTEND_ORIGINS` is
  ignored with a warning instead of opening the authenticated API to
  every website.
- **Security headers** on every API response: `X-Content-Type-Options:
  nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`,
  `Permissions-Policy`, and `Cache-Control: no-store` (except API docs).
- **`/health`** now checks database reachability (`SELECT 1`), returns
  `503` when the DB is down, and reports the app version — suitable as
  the Render health-check path.
- **Login timing:** unknown emails now verify against a dummy hash so
  response time doesn't reveal whether an email is registered; the
  in-memory attempt tracker prunes stale entries so it can't grow
  unbounded. (Still in-process: fine for one Render instance; use Redis
  or a proxy limiter if you scale out.)
- **Registration-status token** can be sent as the
  `X-Registration-Status-Token` header instead of `?token=` (query
  strings land in logs). The query form still works for the currently
  deployed frontend; the updated `pending.js` uses the header.
- **Bounded list endpoints:** contractors/documents/notifications accept
  `limit`/`offset` (defaults 200–1000, max 1000); search filters capped
  at 100 chars. Existing frontend calls are unaffected.
- **PDF upload:** password-protected PDFs and PDFs over 500 pages are
  rejected with a clear message (existing checks kept: extension, MIME,
  10 MB, `%PDF-` header, parseable, ≥1 page).
- **Download** sends `Content-Length` + `nosniff`.
- **Database:** PostgreSQL engine uses `pool_pre_ping` + `pool_recycle`
  so idle Supabase connections don't cause stale-connection errors.
- `datetime.utcnow` (deprecated) replaced; stored values unchanged.
- Login schema no longer enforces the 8-character password policy, so an
  older/shorter existing password can still attempt login (policy still
  enforced at registration and admin creation).

## Frontend (`frontend/`)

- **`js/config.js`** is now the single documented place for the API URL:
  localhost automatically uses `http://127.0.0.1:8000` for local testing;
  anywhere else uses the deployed Render API URL already in the repo.
  No URL override via query string (that would let a link point the app —
  and the user's token — at an attacker's server).
- **`js/pending.js`** sends the registration-status token in a header.
- **`js/auth.js`** login button shows "Waking up the server, please
  wait..." after 4 s, for Render free-tier cold starts.
- **`frontend/_headers`** (new): Netlify security headers
  (`nosniff`, frame denial, referrer/permissions policy). No CSP yet —
  `index.html` has an inline script; add CSP only after moving it to a
  file and testing, or it will break the dashboard.

## Docs / project files

- `Readme.md`: status updated to deployed (Netlify/Render/Supabase);
  new Deployment section with exact Netlify/Render settings and env var
  **names**; setup now documents the previously missing `SECRET_KEY`;
  test instructions added.
- `.env.example` (new): every required variable name, no values.
- `requirements-dev.txt` (new): runtime deps + `pytest` + `httpx`.
- `tests/test_api.py` (new): 8 focused tests (below).

## Files touched

Modified: `app/main.py`, `app/database.py`, `app/models.py`,
`app/schemas.py`, `frontend/js/config.js`, `frontend/js/pending.js`,
`frontend/js/auth.js`, `Readme.md`.
Added: `frontend/_headers`, `.env.example`, `requirements-dev.txt`,
`tests/test_api.py`, `IMPROVEMENTS.md`.
Everything else is byte-identical to the repo.

## Verification (local only)

- `python -m pytest tests/ -q` → **8 passed**. Tests use a throwaway
  SQLite DB, no Supabase config, and cover: health + security headers,
  CORS wildcard rejection, 401/403 auth, contractor cross-access denial,
  `/documents` scoping, login error indistinguishability,
  registration-status via header, non-PDF rejection, valid-PDF → clean
  503 without storage, and document deletion with notifications.
- `node --check` passes for every `frontend/js/*.js`.
- Booted with uvicorn against SQLite and curled `/health` → 200 with the
  new headers. (Test venv used current FastAPI 0.168.x; repo pins
  0.165.2 in `requirements.txt` — no APIs used here differ.)
- Not verified: anything against production Supabase/Render/Netlify, by
  design. The Supabase storage paths are unchanged except for lazy
  client creation.

## Risks / behavior changes to know before deploying

- If `FRONTEND_ORIGINS` on Render currently contains `*`, it will stop
  working — it must list the exact Netlify origin. **Check this first.**
- List endpoints now cap at 1000 rows by default; beyond that the
  frontend would need pagination UI.
- Encrypted or >500-page PDFs are now rejected.
- Business dates follow Asia/Kolkata everywhere (intended fix; may shift
  "expiring soon" by a day vs. the old UTC-based stats near midnight).

## Next steps — inputs needed from Satyabhama

1. **Live URLs:** the Netlify site URL (to confirm `FRONTEND_ORIGINS`
   and README) and confirmation that the Render URL in
   `frontend/js/config.js` is the current backend.
2. **Render env var names present:** confirm `DATABASE_URL`,
   `SECRET_KEY`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`,
   `FRONTEND_ORIGINS` are set (names only — never share the values),
   and whether `FRONTEND_ORIGINS` contains `*` or the Netlify origin.
3. **Netlify settings:** publish directory (expected `frontend`) and
   whether auto-deploy from GitHub is on.
4. **How to ship:** direct push to `main`, or a branch + pull request
   for review first? (Recommended: branch + PR, deploy backend first,
   then frontend — both orders are compatible because the old
   query-token form still works.)
5. **Test account approach:** a throwaway contractor account (and admin
   approval) to smoke-test register → approve → login → upload →
   download → delete on production after deploy, or test only locally?
6. Optional follow-ups if wanted: CSP after removing the inline script,
   pagination UI, email notifications, password reset flow (currently
   none — worth deciding how a contractor who forgets their password
   recovers access).

---

# Pass 2 — design, security, speed, bug fixes (2026-12-18)

Confirmed live URLs: frontend https://vendorvault-app.netlify.app ,
backend https://vendorvault-api.onrender.com . Priorities from
Satyabhama: better design/UI/UX, security, speed, bug fixes, **no new
features**, and the UI must show the problem VendorVault solves —
contractor documents scattered everywhere, approvals hard to track,
expiry dates missed. She will upload the zip herself. Still local
only: no GitHub work, no deploy, production untouched.

## Design / UI / UX

- **Auth pages (login, register, pending) redesigned** around the
  problem: a dark value panel — "Every contractor document, approval
  and expiry date — in one place" — with three proof points
  (documents in one vault, approvals you can track, expiry dates that
  warn you), beside the existing form. Stacks cleanly on mobile.
  Inline `<style>` blocks moved into `css/style.css`.
- **Pending page** now shows the 3-step journey (submitted → admin
  approves → upload/track) and explains it checks automatically.
  Bug fixed: the page was missing the `approval-status-message` /
  `approval-status-detail` element IDs its script writes to.
- **Admin dashboard hierarchy**: heading is now "What needs your
  attention?"; an attention banner (from the existing
  `/dashboard/stats` response — `expired_documents` was already
  returned but never displayed) states "N expired and M expiring
  within 30 days" with a link to Expiry Management, or a green
  all-clear. Expiring Soon card moved first and highlights when
  risk > 0. Recent lists show "Loading…" instead of a false
  empty state; stats failure now explains itself in the banner.
- **Contractor dashboard**: expiry-first stat order (Expiring,
  Expired, Valid, Total) and copy that says why it matters.
- **Page copy** on Contractors / Documents / Expiry / My Documents /
  My Profile now states the problem each page solves.
- **Design system polish** in one Pass-2 CSS layer: AA-contrast
  muted text, sticky sidebar/topbar, visible focus rings on all
  controls, 40–44px tap targets, sticky table headers, stronger
  status-badge contrast, guidance-style empty states, pulsing
  loading states, toasts that fit mobile, no horizontal overflow
  (notification panel, tables scroll internally).
- **Forms**: autocomplete attributes, input modes, maxlengths
  matching the API, helper text (phone format, password length),
  inline error banner with `role="alert"` + field highlight/focus
  instead of `alert()` on register; company name is now correctly
  optional in the register form (the API already allowed it) and is
  sent as `null` when blank. Login button reads "Sign in" with the
  existing cold-start hint.
- **Accessibility**: modals get `role="dialog"`/`aria-modal`/
  `aria-labelledby`, Tab focus trap, first-field focus; expiry modal
  names the document; delete/approve confirmations name the
  contractor/document; notification bell announces unread count,
  Escape closes the panel; `scope="col"` on table headers,
  decorative SVGs hidden from screen readers, search inputs labelled.

## Security

- **Content-Security-Policy** added in `frontend/_headers` (possible
  now that inline scripts/styles are gone; the dashboard's inline
  script moved into `app.js`): scripts/styles same-origin (+ Google
  Fonts), `connect-src` limited to the Render API, no framing,
  no objects. Existing nosniff/frame/referrer/permissions headers kept.
- **Session cleanup completed**: logout, role guards and 401/403
  handlers now also clear `registration_status_token` everywhere
  (previously a leftover token could auto-sign-in the next person
  opening the pending page in the same tab). Registering clears any
  existing session first.
- **Role guards** no longer destroy the other role's session: a
  contractor opening an admin page (or vice versa) is redirected to
  their own dashboard. Guards re-run on back/forward-cache restore,
  so Back after logout cannot show a cached protected page.
- **401/403 handling unified** across admin/contractor pages
  (403 = not approved / wrong role on this API).
- **Pending page stops polling** on terminal 401/404 and on
  rejection, and drops the status token.
- Error messages from the API are rendered through a `detailText()`
  helper, so FastAPI 422 arrays no longer show as `[object Object]`.
  XSS audit: all `innerHTML` interpolations were already escaped;
  no open redirects exist. JWTs remain in `sessionStorage`
  (tab-scoped); logout is client-side, tokens expire in 30 minutes.

## Speed

- Google Font loaded via `<link>` + preconnect (was a render-blocking
  CSS `@import`); preconnect to the Render API origin on every page.
- Netlify caching in `_headers`: HTML revalidates, CSS/JS cached
  1 day with stale-while-revalidate (filenames are not
  fingerprinted, so no immutable caching), SVG 30 days.
- Removed the unused `auth.js` request from the admin dashboard.
- Contractors page loads contractors + pending approvals in
  parallel (and after approval); documents upload modal caches the
  contractor dropdown per page load; contractor documents refresh
  after upload no longer refetches the profile; search inputs
  debounced (120 ms); mark-notification-read can't double-fire.
- Backend: gzip for JSON list responses (PDF downloads excluded).
- **Reminder generation** (`POST /notifications/generate-reminders`)
  no longer loads every document and queries per document/recipient:
  it filters to documents expiring within 30 days and preloads
  contractor users + existing notifications (3 queries total).
  Recipients are approved admins/contractors only. Reminders are
  now **catch-up**: a document expiring in 29 days still gets its
  30-day-stage reminder if generation was missed on the exact day,
  and changing a document's expiry date clears its old reminders
  so fresh ones can generate for the new date.
- **Index migration** `b7c4d9a21f03_add_query_indexes.py`:
  `documents(contractor_id, expiry_date)`, `documents(expiry_date)`,
  `documents(upload_date, id)`, `notifications(user_id, created_at)`,
  `notifications(document_id)`; matching `Index` declarations
  in `app/models.py`. Indexes only — no behaviour change.

### Backend audit fixes (security / correctness)

- **Registration-status token no longer mints access tokens.** It is
  a reusable 24-hour proof; returning fresh tokens made it a
  passwordless login link. It now returns only the status, and the
  pending page sends approved contractors to sign in normally.
- **Register rate limit:** max 5 registrations/hour/IP (public
  endpoint previously unlimited).
- **API docs off by default** (`/docs`, `/redoc`, `/openapi.json`
  return 404; set `ENABLE_API_DOCS=1` locally to re-enable).
  `/health` no longer reports the app version.
- **Validation 500s fixed:** non-string `company_name` crashed a
  validator (500 on a public endpoint) → now 422; emails capped at
  150 chars to match the DB column; unknown extra fields rejected
  (`extra="forbid"`); response schema no longer re-validates legacy
  rows (one bad old phone number could 500 a whole list);
  `create_admin` enforces the same 8–128 password rule as login.
- **422 responses no longer echo submitted input** (passwords were
  reflected); unhandled errors return JSON 500 with security
  headers instead of plain text without them.
- **Download existence oracle closed:** contractors probing other
  document IDs now get the same 404 as non-existent IDs; storage
  outages return 502 instead of a misleading 404.
- **Pagination:** `/documents`, `/documents/expiry-status`,
  contractor documents and pending contractors accept
  `limit`/`offset` and return `X-Total-Count`, so nothing is
  silently truncated/unreachable; stable tiebreaker ordering.
- **Search wildcards escaped** (`%`/`_` in contractor search are
  literal now); email lookups use the indexed
  `lower(trim(email))` expression everywhere.
- **Request-size cap** now applies to all routes (64 KB JSON,
  upload route unchanged), not only uploads.
- **No silent SQLite fallback:** without `DATABASE_URL` the app
  refuses to start unless `ALLOW_LOCAL_SQLITE=1` (local dev only),
  instead of running on an ephemeral file while reporting healthy.
- Notification timestamps now carry a UTC offset (were naive, shown
  5:30 off in India); upload can no longer delete the storage file
  for a document row that already committed; dead local-upload code
  removed.


## Bug fixes

- Pending page missing status element IDs (above).
- Contractor documents: profile and document loads now fail
  independently (`Promise.allSettled`); one failing no longer hides
  the other or blocks upload after a successful profile load.
- Admin document upload no longer rejects valid PDFs whose browser
  reports an empty MIME type (matches contractor upload).
- Expiry page had a duplicated, unclosed `section-header` div.
- Dashboard avatar initial no longer throws on a non-string name.
- Confirm dialogs can't stack; register wake-up hint added.

## Files touched (Pass 2)

Frontend: all 10 HTML pages, `css/style.css`, `_headers`, and JS:
`admin-session`, `app`, `auth`, `contractor-documents`,
`contractor-session`, `contractors`, `documents`, `expiry`,
`notifications`, `pending`, `register`, `toast`.
Backend: `app/main.py`, `app/models.py`, `app/schemas.py`,
`app/database.py`, `app/create_admin.py`, new migration
`b7c4d9a21f03`, `tests/test_api.py`, `Readme.md`, `.env.example`.

## Verification (local only)

- `python -m pytest tests/ -q` → **13 passed** (8 from Pass 1 plus
  gzip + total-count header, catch-up/idempotent reminders, status
  token not minting access tokens, wrong-type company name → 422,
  API docs disabled by default).
- `node --check` clean on all frontend JS; all pages served locally
  with HTTP 200; DOM check: every `getElementById` target exists,
  HTML tags balanced.
- Preview screenshots with sample data only are in
  `~/workspace/projects/vendorvault-preview/` (outside the zip).
- Not verified against production, by design. CSP/caching headers
  only take effect on Netlify; if anything looks unstyled after
  deploy, check the browser console for CSP messages first.

## Upload / deploy instructions for Satyabhama

You said you'll upload the zip yourself. Order matters a little:

1. **Render (backend) first.** In the Render dashboard for the
   `vendorvault-api` service, confirm the environment variable
   `FRONTEND_ORIGINS` is exactly
   `https://vendorvault-app.netlify.app` (no trailing slash, not `*`).
   Then deploy the updated backend code (`app/`, `requirements.txt`,
   `migrations/`, `alembic.ini`) the same way you deployed before
   (e.g. push/manual deploy from your repo, or upload). Start command
   stays `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
2. **Database indexes (once, optional but recommended):** run
   `alembic upgrade head` with `DATABASE_URL` pointing at Supabase
   from your own machine, or in a Render shell if your plan has one.
   It only creates five indexes; safe before or after step 1.
3. **Netlify (frontend).** Deploy the `frontend/` folder as the
   publish directory (drag-and-drop the folder, or your usual Git
   deploy). No build command. `_headers` must stay inside
   `frontend/` so Netlify picks up CSP + caching.
4. **Smoke test:** open https://vendorvault-app.netlify.app in a
   private/incognito window → you should land on the new login page;
   sign in as admin → dashboard banner + stats load; open Expiry
   Management; sign out; register a throwaway contractor → pending
   page shows the 3 steps; approve it as admin; sign in as that
   contractor → upload a small PDF, download it, check expiry badge.
   First request may take ~30–60 s while Render wakes up.
5. If the frontend loads but data doesn't, check in order:
   `FRONTEND_ORIGINS` value on Render, Render service is awake
   (open https://vendorvault-api.onrender.com/health), then browser
   console errors.

## Button alignment fix (2026-12-18, after preview review)

Satyabhama spotted displaced button labels in the previews (Sign in / Create Account
sitting at the bottom edge, Logout clipped in the sidebar). She was right about the
previews. Root cause was mostly the preview renderer (WeasyPrint treats `<button>`
as a replaced element and collapses its padding/flex layout), compounded by a real
CSS weakness: buttons inherited the body `line-height: 1.5` and `.auth-button`
relied on default button layout instead of explicit centering.

Fix in `frontend/css/style.css` (no feature/design change):
- All buttons get `line-height: 1.2`; button SVGs are `flex: none; display: block`;
  button label spans get `line-height: 1.2`.
- `.auth-button` is now `display: flex; align-items: center; justify-content: center`
  with `text-align: center`.
- `.primary-btn`, `.secondary-btn`, `.action-btn`, `.contractor-download-btn`,
  `.contractor-link-btn`, `.logout-btn`, confirm/modal/contractor/notification
  buttons, and link-buttons (`.attention-link`, `.login-link`) are explicit
  `inline-flex` centered; icon-only close/bell buttons are centered with
  `line-height: 1`.
- `.sidebar-logout` is `box-sizing: border-box; width/max-width: 100%` with
  `overflow: hidden`, non-shrinking icon, and ellipsis label, so icon + "Logout"
  always fit inside the 260px sidebar (225/205px at narrower widths, full-width
  on mobile); nav-link labels get the same protection.

Previews regenerated with real headless Chromium (sample data only, outside the zip).
Measured in Chromium: Sign in button 50px tall, label 16px from top / 17px from
bottom (centered); Logout button spans x=18–242px inside the 260px sidebar with
the label fully visible.

## Pass 3 — subtle professional UI, automatic in-app notifications (2026-12-18)

User decisions: UI must be professional/subtle and not look AI-made; keep
in-app notifications; no new features except automatic in-app
notifications (explicit exception) and a password-reset option later
(design pending — NOT implemented yet: admin-assisted vs email link);
portfolio/demo for now; deliver improved version first, deploy once
later (Netlify free credits); future delivery via GitHub branch, not
direct to main. Nothing pushed or deployed in this pass.

### UI (de-AI layer in frontend/css/style.css, overrides only)
- Removed visual AI traits: radial/linear gradients on auth pages and
  contractor welcome, glass value-list cards, backdrop blur topbar,
  glow shadows, hover-lift cards/buttons, oversized radii (14–20px),
  colourful stat icons (blue/purple/orange/green), pill badges.
- Now: flat white surfaces, 1px borders, 6–8px radii, no card shadows,
  muted navy (#2e4a7a) + slate palette, neutral slate stat icons,
  smaller type scale and heading weights, plain table headers.
- Auth pages are one bordered panel: flat dark sidebar panel with
  divider list (no glass cards) beside the form.
- Copy made plain and factual while still stating the problem solved
  ("Contractor documents, approvals and expiry dates, in one system";
  documents on record instead of scattered folders/inboxes; expiry
  tracking). "Welcome back" → "Sign in", dashboard headings → "Dashboard".
- Button-centering fix from Pass 2 retained.

### Notifications (kept, now automatic)
- Reminder generation extracted to `_generate_expiry_reminders()`
  (idempotent per recipient/document/stage, catch-up within 30 days).
- `GET /notifications` now generates due reminders before listing, so
  admin and contractor bells update automatically on dashboard load /
  panel open — no manual button press needed. Generation failure is
  logged and existing notifications still list.
- Generate Reminders button kept as a manual refresh; toast copy now
  says where reminders appear. No email, no scheduler.
- Bell panel: reloads fresh data when opened, retry button on load
  error, clearer empty state, mark-read failure restores the button,
  double-load guard.

### Counting fixes (existing functionality)
- Admin dashboard document counts now use the same scope as the
  contractor count: documents of pending/rejected registrations are
  excluded until approval.
- Both stats endpoints report `no_expiry_documents` (additive field)
  so total = expired + expiring soon + valid + no-expiry.

### Not done, deliberately
- Pagination UI: backend already caps lists (500/1000) with
  X-Total-Count and the frontend searches the loaded set client-side;
  a pager would break search unless search moves server-side. Skipped
  as ambiguous under "no new features"; revisit if lists grow.
- Password reset: approved in principle, design choice pending.
- Email warnings: not wanted for now.

### Verification
- `pytest tests/ -q` → 15 passed (new: automatic generation on
  notification load + idempotence; stats scope/no-expiry bucket).
- `node --check` clean on all frontend JS; all 10 pages serve 200.
- Previews (sample data, outside zip): login/admin/contractor/
  expiry+notifications `*-v3.png`. Rendered with WeasyPrint (headless
  Chrome unavailable in this environment), so SVG icons render filled
  and sidebar logout looks clipped in previews only — layout, colour
  and copy are accurate; button centering was verified in real
  Chromium in Pass 2 and the CSS is unchanged there.

## Pass 4 — change password in profile, no reset (2026-12-18)

User decision: DROP password reset — an admin setting a contractor's
password would know it and break account integrity. Instead, a signed-in
user changes their own password. Proper email-link reset only if a
company adopts VendorVault later. Local only; nothing pushed/deployed.

### Backend
- New `POST /me/change-password` (authenticated, own account only;
  works for contractor and admin — there is no admin profile page, so
  the UI is in the contractor profile).
- Verifies current password (Argon2 via existing `verify_password`),
  new password 8–128 characters (same rule as registration), rejects
  new == current, stores Argon2 hash via existing `hash_password`.
- Wrong current password → generic 400 (not 401, so the frontend
  session helper does not log the user out). Rate-limited like login:
  5 failed current-password attempts per IP+user → 429 for 15 minutes;
  cleared on success, along with any login lockout for the account.
- Extra fields rejected (`extra="forbid"`); submitted passwords are
  never echoed in 422/error bodies and never logged.

### Frontend (Pass 3 subtle style)
- Contractor profile gains a "Change Password" section: current / new /
  confirm fields with `autocomplete` hints, inline validation (length,
  same-as-current, confirm match), success toast + inline message,
  fields cleared on success, button disabled while submitting.
- Login page plain text: "Forgot password? Contact your
  administrator." No reset flow, no reset link.

### Verification
- `pytest tests/ -q` → 17 passed (new: unauthenticated 401, validation
  422 without password echo, wrong current 400, same-password 400,
  success then old password fails / new password signs in, rate limit
  429 after 5 failures).
- `node --check` clean on all frontend JS; all 10 pages serve 200.
- Preview (sample data, outside zip): `profile-password-v4.png`,
  rendered with WeasyPrint like the v3 previews (Chromium unavailable),
  so SVG icons render filled and the avatar initial is offset in the
  preview only — layout, colour and copy are accurate.

## Pass 5 (2026-12-18) — Icon/layout fix + faster first login

User screenshot showed black-patch icons, clipped Logout, flat/wide
Add Contractor button, centered recent lists with loading state, and
cramped bell/avatar (preview renderer ignored CSS-only SVG styling).

- All 49 inline SVGs (7 pages + contractor-dashboard.js) normalized
  to Lucide-style outline icons with inline attributes:
  width/height 20, fill="none", stroke="currentColor",
  stroke-width="1.8", round caps/joins. Duplicate aria-hidden removed.
- Global CSS safeguard `svg{fill:none;stroke:currentColor;...}` plus
  context colours: sidebar icons light slate on dark, stat icons
  muted navy/slate outline, bell slate, primary-button icon white.
- Logout fully visible in sidebar (desktop + mobile); Add Contractor
  normal 40px height, auto width, centered; recent contractors/
  documents left-aligned rows (name left, badge right), loading state
  replaced by data; topbar bell badge + Administrator block unclipped.
- Previews re-rendered in real Chromium (Playwright headless shell,
  local mock API, sample data) and visually inspected:
  admin-icons-v5, login-icons-v5, contractor-icons-v5,
  profile-password-v5. No black patches or clipping.
- Faster first login: new `GET /wake` (no database) and
  `frontend/js/wake.js` silently ping it on login/register page load
  so a sleeping Render free instance wakes while the user types.
  Preconnect kept. If sign-in takes >3s the button shows
  "Server is waking up, first sign-in may take a few seconds".
  Note: Render free-plan sleep cannot be fully removed without a
  paid plan; this only hides most of the wait.
- Admin access email unchanged: no seed/create_admin/email changes;
  admin account in the database untouched.
- Verification: 18 pytest tests passed (incl. new /wake test),
  node --check clean on all frontend JS.

## Pass 6 (2026-12-18) — Slideable sidebar

User request: hamburger (three lines) opens/closes the sidebar.

- Hamburger outline-SVG button at the top-left of the topbar on all
  7 sidebar pages (admin + contractor), with aria-label,
  aria-expanded and aria-controls; keyboard accessible.
- Desktop (>900px): click collapses the sidebar to a 72px icon
  rail (icons only, title tooltips, Logout icon visible), click
  again expands to full labels. Smooth subtle transition, content
  area adjusts. Collapsed state remembered in localStorage
  (`vendorvault_sidebar_collapsed`), applied before first paint.
- Mobile/tablet (<=900px): sidebar hidden off-canvas by default;
  hamburger slides it in as a drawer with overlay; closes on
  overlay click, nav-link click, or Escape (focus returns to the
  hamburger). Body scroll locked while the drawer is open.
- `prefers-reduced-motion` disables the slide transition.
  New shared `frontend/js/sidebar.js`; subtle Pass 3 style kept.
- Verified in real Chromium (Playwright headless shell, mock API,
  sample data): admin open 260px, collapsed 72px with Logout
  visible and state stored, re-expand works; mobile drawer opens
  with overlay and Escape closes it; contractor dashboard toggle
  present. Screenshots: admin-sidebar-open-v6,
  admin-sidebar-collapsed-v6, admin-sidebar-mobile-v6,
  contractor-sidebar-v6 (outside zip).
- No GitHub push or deploy in this pass. Branch
  `improve/subtle-ui-v5` exists but is empty (push approval was
  declined earlier); not retried.
