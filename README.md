# Mataba — Lawyer Directory continuation and cached results

This is an actual replacement-source bundle, not a migration script or HTML mock-up. Copy the included files over the same paths in the existing Mataba project; retain the other existing project files, including `agents.py`, `utils.py`, `residential_tenancy_data.py`, legal reference markdown, and environment variables. No GitHub changes were made.

## Fixes

- **Default province: Ontario.** The initial rendered page uses ON, ignoring stale province cookies and old localStorage values. A deliberate user selection is remembered for the current tab session across Audit, Q&A, and Lawyer Directory. The shared legal-area and display preferences are unchanged.
- **Lawyer Directory:** the result is a list of individual lawyers, with name, firm, city when available, selected legal area, and an optional individual biography link. There is no regulator-directory button or redirect in place of profiles. The two existing legal areas drive the filter, and the directory updates when either selector changes. Name/firm/city search is performed on returned results.
- **Live retrieval:** the directory fetches public law-firm listing pages and individual biographies, filters for evidence of the selected legal area and province, and renders qualifying individuals. Explicitly labeled lawyer sections and individual listing cards can supply results before individual biographies load. Other listings require supporting profile evidence. There are no seeded lawyer names, placeholder profiles, or six-person cap. Public sources are not exhaustive and do not establish current practising status or which clients a lawyer accepts. Some housing practices represent landlords only.
- **Performance:** the public API has a 3.35-second lookup budget; the browser request has a 4.6-second timeout. A cache hit bypasses the crawl. In-process cache keys are specific to province and legal area; the browser and CDN may reuse successful results. When a recent valid result is available, failed refreshes retain it instead of swapping in an empty directory. A genuine failure is reported as such, with the **Get more results** action available while the crawl is incomplete.

## Get more results

- Removed the requested public-biographies disclaimer from the directory in both languages.
- Replaced the retry button with **Get more results**. GET `/api/lawyers` remains a cache-first query. POST `/api/lawyers/more` continues discovery using opaque, source-specific progress markers, skips already checked profile pages, merges fresh and cached matches, and deduplicates by name and firm.
- The UI keeps existing profile cards visible, adds newly returned records, updates the count, and hides the button when the configured sources are exhausted. If no additional profiles are available yet, the UI reports that without losing previously displayed records.
- Province, legal area and language identify the browser-session cache; the server cache is separated by province and legal area. A repeat of the same selection within the browser cache lifetime (five minutes) reuses the expanded list. The server/CDN cache may also serve previously fetched data. Client progress hints are never persisted as verified server progress.
- A later search can find more results only if qualifying profiles remain among the configured live sources.

## Durable shared cache and scheduled refresh

No Gemini API key is needed to render the application or retrieve lawyer profiles. A fresh Vercel instance without cached data depends on upstream availability. To make populated results consistently fast across cold starts, configure the following optional production environment variables for a shared Redis REST cache (Upstash):

- `UPSTASH_REDIS_REST_URL`
- `UPSTASH_REDIS_REST_TOKEN`
- `CRON_SECRET` — secret used to authenticate the scheduled refresh endpoint.

The included `vercel.json` schedules daily refreshes staggered by province, covering both domains. Scheduled refreshes have a longer source-retrieval budget outside the interactive path. Ensure the deployment plan supports the configured cron schedule. With no shared cache, the app still renders and performs bounded live lookups with temporary in-process/browser/CDN cache, but scheduled refresh intentionally returns 503. Initial shared cache population takes place during successful queries or the first scheduled refresh; results are not pre-seeded.

A 3.35-second lookup budget is not a guaranteed end-to-end production latency or a guarantee that an uncached source will respond with profiles. Third-party availability, server startup, and network conditions affect delivery; verify actual response times and populated results on Vercel. Do not substitute fabricated results or the regulator link when sources fail.

## Test results

Fourteen included automated regression tests passed using synthetic test-only HTML and mock network responses: default Ontario and legacy cookie handling, navigation and API rendering without Gemini, both legal areas, nine results (no fixed cap), quick listing extraction, exclusion of paralegals, caching and isolation by filter, cache retention and bounded lookup, refresh authorization, continuation skipping already checked pages, appended results and deduplication, expanded-cache reuse, and request validation. A simulated slow upstream returned in about 3.10 seconds. Rendered inline JavaScript also passed Node syntax checking. A controlled JavaScript DOM simulation passed the continuation, append, deduplication, button exhaustion and same-query cache reuse checks. The sandbox could not launch Chromium or access the live origin servers directly, so no live Vercel end-to-end measurement is claimed.

The bundle preserves the current app's navy/gold design and landing-page navigation correction.
