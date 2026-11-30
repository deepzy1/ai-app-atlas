# Environment variables

Local development reads the process environment; Python does not automatically
load `.env`. Development Compose reads `.env` for substitution. Production commands
use the ignored `.env.production` file through `scripts/production.sh`.
Keep secret files mode 600. Never paste `compose config` output containing values;
use `config --quiet`. Preserve the signing secret when moving existing data.

- `APP_ENV`: `development` by default; production Compose forces `production`.
  Production hides `/docs`, `/redoc`, `/openapi.json` and validates configuration.
- `PUBLIC_ORIGIN`: production requires an HTTPS origin such as
  `https://atlas.example.com`, without path/query/userinfo. It is the exact allowed
  browser mutation origin; no wildcard or third-party CORS access is enabled.
- `ALLOWED_HOSTS`: comma-separated hostnames, no schemes or ports. Required in
  production; include the public hostname and `127.0.0.1` for container health checks.
  Production rejects wildcard hosts. Optional in development.
- `JWT_SECRET`: at least 32 characters, required explicitly in production. New
  installations should use 48 random bytes or more. Development can persist a
  fallback in `data/.jwt_secret`; that file is excluded from Git and Docker builds.
  Rotating the secret invalidates existing sessions; keep the current one on migration.
- `COOKIE_SECURE`: development default `false`; production Compose forces `true`.
  Session cookies are HTTP-only, SameSite=Lax, last seven days, and are revoked by
  token version on logout or CLI role changes. Public production requires HTTPS.
- `DATABASE_URL`: direct Python default `sqlite:///.../data/atlas.db`; both Compose
  files force `sqlite:////var/data/atlas.db`. Production requires an absolute
  file-backed SQLite URL. The Docker volume is the persistence boundary.
- `PORT`: direct Docker/development container port, default `8000`. Production
  uses internal port 8000; it does not use this variable to change the listener.
- `ATLAS_HTTP_PORT`: production host loopback port, default `8008`; match the Nginx
  render command. Do not expose it in OCI rules or bind it to all interfaces.
- `ATLAS_VOLUME`: required external Docker volume name. An absent/missing volume
  fails startup instead of silently selecting a different database.
- `ATLAS_IMAGE`: optional production image tag, default `ai-app-atlas:production`.

Optional SMTP notifications are disabled when `SMTP_HOST`, `SMTP_FROM` or
`DEVELOPER_EMAIL` is empty. Database commits precede background notification;
delivery failure never discards an enquiry. Do not enable SMTP during disposable QA.

- `SMTP_HOST`: provider SMTP hostname.
- `SMTP_PORT`: Compose default `587`; use `465` with implicit TLS.
- `SMTP_SSL`: `false` means required STARTTLS; `true` means implicit TLS.
- `SMTP_USERNAME`, `SMTP_PASSWORD`: optional provider credentials; never commit.
- `SMTP_FROM`: verified sender address.
- `DEVELOPER_EMAIL`: private developer notification recipient.
- `SMTP_CLIENT_CONFIRMATION`: `false` default; `true` also sends an acknowledgement
  to the customer. This sends real email when SMTP is configured.

There are no LLM API keys or external recommendation APIs. Recommendations and
plans are generated locally from catalog metadata. Nginx domain/port values are
rendered explicitly rather than sourced from a shell environment file. Avoid
shell-sourcing `.env.production`; Compose owns its parsing.
