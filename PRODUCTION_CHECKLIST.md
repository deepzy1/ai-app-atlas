# Production acceptance checklist

Local evidence is in `PHASE2_4.md`. Leave external checks open until actually performed.
Do not mark the milestone complete using configuration inspection alone.

## Local implementation and testing

- [x] Audit backend/frontend entry points, models, routes, auth, admin and dependencies.
- [x] Re-run existing API and browser suites with disposable data.
- [x] Exercise catalog/search/filter/save/compare/roadmaps/enquiries/CRM/privacy.
- [x] Production settings require HTTPS origin, explicit signing secret and host allowlist.
- [x] Secure HTTP-only cookies, same-origin checks, input bounds and admin ownership checks.
- [x] Reject oversized input; redact validation input from error responses.
- [x] Single-worker rate limits, synchronized authentication limiter and edge limits prepared.
- [x] Production API documentation disabled; private responses use no-store.
- [x] Private route-template logs and bounded container logs configured.
- [x] Runtime requirements reviewed against published vulnerability advisories.
- [x] External volume required; safe initialization/migration retained.
- [x] Backup/restore utility validates WAL snapshots, integrity and foreign keys.
- [x] Production image uses non-root execution, read-only root and dropped capabilities.
- [x] Nginx templates, certificate renewal hook and daily backup timer prepared.

## Oracle and public production — pending user access

- [ ] Existing tenancy/home region and all current resource usage reviewed.
- [ ] A1 CPU/RAM/storage quotas and **remaining Always Free allowance** confirmed.
- [ ] Shape, Ubuntu image and all options explicitly Always Free eligible; no paid choices.
- [ ] VM provisioned/reused; actual allocation and instance OCID recorded.
- [ ] SSH access and host/OCI firewall verified; application port private.
- [ ] Current database and signing secret migrated; source records preserved.
- [ ] Production starts on ARM64 with full `no-new-privileges` configuration.
- [ ] DNS hostname chosen and resolving externally; no stale AAAA record.
- [ ] Nginx config passes `nginx -t`; real public certificate issued.
- [ ] HTTP redirects to HTTPS; certificate chain and hostname validate without bypass.
- [ ] `certbot renew --dry-run --run-deploy-hooks` passes; timer enabled.
- [ ] Public homepage, all important pages, catalog and health APIs work externally.
- [ ] Customer registration/save/build plan/enquiry and developer CRM workflows pass publicly.
- [ ] Guest/user/admin and cross-owner authorization checked against deployed endpoints.
- [ ] Data and sessions survive container restart and container recreation.
- [ ] VM reboot preserves service start, volume records and public HTTPS.
- [ ] Backup timer executes; snapshot copied to independent encrypted storage.
- [ ] Restore drill passes on VM and restored workflow/data counts verified.
- [ ] Logs accessible to admins; container/Nginx rotation and disk space verified.
- [ ] Optional real SMTP delivery checked if enabled (otherwise explicitly disabled).
- [ ] Final Console resource/billing review confirms no unintended paid resources.
- [ ] Public URL, certificate, actual allocation and remaining limits recorded in report.

The local Docker snap runtime rejects `no-new-privileges` before executing Python.
QA may use `--snap-compat` to omit only that option for local tests; production retains
it. Oracle's full runtime, ARM64 image build, reboot and public certificate need live
verification. Local test TLS cannot satisfy the public HTTPS acceptance criterion.
