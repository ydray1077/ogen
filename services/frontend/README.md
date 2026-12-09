# frontend

Next.js web app for Ogen (Hebrew, RTL). It calls records **only from the server**; the browser never talks to a service.

```bash
cp .env.example .env.local   # then edit
npm ci
npm run dev                  # http://localhost:3000
```

Settings: `RECORDS_URL`, `RECORDS_SERVICE_TOKEN`, `SESSION_SECRET` (≥ 32 chars), `COOKIE_SECURE`. The server refuses to start when one is missing.

Session: an HMAC-signed httpOnly cookie holding only the staff id and expiry (8 h). Permissions are read from records on every page.

Demo logins (fictitious): `counselor@ogen.demo`, `principal@ogen.demo`, `vice@ogen.demo`, `coordinator@ogen.demo`, `admin@ogen.demo`, password `demo1234`.
