# Validation - November 29, 2026

The implementation was built and checked locally. No external deployment was performed.

- Catalog: complete, non-truncated GitHub tree at `e1b69da564c5721a1baffade073ebad43c7a2403`; 225 project README files retrieved without download errors; 216 catalog entries including course examples and standalone scripts. Six entries have missing or empty README content. Two index links point to external repositories and are recorded separately in `data/catalog/import-report.json`.
- API integration: all four test groups pass, including requests to every catalog API detail route and HTML detail URL, all category counts, search, combined filters, pagination, input validation, password hashing, JWT invalidation, duplicate registration, saved-app idempotency, account isolation, progress, all 12 preferences, and origin validation behind HTTPS proxies.
- Browser: Chromium passes registration, search, Ctrl K, filtering, list view, comparison, saving, detail guides, completion tracking, all themes, persisted preferences, logout, and mobile navigation. No JavaScript page errors. Layouts checked at 1586, 1024, 768, 390, and 320 pixels with no page-wide horizontal overflow.
- Containers: a Docker build from an initially uncached Python base image succeeded. An isolated Compose instance on port 8001 started successfully. A real container restart preserved the user, password hash, saved app, progress, theme, and existing JWT session. The disposable test account was removed afterward.
- PDF: `output/pdf/egudie.pdf` contains six pages. All pages were rendered to PNG and visually reviewed. Page numbering and extracted text were checked. The guide includes actual desktop and mobile screenshots.
- Knowledge graph: `graphify update .` regenerated the project graph without LLM calls.

The tests verify the directory application, not the runtime behavior of the upstream AI projects. Setup blocks are source excerpts; source applications were not executed. Difficulty, learning sequences, and SaaS prompts are editorial suggestions. Render configuration is supplied; deployment to Render has not been tested. The upstream Starlette test client emits a deprecation warning about its httpx adapter; tests pass.
