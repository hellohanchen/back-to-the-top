# Back to the Top

NBA Top Shot daily on-chain analytics. Public source: https://github.com/hellohanchen/back-to-the-top. Dashboard: https://hellohanchen.github.io/back-to-the-top/. A local cron collects and enriches public blockchain data; GitHub Actions publishes the validated snapshot to all three public mirrors.

## Develop

Requires Node 22+ and Python 3.12+. `npm ci --ignore-scripts`, `npm test`, `npm run build`, then `npm run preview` (port 4173). `npm run build:site` additionally bundles a Cloudflare Worker for Sites hosting. No API keys are needed to read Flow.

## Data

```sh
python3 collector/scan.py --latest-first
python3 collector/scan.py --start 2026-10-01 --end 2026-10-03
python3 collector/scan.py --start 2026-11-13 --end 2026-11-13 --refresh
```

Coverage begins **2026-10-01**. Every date is fixed EST, **05:00 UTC to 05:00 UTC**, including October. Current days are excluded. Each sealed-block query range contains at most 250 blocks. Cached successful API responses are reused on local retry; `.cache` is never committed. Days are written atomically only after all event and enrichment requests succeed. Any failure exits nonzero and leaves the last published day intact. Pending dates remain missing, not zero.

The dashboard shows daily observations with a default seven-day window. The header range and in-chart zoom sliders synchronize all six charts. Sales volume and activity share the first row; four Moment metrics fill the next two rows. Stacked volume bars show daily totals; line points show values. No period aggregates are displayed. The monthly calendar shows the highest USD Moment sale across listing, offer and legacy channels, with official media and a link to the exact on-chain NFT. Ties use the first event in deterministic timestamp/transaction/index order. `collector/backfill_top_sales.py` rebuilds historical identities entirely from the existing Flow cache and verifies each against the published daily high. `public/data/top-sales.json` preserves historical identity enrichment when an older activity backfill replaces day files; fresh daily collection writes `highestSale` directly. ListingCompleted/OfferCompleted require purchased=true and exact NFT contract types. Legacy TopShotMarketV3 sales remain in the raw data and participation calculation but are excluded from the displayed offer/listing sales channels. Primary pack drops are excluded. USD value is DapperUtilityCoin only. Offers often report a generic capability rather than the underlying payment vault: the collector resolves it using amount-matched, non-null-source fungible withdrawals preceding that specific offer completion, excluding later gas fees. Ambiguous/other-currency sales are excluded and counted in quality fields.

Deduplication uses transaction ID + event index, preserving legitimate repeated sales of one NFT. Buyers/sellers are matched by transaction and NFT type/ID; listing withdrawals precede completion and buyer deposits follow it. Offer participants are explicit in the event. Address counts are not people. Combined asset counts use daily set unions. Four system addresses are excluded (see `collector/scan.py`). Lock/unlock counts are event counts, not current locked supply. A unique transaction authorizer is counted as a **signer**, not asserted to be an NFT owner; ambiguous authorizers remain unattributed.

Daily JSON exposes `quality` counters for excluded currencies, unresolved lock events and sales without both matched addresses. Check these alongside reconciliation totals. Known reference: 2026-11-13 Moments = 3,413 sales / $30,419.59; the prior analyst's rounded amount was $30,420.

## Daily updates

The existing local five-minute cron runs an installed copy of `scripts/local-market.py` in its dedicated state directory. Its `checkout/` is an isolated clone, never the development checkout. It collects missing completed days after **05:00 UTC / 00:00 fixed EST**, enriches using persistent `.cache/flow` and `.cache/market-share`, resolves calendar names, validates the snapshot offline, then commits only `public/data` and pushes. Network failures leave caches available for retry after a 15-minute cooldown. The machine must be awake and online. Dates use fixed UTC−5, not daylight saving time.

`.github/workflows/daily.yml` runs on data pushes or manual dispatch and only validates and publishes committed data. There is no cloud collection schedule or Top Shot metadata request. Publication failures are retried without collecting again. The local job records completion only after all three public snapshots exactly match. A failed push retains the local commit and rebases it onto remote main before retrying; a data merge conflict stops safely for manual review. Interrupted uncommitted data in the isolated checkout is discarded on retry, while successful API caches persist.

Install by cloning this repository as `checkout/` under a dedicated cron directory, configuring its Git author and existing GitHub login, and copying `scripts/local-market.py` as `trigger.py` alongside it. Seed its ignored caches from an existing local collection if available. Keep the existing five-minute cron entry; do not add another scheduler. The installed trigger is updated explicitly when its source changes.

Repository secrets: `DATA_WRITE_KEY` (narrow data-ingestion key), `SITES_SERVICE_TOKEN` (Sites private-service authorization). The same ingestion key is a secret runtime variable in Sites. Neither belongs in source, frontend bundles or logs. Both the website and source repository are public. Data writes also require the application key even if audience changes later.

The Worker serves versioned bundled assets and the latest R2 `daily.json`. Update credentials are accepted only on `/api/data`; writes validate schema, reject stale snapshots and cannot remove completed dates. The publisher reads back and compares the whole snapshot after each write. Source deployments use the Sites packaging workflow; daily updates do not redeploy the app.

## Provenance

Derived from Flow public Access API and an analyst handoff in Han's Huddo. The handoff's two daily CSV files were empty; all published dates are independently re-collected. Original scanner concepts were reviewed and rewritten for safe retries, fixed time boundaries, currency verification and NFT-level participant matching.

Activity coverage v2 monitors the exact event map exposed in `daily.json.activityCoverage`, including cancelled listings, offer cancellation, legacy listing changes, transfers/gifts, locks, burns and pack open/reveal requests. It counts explicitly attributable addresses and unambiguous transaction signers. This is observed activity, not a guarantee of every possible contract interaction; calls without monitored events, collection setup and administrative operations are excluded. Multi-authorizer fallback events remain unattributed and are reported in `quality.unresolvedActivityEvents`. Channel price statistics are computed from individual sales, never averages of daily medians.


## GitHub Pages

`.github/workflows/pages.yml` builds the static `dist/` site and deploys it with GitHub Pages Actions. It runs on main source pushes, manual dispatch, and as a reusable job after the daily collector commits fresh data. It checks out the updated main branch, so automated data commits are published even though GitHub does not trigger another workflow from a `GITHUB_TOKEN` push. Relative asset and data URLs support both the repository subpath and the Sites root. Pages has no credentials or write endpoint. Deployment verifies the complete live JSON snapshot against the build. Enable Pages with the GitHub Actions publishing source in repository settings.

## Daily market share

The fourth and fifth charts split each day's **Moment USD revenue** by Set and player (offers, listings and legacy sales; Packs excluded). A continuous 100% stacked area chart shows each day’s five largest categories plus Others. Each named Set/player keeps its own series across days; categories outside that day’s top five join Others. The scrollable legend contains the union of daily leaders in the selected range. Hover shows actual names and revenue. Expand All sets / All players and select a day to see every category, amount and share. Zero-sales or pending days are gaps, not fabricated 100% totals.

Run `python3 -m collector.market_share` after collecting. It replays the three sale event types from the same Flow cache, checks each channel's count and amount against the existing day, then enriches identities using the official Top Shot site's public Atlas NFT service. Burned/minted identities can be recovered from Flow events and the TopShot contract's Play/Set getters. Metadata is current at enrichment time; unavailable metadata remains Unattributed in the denominator and quality counts. Sets use IDs (series are kept separate); player-directory names and verified aliases normalize names such as Steph/Stephen Curry and diacritics. Historical names without a current player match remain as recorded.

The local collector runs this enrichment before committing/publishing and keeps public metadata in its persistent cache. Failed requests or reconciliation failures stop publication; no credentials are required for metadata reads. `daily.json.marketShareCoverage` records coverage and provenance. The Sites ingestion limit is 20 MB to accommodate the full category history; grouping sums are validated on writes.

Challenge retains its separate existing refresh workflow and local trigger. The Market change does not alter Challenge scheduling.

Public metadata snapshots in `collector/metadata/` seed a clean local cache without credentials. Atlas requests from GitHub-hosted runners have returned HTTP 403, so all metadata reads now happen locally. Checked-in snapshots and persistent local caches retain successful batches, player aliases, series names, Moment-to-play/set identities and play/set metadata. Only missing metadata requires new queries. Transport or reconciliation failures stop publication; unavailable metadata stays Unattributed in the denominator. Deployment secrets remain exclusively in GitHub Actions.

### Challenge cards

Upcoming slots show compact single-line matchups and start times in fixed EST (UTC−5). Once a slot starts,
Leaderboard and Games buttons switch between player statistics and all game scores;
the choice is retained during automatic refreshes. Finished slots auto-confirm the
statistical leaders (including ties) 24 hours after their last game ends. Completion
uses NBA start time plus reported duration, falling back to the first observed Final
when duration is unavailable. Explicit official player lists take priority; automatic
confirmation is labeled separately and does not verify Moment eligibility.

### Fastbreak lineups

`python3 -m collector.fastbreak` fetches the official public GameEngine SearchRuns and SearchContests endpoints, paginates the complete schedule, and includes only NBA Classic. The existing daily local settlement runner invokes it before validation/publication. `public/data/fastbreak.json` retains source, fetch time, contest IDs, status, and date basis; dataset rebuilds join it into each day. Contests use the observed totalEntries by New York contest lock date, through yesterday only. OPEN and other unsettled contests retain their observed counts with status pending; these are provisional and refreshed by subsequent daily collections. Only settled contests are marked final. A confirmed off day has a null lineup count. The chart omits its point and connects the surrounding observed counts when available; actual zero-entry contests still plot zero. Failed or incomplete requests abort before replacing the saved snapshot and cause the existing daily runner to retry. These off-chain lineup counts are not unique accounts and are never included in the on-chain active-address union. Pro, WNBA and Historic are excluded.

Publication retries verify the already committed daily snapshot without refreshing Fastbreak or rewriting data. A successful data push waits for its push-triggered workflow; it never immediately dispatches a duplicate run. GitHub Pages retries one failed deployment after a 30-second backoff, then keeps any second failure visible.

## Active address cohorts

`python3 -m collector.cohorts` creates resumable daily address journals in `public/data/activity/` from the same monitored events and attribution rules as daily active addresses. Each address retains its first and last event timestamp that day. Journal counts must equal the published active-address union before publication. The normal collector writes these journals for new days; the existing local runner then rebuilds `cohorts.json` and joins results into `daily.json`.

New means first-ever monitored activity, not first marketplace purchase. Returning means the first activity that day occurs strictly more than 180 × 24 hours after the previous activity, with up to seven missing intervening EST dates tolerated at the operator’s request; those addresses are recorded separately as estimated returns. Classification happens once per address per EST day, before updating its last activity. A recent prior observation proves recent activity even if earlier history is incomplete. More than seven missing intervening dates leaves returning status unknown. The seven-day allowance applies only between two observed activities; it does not establish lifetime newness. Gifts and passive receipts count; addresses are not unique people.

**History is incomplete.** Current journals begin 2026-10-01 and do not establish lifetime newness. An address with no earlier observation is Unknown, never New. Exact new/returning totals are null while any active address remains unclassified. Confirmed category counts and unknown counts still reconcile to daily activity. The chart leaves null totals blank and the table explicitly says Unknown. An observed zero remains zero.

The existing public Flow REST node returned 404 for probe heights 7,601,063 and 100,000,000 on 2026-12-12 UTC, while height 150,000,000 was readable. The historical mainnet26 hostname listed in that metadata also failed DNS resolution during the probe. Full lifetime classification still requires historical spork endpoints or a verified historical index, plus an audit of earlier contract/event versions. See [Flow spork metadata](https://github.com/onflow/flow/blob/master/sporks.json). The Flow-listed [FindLabs historical API](https://findonflow.github.io/findlabs-api/) was also probed; its documented api.findlabs.io endpoint failed TLS hostname verification, so it was not used. The current implementation does not claim all-history completeness or automatically enable it. The `classify` primitive supports complete-history inputs for testing, but production replay deliberately sets lifetime completeness to false until that archive audit exists.

Daily journals are replayed in date order; results are deterministic and independent of extraction order or a mutable previous-run checkpoint. Cached Flow responses and completed journals survive interrupted backfills. Failed extraction leaves the previous published cohort snapshot intact. No new scheduler is installed.
