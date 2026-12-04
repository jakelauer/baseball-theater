# Baseball Theater v3 — Architecture

**Status:** Drafting (goals G1–G5 + data topology; **Cloudflare Workers + Neon Postgres + Logto accepted** 2026-10-18 — ADR-017, superseding Firebase / ADR-005; **web client: SPA + PWA, state, code quality, budgets, account settings** accepted 2026-10-19 — ADR-023–027)  
**Depends on:** [INTENT.md](./INTENT.md) (pillars), [ORIGIN.md](./ORIGIN.md#goals-accepted) (origin goals G1–G5), [FEATURES.md](./FEATURES.md)  
**Visual / UX:** [VISUAL-DESIGN.md](./VISUAL-DESIGN.md) (theme, layout, interaction — not stack)  
**v2 reference (anti-patterns / lessons only):** [`../v2/ARCHITECTURE.md`](../v2/ARCHITECTURE.md)

This document defines **how v3 is built**. It shares **no assumed continuity** with the v2 monorepo, CRA SPA, Express proxy, Elastic Beanstalk zip, Dynamo/ES layout, or `baseball-theater-engine` package. Anything reused is a conscious choice recorded here.

Do not fill unrelated stack choices until FEATURES has at least a north star and MVP sketch—or call out assumptions explicitly as provisional.

---

## Architecture principles

_Edit as we agree._

1. **Greenfield** — optimize for the v3 product, not for migrating v2 code.
2. **Server-owned schedule & game data** — clients read Baseball Theater’s copy; MLB is an upstream the backend pulls on a policy (see §1 / ADR-002).
3. **Serverless-oriented cost shape** — leave always-on Elastic Beanstalk economics; prefer pay-for-use / event-driven compute aligned with game windows and traffic (Intent G1 / ADR-005).
4. **Enrichment & AI are first-class pipelines** — not afterthoughts bolted onto a proxy (Intent G2, G4).
5. **Auth ≠ payments** — BT identity separate from Patreon; Patreon remains the funding channel (Intent G3 / ADR-004).
6. **Entitlements enforced where it matters** — server (or edge) authority for paid capabilities; UI gating alone is insufficient.
7. **Secrets and config stay out of the repo** — and out of world-readable deploy artifacts.
8. **Clear boundaries** — UI, domain/API, ingestion/cache, enrichment/AI, identity/billing as separable concerns.
9. **Observable by default** — logs, errors, cost, and key product metrics from the start.
10. **Ship in slices** — architecture should allow MVP without building every future theme.
11. **Ports, not platforms** — Cloudflare, Postgres, and Logto sit behind interfaces at persistence, auth, live delivery, and secrets (ADR-012); domain logic stays portable TypeScript.
12. **Local dev without the cloud** — default workflow runs on the local Workers runtime + fixtures + Postgres in Docker; no Cloudflare, Neon, Logto, Patreon, or MLB account required to hack (ADR-013).
13. **Quality gates are automatic** — tests, coverage floors, and lint are enforced on commit and merge; builds fail on lint (ADR-013).

---

## 1. Foundational data topology (accepted direction)

**Reject v2’s pattern:** user browser → BT `/api/proxy` → MLB (N users amplify shared egress).

**Adopt:** the backend is the system of record *for the product* for **schedule** and **game details**. Clients connect to Baseball Theater’s data (API, push, or equivalent)—not to MLB JSON via a per-user relay.

### Two modes

| Mode | When | Behavior |
|------|------|----------|
| **Active cadence** | From a configurable lead time **before** scheduled start, through the game, until a configurable trail time **after** official end | Backend **proactively** checks MLB (or derived sources) on an interval / schedule and updates BT-owned game/schedule state |
| **Cache / on-demand** | Outside that window | Stored BT data is served as a **cache**. A **user request may trigger a refresh** from MLB if data is missing or stale per policy—without turning every page view into an open proxy fan-out |

Exact lead/trail durations, poll intervals, and staleness rules are **TBD parameters**, not product unknowns: the *shape* is decided.

### Scope of this decision (for now)

| In scope (server-driven as above) | Still open / later |
|-----------------------------------|--------------------|
| Schedule (scoreboard / day’s games) | Highlight search, media catalogs, Fastball-style search |
| Game details (live feed projection, box, plays, status, etc. as we model them) | Whether video *discovery* metadata follows the same cadence |
| Client UX for those surfaces reads **BT data** | Whether clients ever talk to MLB directly for anything |

Video **file** URLs may still be played from MLB/CDN hosts; that is delivery of media bytes, not the v2 Stats-API proxy pattern.

### Why this shape

- **Bounded MLB egress** — active polling scales with *game windows*, not with concurrent viewers
- **Coalescing** — one backend refresh serves everyone watching that game/day
- **Room for product logic** — BT can normalize, enrich, and notify on top of owned state
- **Clearer trust boundary** — no open URL proxy required for core game UX

### Implications (to design next)

- Need a **store** for schedule + game snapshots (and likely freshness metadata: `fetchedAt`, `windowMode`, etc.)
- Need a **scheduler / worker** that knows which games are in-window and what to pull
- Client “live” feel comes from **BT freshness + delivery** (poll BT, SSE/WebSocket, etc.—mechanism TBD), not from each tab hitting MLB
- Out-of-window refresh-on-read needs **single-flight / rate limits** so a stampede on an old game doesn’t recreate shared-egress overload

```
                    ┌─ Active window: cadence pulls ────────┐
                    │                                       │
 MLB / upstream  ◄──┤  Backend ingestion                    │
                    │                                       │
                    └─ Outside window: refresh on demand ───┘
                                    │
                                    ▼
                           BT schedule + game store
                                    │
                                    ▼
                              Client (reads BT)
```

---

## 2. Serverless platform choice

**Status:** **Accepted 2026-10-18 — Cloudflare Workers + Neon Postgres** ([ADR-017](#adr-017--platform-cloudflare-workers--neon-postgres-accepted-2026-10-18)). The Firebase decision below (ADR-005) is **superseded**; it and the comparison are kept as the record of how we got here.  
**Your criteria:** (1) maintainable without continual effort · (2) stable · (3) cost-effective · (4) industry-accepted

AWS serverless and Cloudflare remain valid alternatives; the comparison below is retained as rationale. None of the three require you to become a full-time SRE if you stay inside their “happy path.”

### What the platform must do well

| Need | Why |
|------|-----|
| **Scheduled / recurring work** | In-window game cadence (ADR-002) |
| **Document (or KV) store** | BT-owned schedule + game snapshots + freshness metadata |
| **HTTPS API (or callable)** | Clients read BT data; Patreon webhooks; AI endpoints |
| **Auth** | BT identity ≠ Patreon (ADR-004)—built-in or easy third-party (Clerk, etc.) |
| **Fan-out / queues (nice)** | Refresh many in-window games without one giant function |
| **Low ops** | Solo/small maintenance; few moving parts to babysit |
| **Predictable $** | Beat always-on EB; avoid surprise read/egress bills |

Live push to clients (WebSockets, SSE, or Firestore listeners at the time of this comparison) is **desirable** but not required on day one—clients can poll BT. *(Decided 2026-10-18: ADR-020.)*

### Options compared

Scores are relative for *this* product and criteria (higher = better fit). Not absolute quality rankings.

| Criterion | **Firebase (GCP)** | **AWS serverless** | **Cloudflare** |
|-----------|--------------------|--------------------|----------------|
| (1) Low continual effort | **5** — Auth, Firestore, Functions, Scheduler, Hosting are one console/CLI story | **3** — Extremely capable; easy to assemble too many services unless you adopt **SST / Amplify Gen 2 / CDK patterns** and stick to them | **4** — Small surface (Workers + bindings); you assemble auth/patterns yourself |
| (2) Stable | **5** — Long-lived, boring in a good way | **5** — Gold standard uptime/ecosystem | **4** — Production-proven; younger “full app backend” story than AWS/Firebase |
| (3) Cost-effective | **3–4** — Usually << EB for BT scale; **watch Firestore read amplification** if every client chats the DB naively | **4** — Excellent if designed (Lambda + DynamoDB on-demand + EventBridge); easy to overbuild | **5** — Typically cheapest at modest scale; generous free tiers |
| (4) Industry-accepted | **4** — Extremely common for product apps; slightly less “enterprise default” than AWS | **5** — Default industry vocabulary | **3–4** — Fast-growing acceptance; fewer “hire anyone” résumés than AWS |
| Fit for ADR-002 cadence | **Strong** — Cloud Scheduler → Functions; store games in Firestore | **Strong** — EventBridge Scheduler → Lambda; DynamoDB (or similar) | **Strong** — Cron (min **1 min**) + **Durable Object alarms** for sub-minute / per-game ticks |
| Fit for “clients read BT” | **Excellent** — Firestore realtime listeners map cleanly to live game docs | **Good** — API poll or AppSync/API Gateway + optional push | **Excellent** — Workers + DO can hold per-game state / WebSockets |
| Fit for AI calls | **Good** — Functions call OpenAI/Vertex; watch timeouts/cost | **Good** — Lambda / Step Functions; Bedrock optional | **Good** — Workers AI or external APIs; CPU/time limits matter for heavy jobs |
| Main risks | Google lock-in; Firestore cost if chatty clients; cold starts on sparse functions | Complexity / YAML sprawl; decision fatigue | Auth not batteries-included; DO mental model; less tutorial depth for “whole product” |

### Reference shapes (illustrative)

**Firebase**

```text
Cloud Scheduler  →  Cloud Functions (ingest in-window games → MLB)
                 →  write Firestore (schedule / game docs)

Client (Mantine) →  Firebase Auth
                 →  Firestore reads/listeners  and/or  HTTPS Functions
Patreon webhook  →  Function → entitlements on user
AI               →  Function (grounded on Firestore game docs)
Hosting          →  Firebase Hosting (static SPA)
```

**AWS**

```text
EventBridge Scheduler  →  Lambda (ingest)  →  DynamoDB
API Gateway / Function URLs  →  Lambda (read APIs, webhooks, AI)
Cognito or Clerk  →  JWT on APIs
Optional: SQS between scheduler and per-game workers
Front door: CloudFront + S3 or SSR on Lambda elsewhere
```

Prefer **SST** (or Amplify Gen 2) so infra stays code-defined and the service count stays intentional.

**Cloudflare**

```text
Cron Trigger (e.g. every minute)  →  Worker lists in-window games
                                  →  Durable Object per game (alarms for faster cadence)
                                  →  DO storage / D1 / KV as BT store
Client → Worker API (and/or DO WebSocket)
Auth → Clerk/Auth0/Firebase Auth (external) + JWT checks in Worker
Patreon webhook → Worker
AI → Worker or queued elsewhere for long jobs
```

### Decision (superseded 2026-10-18 by ADR-017)

**Firebase (GCP)** for Baseball Theater v3.

| Why | Detail |
|-----|--------|
| Matches criterion (1) best | One productized stack for auth + DB + schedule + HTTP + hosting; less “which of 12 AWS services?” |
| Matches ADR-002 + live UX | Game documents in Firestore; optional realtime without inventing a socket layer on day one |
| Stable + accepted enough | Widely used; ops model is well understood; fine for a serious consumer app |
| Cost | Should undercut EB at BT’s scale if you **design reads** (server APIs or careful listeners—not unbounded client queries) |
| Ops transfer | Scheduler → function → store → API patterns transfer to AWS/Cloudflare later if needed |

**Rejected for v3 core path (for now):** AWS+SST and Cloudflare-primary — strong alternatives, but higher assembly cost for a solo/small maintainer at this stage.

### Service map (Firebase — superseded; current map is in ADR-017)

| Concern | Service | Notes |
|---------|---------|-------|
| **BT data store** | **Firestore** | Schedule + game snapshots, freshness metadata, user entitlements, crosswalks, enrichment/curation artifacts |
| **Ingestion + APIs** | **Cloud Functions (2nd gen)** | MLB poll/upsert (ADR-002), read APIs, Patreon webhooks, AI/enrichment jobs |
| **Cadence** | **Cloud Scheduler** | Triggers in-window ingest; may fan out per game/day via function logic |
| **Auth** | **Firebase Auth** | BT sessions (email/social TBD); Patreon remains payments only (ADR-004) |
| **Web app** | **Firebase Hosting** | Mantine SPA static assets (ADR-003/008) |
| **Secrets** | **Secret Manager** | Patreon, AI keys, any upstream credentials — not in repo |
| **Large blobs** | **Cloud Storage** (optional) | Crosswalk imports, Savant CSV snapshots, static exports |
| **Local dev** | **Firebase Emulators** | Functions + Firestore + Auth |

**Client read path (default):** browsers call **HTTPS Functions** (or Hosting rewrites to Functions) for schedule/game JSON — not direct Firestore listeners on hot game docs. Keeps read/egress predictable under ADR-002. Firestore listeners or short-poll remain an option for live UX once shaped.

**Optional later:** Cloudflare (or similar) CDN in front of Hosting + cacheable GET APIs to trim GCP egress — not required for MVP.

```text
Cloud Scheduler  →  Cloud Functions (ingest in-window games → MLB)
                 →  write Firestore (schedule / game docs)

Client (Mantine) →  Firebase Hosting (static)
                 →  Firebase Auth
                 →  HTTPS Functions (read APIs; cache-friendly GETs)
Patreon webhook  →  Function → entitlements on user doc
AI / enrichment  →  Function (grounded on Firestore)
```

### Anti-patterns (any provider)

- Recreating v2 **open proxy** “because serverless makes it easy”
- One giant always-on container “just for a while” (that’s EB again)
- Client apps hammering the datastore every second × N users (blows up Firebase especially)
- Sub-second MLB polling for every game without a budget (cost and ban risk)
- Mixing two clouds for core path without a clear reason (ops doubles)

### Rough monthly cost (order-of-magnitude)

**Not a quote** — illustrative model for Baseball Theater’s ADR-002 shape (server ingest of ~10–15 in-window games; clients reading BT). Prices change; verify before committing. **AI token spend is excluded** and can exceed all of this.

| Scenario | Firebase | AWS serverless | Cloudflare Workers |
|----------|----------|----------------|--------------------|
| Quiet (offseason / low traffic) | ~**$0–5** | ~**$3–8** | ~**$0–5** (free) or **$5** (paid floor) |
| Typical season month | ~**$10–25** | ~**$10–20** | ~**$5–15** |
| Busy + chatty DB listeners | ~**$40–80** | ~**$25–40** | ~**$15–30** |
| v2-ish EB reference | Often ~**$25–60+** always-on compute/LB alone (before ES/other) | same if you keep EB | — |

**What drives the bill**

| Driver | Firebase | AWS | Cloudflare |
|--------|----------|-----|------------|
| Ingest function calls | Usually inside free tier | Usually inside free tier | Inside Paid included requests |
| Game doc writes | Cheap; often near free quota | Cheap on DynamoDB on-demand | Cheap on D1/KV included |
| **Client reads** | Cheap per op, but **naive realtime listeners × every ingest write** scale reads fast | API poll or Dynamo reads; more predictable if you design access | KV/D1 reads; Paid includes large allotments |
| **Egress to MLB** (functions fetching Stats JSON) | Often a **large** Firebase line (~$0.12/GB after free) | Similar (~$0.09/GB class rates) | **Usually $0** egress on Workers — structural win |
| Hosting / bandwidth | Can add tens of $ if traffic spikes | CloudFront similar | Included / cheaper edge story |
| Auth | Firebase Auth free for normal MAU | Cognito free tier / or Clerk etc. | External IdP (Clerk…) often separate |

**Takeaway for BT**

- At **sensible design** (API or carefully bounded listeners, not N clients billed on every 30s game write), **all three are likely ≪ EB** and in the **~$5–25/mo** band for a typical season.
- **Cloudflare** tends **cheapest** at this scale (Paid **$5** floor, no MLB egress tax).
- **Firebase vs AWS** are close for core infra; Firebase loses more if you lean hard on chatty Firestore listeners or large function egress.
- **Do not pick on $5/mo differences** — pick on ops comfort (criterion 1). Cost only becomes decisive with large concurrent live audiences *and* chatty sync.
- **Budget AI separately** (OpenAI/Vertex/etc.); see [§2.1 AI token cost intuition](#21-ai-token-cost-intuition).

### 2.1 AI token cost intuition

You don’t need to “guess usage” as one number. Split spend into **two meters**:

| Meter | Scales with | Controllable? |
|-------|-------------|---------------|
| **A — Precompute** (rank videos, day digest, game summary) | **Games / days** (~450 MLB games/month in season) | Yes — run once (or N times) per game; cache forever for that version |
| **B — On-demand** (chat / Q&A / agent) | **User actions** | Yes — entitlements, rate limits, cheaper model, shorter context |

**Rule of thumb:** ~750 English words ≈ **1,000 tokens**. A compact “feature pack” for one game (clip list + key scoring plays + linescore) is often **~3–8k input tokens**. A short ranked list or paragraph is **~0.5–2k output**.

**Illustrative API rates** (order-of-magnitude; change often):

| Tier | Example | ~Input / 1M | ~Output / 1M |
|------|---------|-------------|--------------|
| Cheap | GPT-4o-mini–class | **$0.15** | **$0.60** |
| Mid | GPT-4o–class | **$2.50** | **$10** |

#### Meter A — season month if you precompute (shared by all users)

Assume ~**15 games/day × 30 days ≈ 450 games**, one model call each unless noted:

| Job | ~Tokens in→out | Cheap model | Mid model |
|-----|----------------|-------------|-----------|
| Impact re-rank once/game | 4k → 1k | ~**$0.50** | ~**$9** |
| Same, **3×** during live | ×3 | ~**$1.50** | ~**$27** |
| League-day digest once/day | 20k → 2k × 30 | ~**$0.15** | ~**$2** |
| AI game summary once/final | 8k → 1.5k × 450 | ~**$1** | ~**$16** |
| **Bundle** (rank + digest + summary, once each) | — | ~**$2** | ~**$25–30** |

So: **all of the “intelligent curation” you care about can stay in coffee-money range** if it’s **server-side, cached, and not re-run per page view**. Heuristic Phase A is **$0** AI.

#### Meter B — on-demand chat (this is where bills surprise people)

One grounded Q&A turn ≈ **6k in + 0.5k out**:

| Chats / month | Cheap | Mid |
|---------------|-------|-----|
| 500 | ~**$0.60** | ~**$10** |
| 2,000 | ~**$2** | ~**$40** |
| 5,000 | ~**$6** | ~**$100** |
| 20,000 | ~**$24** | ~**$400** |

Multi-step **tool agents** (several model calls per session) are roughly **2–5×** a single chat turn.

#### How to plan without knowing traffic

1. **Ship Meter A first** (impact sort / digest / summary) on a **cheap** model + cache → budget **~$5–30/mo** mid-tier worst case for a full season month of precompute.
2. **Gate Meter B** (Q&A) behind patronage and/or daily caps → you choose the ceiling (e.g. “patrons get 20 chats/day” ⇒ hard max cost).
3. Prefer **structured inputs** (JSON feature packs), not dumping full live feeds every time.
4. Use **Batch API** / off-peak jobs for digests when latency doesn’t matter (~half price on some providers).
5. Keep a **monthly $ cap** + alert on the AI provider from day one.

**Instructions vs fine-tuning**

- **System/developer instructions count as input tokens** on each call (or as cached input if the provider supports prompt caching—often much cheaper on repeat).
- Longer “be a baseball analyst…” prompts raise **Meter A/B a bit**, but usually less than dumping a full live feed. Prefer a **short fixed rubric** + **structured JSON game pack**.
- **Fine-tuning is optional, not required** for inning notes / packages / impact sort. Start with: heuristics → prompted small model + schema → evaluate quality. Fine-tune only if a stable task still fails after good prompts/examples.
- Fine-tune tradeoff: upfront training + hosting a custom model; inference can be cheaper/faster *if* volume is high and the task is narrow—not a default for v1.

**Bottom line:** For BT, AI cost is mostly a **product policy** question (“how often do we call the model, and who can chat?”), not an unknowable cloud mystery. Precompute is cheap and predictable; open-ended chat is the knob that can go from **~$5** to **hundreds**. Prompt length matters at the margins; **call count and model tier** dominate. Fine-tuning is a later optimization, not a prerequisite.

---

## 3. External sources & knowledge layer (direction accepted)

**Status:** Product direction accepted · **phasing open**  
**Maps to:** Intent G2, G4; FEATURES “Multi-source knowledge”

MLB Stats API gives BT a **canonical spine** (`playerId`, `teamId`, `gamePk`, …). FanGraphs, Baseball-Reference, Baseball Savant, and mlb.com **marketing pages** use different identifiers and expose **different** value (bWAR vs fWAR vs Statcast vs video). v3 should treat these as a **knowledge ecosystem**, not as “extra URLs we might hardcode someday.”

### Design stance

| Principle | Why |
|-----------|-----|
| **MLB ID is the hub** | What the live game feed already gives us; everything else is **crosswalk + optional fetch** |
| **Links before mirrors** | Deep links are cheap, legal-simple, and immediately useful (Phase 1) |
| **Server-side fetch only** | No browser relay to arbitrary sites; ingestion/agents run on BT infrastructure with budgets |
| **Cache foreign facts** | If we display bWAR or Statcast inline, store **snapshots + `fetchedAt` + source** — don’t hit FanGraphs/BBRef per page view |
| **Agents are orchestrators, not scrapers-in-the-wild** | LLM + **tool registry** per approved source; grounded on BT entities and cached pulls |
| **Respect ToS and rate limits** | Prefer public APIs / established ID registers / licensed data where possible; avoid re-hosting entire third-party databases |

### Logical architecture

```text
                    ┌─────────────────────────────────────┐
                    │  Clients (Mantine)                  │
                    │  · deep link chips (Phase 1)        │
                    │  · inline foreign metrics (Phase 3) │
                    │  · AI answers (Phase 4)             │
                    └──────────────────┬──────────────────┘
                                       │
                    ┌──────────────────▼──────────────────┐
                    │  BT APIs / agent gateway            │
                    │  (entitlements, rate limits)        │
                    └──────────────────┬──────────────────┘
           ┌───────────────────────────┼───────────────────────────┐
           ▼                           ▼                           ▼
   Entity catalog              Snapshot store                 AI / analysis
   (players, teams,           (metric blobs per              (tools read catalog
    games + crosswalks)         source + TTL)                  + snapshots + game docs)
           │                           │
           └───────────┬───────────────┘
                       ▼
              Connectors (per source)
              · URL builder (Phase 1)
              · fetch + parse (Phase 3+)
              · agent tools (Phase 4)
                       │
       ┌───────────────┼───────────────┬───────────────┐
       ▼               ▼               ▼               ▼
     MLB           FanGraphs         BBRef          Savant
   (ingest)      (crosswalk/       (crosswalk/     (often MLB id;
                  fetch TBD)        fetch TBD)       statcast + video)
```

This layer is **orthogonal to ADR-002** game cadence: crosswalks update slowly; foreign metrics can refresh on longer TTLs than live pitch data.

### Entity resolution (how linking actually works)

**Goal:** Given `mlbPlayerId` (from box score / play), produce stable outbound links:

| Destination | Typical mapping approach | Notes |
|-------------|------------------------|-------|
| **mlb.com** | Direct from `playerId` | Authoritative for BT spine |
| **Baseball Savant** | Often same MLB `playerId` in URLs | Play/video links may use `playId` from live feed |
| **FanGraphs** | FanGraphs `playerid` ≠ MLB id | Needs **crosswalk** (community tables, Chadwick-style registers, or one-time backfill job) |
| **Baseball-Reference** | `bbref_id` slug (e.g. `troutmi01`) | Crosswalk from MLB id; v2 had unused `bbref-links` helper — don’t port, **redesign** |

**BT entity catalog (conceptual):**

```text
players/{mlbPlayerId}
  displayName, teamIds, …
  links: { mlb, fangraphs, bbref, savant }   # Phase 1 — URLs only
  foreignMetrics?: {                          # Phase 3+
    fangraphs?: { war, …, fetchedAt }
    bbref?: { war, …, fetchedAt }
    savant?: { …, fetchedAt }
  }
```

Resolution strategies (can combine):

1. **Static / bulk crosswalk** — import maintained ID maps (e.g. Chadwick Bureau, Retrosheet, open-source MLB↔BBRef projects); refresh periodically.
2. **Lazy resolution** — on first sighting of a player in a season, server job resolves missing crosswalk keys once, then caches forever (or until stale policy).
3. **Heuristic + verify** — name + team + DOB match across sources (fallback only; log ambiguities).
4. **Agent-assisted disambiguation** — for hard cases or Q&A (“which Ryan?”), not for hot-path box score links.

Phase 1 should **not** require AI — deterministic crosswalk + URL templates.

### Phased engineering (aligned with FEATURES)

| Phase | Build | Store | Risk |
|-------|-------|-------|------|
| **1 — Deep links** | URL builders + crosswalk for players (teams later) | `links` on player entities | Low |
| **2 — Source literacy** | Metadata per source (“best for fWAR”); agent system prompts | `sources` config | Low |
| **3 — Snapshots** | Connectors fetch **small** metric sets; normalize schema | `foreignMetrics` + TTL | Medium (ToS, parsing drift) |
| **4 — Agent aggregation** | Tool-using agent over connectors + BT game docs | Conversation + cached tool results | Medium–high (cost, quality) |

**Not in scope for Phase 1:** Scraping full stat pages; user-visible “import everything from FanGraphs.”

### Connector pattern (implementation sketch)

Each approved source gets a **connector** with a narrow interface:

```text
resolvePlayer(mlbPlayerId) → { externalIds, profileUrls }
fetchPlayerSnapshot(mlbPlayerId, fields[]) → normalized blob  # Phase 3+
```

Connectors run only in **serverless jobs / agent tools**, with:

- per-source rate limits and circuit breakers
- structured logging when HTML/layout changes break parsers
- no generic “fetch any URL” endpoint

### AI / agent role (Phase 4+)

Agents add value when they can:

- **Choose** which source answers a question (“wRC+ → FanGraphs”)
- **Combine** BT-owned game state with foreign snapshots
- **Explain** provenance (“bWAR per Baseball-Reference, as of …”)
- **Summarize** without inventing numbers (tool calls required for facts)

Agent gateway sits behind entitlements (G3/G4); free tier might get links only, patrons get aggregation/Q&A.

### Open technical choices

- Which crosswalk dataset to seed v1 (evaluate Chadwick / pybaseball-style registers / manual curation for active rosters)
- Savant: public CSV/API endpoints vs HTML for anything beyond `playId` video links
- FanGraphs / BBRef: links-only indefinitely vs licensed/partner path for metrics
- Whether Phase 3 metrics are **display-only** with outbound attribution vs fully inline UX

### Research notes (feasibility — 2026)

**Verdict:** Phase 1 (deep links) is **clearly realistic**. Phase 3–4 (inline foreign metrics / agent fetch) is **realistic for Savant-shaped Statcast**, **risky/unclear for FanGraphs & BBRef** without permission or a licensed feed. Do not plan the product on scraping Sports Reference or FanGraphs at scale.

#### Crosswalks (MLB id → everyone else) — **solved problem**

| Source | What you get |
|--------|----------------|
| **[Chadwick Bureau Register](https://github.com/chadwickbureau/register)** | Public CSVs with `key_mlbam`, `key_fangraphs`, `key_bbref`, `key_retro`, etc. Open Data Commons Attribution. Updated ~weekly (public lag vs paid full register). |
| **pybaseball / baseballr** | Thin wrappers over Chadwick for lookup/reverse lookup; ecosystem standard |

**BT approach:** Periodic job imports Chadwick → `players/{mlbId}.links.{fangraphs,bbref,…}`. Coverage for active MLB players is excellent; watch nulls for brand-new call-ups until the next register refresh (fallback: omit link or resolve lazily).

URL builders once IDs exist (patterns are stable):

- BBRef: `https://www.baseball-reference.com/players/{firstLetter}/{bbref_id}.shtml`
- FanGraphs: player pages keyed by FanGraphs id (and often discoverable with mlbam id in their UI)
- Savant: player/play URLs commonly use **MLBAM ids** and/or `playId` from the live feed (same spine as Stats API)

#### Per source — link vs fetch

| Source | Deep links | Fetch / aggregate stats | Notes |
|--------|------------|-------------------------|-------|
| **mlb.com / Stats API** | Easy | Already ADR-002 | Canonical spine |
| **Baseball Savant** | Easy (often same MLBAM id; `playId` for clips) | **Feasible** | Statcast search exposes **CSV downloads**; docs list `player_id` as MLB ids. Community libs pull date/player slices. Still: cache, rate-limit, attribute; not a blank check for unbounded scrape |
| **FanGraphs** | Easy via Chadwick `key_fangraphs` | **Hard for a commercial site** | No public developer API. CSV export is a **membership** feature aimed at personal use. ToS restricts commercial exploitation of the service. Community scrapers exist; **not a sound production dependency** for baseball.theater without asking FG / buying data |
| **Baseball-Reference** | Easy via Chadwick `key_bbref` | **Hard / discouraged** | **No public API** (they say licenses with upstream providers block it). [Bot policy](https://www.sports-reference.com/bot-traffic.html): rate limits (~20 req/min on BBRef; jail on abuse). [Data use](https://www.sports-reference.com/data_use.html): no automated harvest that substitutes for their product; custom data asks start ~$5k+. **Deep linking is the supported fan pattern** |

#### What “figure it out” should mean for v3

| Goal | Realistic? | How |
|------|------------|-----|
| Link player → MLB / FG / BBRef / Savant | **Yes** | Chadwick + URL templates |
| Savant video / pitch deep links from live `playId` | **Yes** | Already adjacent to v2 |
| Inline Statcast (EV, LA, etc.) on plays | **Yes, carefully** | Savant CSV / bounded server fetch → snapshot store; ToS/rate discipline |
| Inline fWAR / bWAR on BT pages | **Not via scrape** | Partner/license, manual curated subset, or **link out** and show “view on FanGraphs/BBRef” |
| Agent “read all sites and merge” | **Partial** | Agent uses **BT snapshots + approved connectors**; not free-form browsing of FG/BBRef HTML |

**Recommendation:** Treat Phase 1 as a near-certain win. Treat Savant as the first **fetch** target for G2. Treat FanGraphs/BBRef metrics as **link + optional future license**, not as scrapers you build the roadmap on.

---

## Lessons from v2 (problems to solve or consciously accept)

| v2 pattern | Risk / cost | v3 stance |
|------------|-------------|-----------|
| Browser-orchestrated fetches via open `/api/proxy` | Shared egress; rate-limit blast radius; SSRF/open-relay trust | **Rejected** for schedule & game details (ADR-002) |
| Client-only Patreon gates | Trivial to bypass | Enforce on trusted boundary |
| Secrets in `keys.json` in deploy zip | Leak / rotation pain | External secret store / env |
| Dual video stacks (GraphQL + ES + tag APIs) | Complexity, drift | Unify or deliberately split with reasons |
| SPA + thin relay as “backend” | Hard to add BT-owned intelligence | Real data plane + ingestion |
| Elastic Beanstalk always-on app | Cost floor unrelated to traffic/games | **Leave EB**; serverless-oriented (ADR-005) |
| Patreon OAuth as session identity | Auth UX coupled to payments vendor | **Replace auth**; keep Patreon for payments (ADR-004) |

Full context: v2 architecture §1 (proxy model) and §9–11.

---

## Target picture (partial)

```
┌─────────────────────────────────────────┐
│ Clients (React SPA — ADR-003)             │
│  schedule + game UX ← BT APIs / sync    │
│  AI / insight / curated lists ← BT APIs │
└─────────────────┬───────────────────────┘
                  │
┌─────────────────▼───────────────────────┐
│ Application boundary (Cloudflare Workers) │
│  auth · entitlements · read APIs · …    │
└─────────────────┬───────────────────────┘
                  │
     ┌────────────┼────────────────┬──────────────────┐
     ▼            ▼                ▼                  ▼
 Identity    Schedule +      Enrichment / AI     Other data
 (BT auth;   game store      (derived + LLM)     (media, …)
  Patreon     (BT-owned)           ▲
  = pay)            ▲              │
                    │              │
                    └──── ingestion + analysis jobs ────┘
                                  │
                                  ▼
                    MLB + other upstreams (entity catalog, connectors)
```

_Entity catalog & crosswalks: [§3](#3-external-sources--knowledge-layer-direction-accepted)._

---

## Major decision records

Use short ADRs in-place. Status: `Proposed` → `Accepted` → `Superseded`.

### ADR-001 — Clean slate (accepted)

**Decision:** v3 does not inherit v2 implementation.  
**Why:** Serious rearchitecture; Intent goals G1–G5; v2 stack is end-of-life for this product line.  
**Consequence:** New repo/layout and stack are expected; v2 remains the live site until cutover strategy says otherwise.

### ADR-002 — Data-access topology for schedule & game details (accepted)

**Decision:** Hybrid **server-owned** model:

1. **In-window cadence** — Backend polls/checks for updates from a defined time before first pitch through a defined time after the game ends, and keeps BT’s schedule/game state current.
2. **Out-of-window cache** — Outside that window, BT serves cached/stored data; **user-driven requests may trigger a refresh** subject to staleness and coalescing policy. Since ADR-021's 2026-11-24 amendment, a stored past, finished day, game or day digest is never refreshed on a read: the cron owns its freshness, and the edge is its read cache.
3. **Clients read BT** — For schedule and game details, the user connection is driven by the server’s data, not by proxying the user’s session through to MLB.

**Why:** Escape v2’s per-viewer MLB fan-out; bound upstream load to game activity; enable a real product data layer for G2/G4.

**Consequence:**

- Ingestion + storage are mandatory for core UX (not optional cache in front of a proxy)
- “Live” UX is designed against BT freshness guarantees
- Parameters still open: pre-game lead, post-game trail, poll interval(s), TTL / when refresh-on-read fires
- Media/search and other domains need separate ADRs; they do not automatically inherit this pattern (highlight search: [ADR-029](#adr-029--highlight-search-asks-mlb-on-every-query-for-now-accepted-2026-11-02))

**Not decided here:** transport to clients (HTTP poll vs push), database product, exact MLB endpoints, multi-sport, etc.

### ADR-003 — Client delivery (accepted)

**Amended 2026-10-19 by [ADR-023](#adr-023--web-client-spa--installable-pwa-accepted-2026-10-19):** still a SPA (SSR revisited only if an ADR-026 load budget is missed); the app is an installable **PWA at launch**.

**Amended 2026-10-18 by [ADR-017](#adr-017--platform-cloudflare-workers--neon-postgres-accepted-2026-10-18):** static assets are served by **Workers static assets**, not Firebase Hosting. Everything else stands.

**Decision:**

- **UI library:** **React** (current stable major at scaffold time)
- **Delivery model:** **SPA only** (no SSR framework for v3) — **Vite** dev/build, static assets on **Firebase Hosting**
- **UI kit:** **Mantine** (ADR-008)
- **Package manager:** **pnpm** workspaces monorepo (ADR-013)

**Why:** Matches v2 familiarity without CRA; fast local dev; pairs with Firebase Hosting, emulators, and Vitest. Next.js / full SSR rejected as unnecessary complexity for an interactive game viewer (accepted Aug 2026).

**SEO / sharing:** Google can index JS-rendered SPAs; client-side titles/meta are sufficient for MVP. **Social link previews** (Open Graph for Discord/Slack) may need a small server-side or edge OG hook later — not a reason to adopt SSR for the whole app.

**Data fetching / client state:** Settled in [ADR-014](#adr-014--client-state-management-accepted) — **TanStack Query** for the server read cache, with settings, session, navigational, and ephemeral view state kept as separate concerns.

**Still open:** React Router vs TanStack Router (routing only; ADR-014 does not depend on the choice).

**Not chosen:** Next.js, Remix, React Router framework mode — separate server runtime; revisit only if product becomes content/SEO-first.

### ADR-004 — Identity & patronage (accepted)

**Amended 2026-10-18 by [ADR-019](#adr-019--identity-logto-behind-identity-ports-accepted-2026-10-18):** **Logto** replaces Firebase Auth; **no passkeys at launch** (email sign-in only); BT owns the user ID and issues its own session; Patreon refresh tokens are stored encrypted in Postgres (not Secret Manager). Patreon-as-linked-account, payments, and entitlements below are unchanged. A [proposed amendment to ADR-019](#proposed-amendment-to-adr-019-2026-12-01-s256-supporters-payments-move-from-patreon-to-polar) (2026-12-01, S256), not accepted, would move payments to Polar and retire v2's tiers, and [another](#proposed-amendment-to-adr-019-2026-12-04-s259-the-patreon-link-is-one-lookup) (2026-12-04, S259), not accepted, would make the Patreon link one lookup with no stored token and no webhook.

**Decision:**

- **Authentication / session identity:** **Not** Patreon OAuth. **Firebase Auth** only (ADR-005).
- **Sign-in methods (v1):** **Email magic link** and **passkeys** (WebAuthn). No password login required at start; Google/social optional later if needed.
- **Patreon link (not login):** After the user has a BT session, they **link Patreon via OAuth** so BT can read **pledge / subscription tier**. Patreon is a **linked account**, never the session IdP.
- **Payments / membership funding:** **Remain on Patreon**.
- **Entitlements:** BT maps linked Patreon pledge/tier onto **server-enforced** capabilities. Product gates **carry v2** (Backer → Pro → Star → Premium) minus features we dropped (Cast, Teams, etc.) — see [FEATURES](./FEATURES.md#patronage--access-product-level).

**Why:** Intent G3 — better login UX and cleaner identity ownership without abandoning existing supporter economics. Magic link + passkeys minimize password friction. Patreon OAuth stays only where it’s needed: **knowing the tier**.

**Link flow (target):**

```text
User signs in (magic link / passkey) → BT session
User connects Patreon once (OAuth) → store on users/{uid}:
  patreonUserId, refreshToken (secret), linkedAt
Access tokens expire; refresh without user interaction
Campaign webhooks and/or scheduled refresh → update entitlements
```

**Tiers without re-auth:** Yes. Cookie-only tokens in v2 forced re-login every session. As a **permanent link**, store the **refresh token** server-side (Secret Manager or encrypted field). Refresh access tokens and call `/identity` with `memberships.currently_entitled_tiers` without the user being present. Prefer **campaign webhooks** (member create/update/delete) so upgrades/cancels update entitlements in near real time. User only re-OAuths if they revoke the app or tokens die.

**Consequence:**

- Migration from v2: existing patrons create/sign in with BT auth, then **link** Patreon once (may need one-time identity matching help)
- Feature gates check **BT entitlements**, not "logged in with Patreon"
- Tier names/benefits can still mirror Patreon rewards
- Emulator + fixture auth/entitlements for local/CI (ADR-013)
- Treat refresh tokens as secrets—not cookies

**Still open:** webhook vs poll balance; entitlement schema on `users/{uid}`; email delivery for magic links in prod (Firebase templates / custom SMTP); optional unlink UX.


### ADR-005 — Hosting & runtime (accepted)

**Superseded 2026-10-18 by [ADR-017](#adr-017--platform-cloudflare-workers--neon-postgres-accepted-2026-10-18)** (Cloudflare Workers + Neon Postgres). Leaving Elastic Beanstalk still stands; the Firebase choice does not.

**Decision:** **Leave Elastic Beanstalk**. Run v3 on **Firebase / Google Cloud** (serverless-oriented).

**Why:** Intent G1; lowest assembly cost for auth + DB + schedule + HTTP + hosting (see [§2](#2-serverless-platform-choice)).

**Consequence:**

- ADR-002 ingestion = Cloud Scheduler → Cloud Functions → Firestore
- Clients: Firebase Hosting + Auth + HTTPS Functions (see locked service map in §2)
- Blaze billing plan expected for Functions/egress beyond free tiers

**Still open:** cold-start budget, multi-env (dev/staging/prod), IaC choice (Firebase CLI vs Terraform), optional CDN layer.

### ADR-006 — Data stores (accepted, narrowed)

**Superseded 2026-10-18 by [ADR-018](#adr-018--storage-all-bt-data-in-postgres-accepted-2026-10-18)** (all BT data in Neon Postgres). The collections below map to tables / JSONB documents.

**Decision:** **Firestore** as the primary document store for BT-owned data.

**Collections / domains (illustrative, not final schema):**

- `schedule/{date}` — day scoreboard snapshot + metadata
- `games/{gamePk}` — live/final game projection + `fetchedAt`, window mode
- `users/{uid}` — profile, Patreon link, entitlements
- `catalog/players` (or import table) — Chadwick crosswalk + refresh metadata
- `enrichment/...` — game packages, insight feeds, curation outputs (ADR-010/011)

**Why Firestore:** Native to Firebase stack; fits document-shaped schedule/game payloads; supports server-side reads from Functions without exposing hot paths to every client.

**Still open:** exact document shapes, indexes, retention/TTL for old games, whether any relational slice needs BigQuery export later.

### ADR-007 — AI & enrichment (direction accepted)

**Decision:** Explicit **enrichment / AI** path grounded on BT-owned (and other) data for analysis, statistical commentary, summaries, and **curation** (Intent G2, G4). Includes **multi-source knowledge** ([§3](#3-external-sources--knowledge-layer-direction-accepted)), **impact curation** ([§4](#4-impact-curation-pipeline), ADR-010), and the **inning feed / game package** pipeline ([§5](#5-inning-insight-feed--game-package), ADR-011).

**Decided 2026-11-22** (owner, in session; the research is [AI-RESEARCH-2026-11](./AI-RESEARCH-2026-11.md)):

- **No fine-tune.** The owner chose *"No fine-tune (Recommended)"*, the option reading *"Stories use ready-made models given BT's game data. They log outputs and your corrections from day one, so a fine-tune stays possible later."*
- **Grounding rules.** BT computes each job's facts as a JSON fact pack; the model writes only from it; MLB's editorial recap text is never input (the research's §4).
- **Verification.** Owner: *"I imagine I could have the recap system write a recap AND evaluate the output with a fact checker agent until it's verified"*. Every text job runs one loop (S176's `writeVerified`): the writer drafts; a rules checker compares every number, name, team, inning and count with the facts; a fact-checker model, from a different provider than the writer where possible, checks the claims rules can't; the errors go back to the writer; at most three revisions, then one pass on Claude Fable; a piece that still fails is not published, and the owner is emailed a report; every round is logged. Asked on S176 (2026-11-23) what happens to a piece that fails its checks, the owner answered: *"The number of revisions should be more than 2. I'd say if it fails after 3, it should bump the model up to Fable for a single pass. If that fails, it should email [the owner's address] with a report about what happened."* There is no chat, so no lighter version of the loop: asked (2026-11-28) who may chat about a game, the owner answered *"Ditch the chat feature entirely"*, and asked whether chat should stop first near the cap, *"No more chat"* (S184 closed).
- **Caching of generations.** Once per (job, subject, source version, prompt version, models), stored in Postgres; never regenerated once verified or failed after the revision cap, while a budget-stopped or transport-failed item retries a few times (S176).
- **Cost cap.** *"$100/month"*, the option reading *"More room for chat use; alert at 80%."*: a hard stop at $100 a calendar month (UTC), an email to the owner at 80% and at the stop, and AI features show nothing once stopped. The verification loop roughly doubles the postgame bill (about $35–45 a month at the research's prices), inside the cap.
- **Logging.** Every output, every round and the owner's corrections are kept as future training and evaluation data.
- **Providers are behind a port** (`AiModelClient`, ADR-012), with adapters for Anthropic, OpenAI, Google and Workers AI; which model writes and which checks each job is configuration.
- **The score.** AI text names the score; a future screen built on it follows Hide Scores (owner chose *"Include it; screens hide it (Recommended)"*).
- **API first.** The features are API features for now, with no screens (owner: *"Oh ok, fair. I would say we can just make these API features for now."*).

**Decided by S177's quality test:** the provider and model for each job's writer and fact checker. Asked which provider, the owner answered *"I would like a cost comparison as all as an evaluation as to which is likely to be most effective at this category of work"*; the research found Anthropic and OpenAI tied at about $22 a month, Google third at about $33, and no public benchmark covering baseball, so a blind test on 40 of BT's games decides (the research's addendum D). S177 records the owner's choice here.

**Decided 2026-11-23:** who may read AI outputs. Asked on S178 *"Who may read what the AI writes: everyone, only signed-in fans, or only patrons (and which tier)?"*, the owner chose *"Patrons only"*, naming no tier.

**Decided 2026-11-28:** there is no chat. Asked who may chat about a game, the owner answered *"Ditch the chat feature entirely"*; asked whether chat should stop before the precompute jobs near the cap, *"No more chat"*. S184 is closed.

**Still open:** which patron tier may read AI outputs (S178).

### ADR-008 — UI framework (accepted)

**Decision:** Use **[Mantine](https://mantine.dev/)** as the UI component framework for the v3 web client.

**Why:** Chosen preference for v3; replaces v2 Material UI v4.

**Consequence:** Mantine-first design system; no second general-purpose component library without an ADR. App framework remains ADR-003.

**Still open:** Theme and brand tokens — drafting in [VISUAL-DESIGN.md](./VISUAL-DESIGN.md). Mantine major in the scaffold is **7**.

### ADR-009 — Multi-source knowledge (direction accepted)

**Decision:** Baseball Theater will build a **phased external-source layer** anchored on MLB IDs:

1. **Phase 1 (minimum):** Deterministic **deep links** to mlb.com, FanGraphs, Baseball-Reference, and Baseball Savant for players (teams/games as mappings allow).
2. **Later phases (extent TBD):** Cached **foreign metric snapshots**, then **agent-orchestrated** multi-source fetch/analysis—always server-side, cached, and source-attributed.

**Why:** Intent G2/G4/G5; user-requested; links alone are high value; aggregation is a structured ramp, not a big-bang scrape.

**Consequence:**

- **Entity catalog + crosswalk** is a first-class data concern (ADR-006), separate from live game cadence (ADR-002)
- **Connectors per source**; no revival of v2 open proxy
- AI features should use connectors/tools, not hallucinate cross-site stats
- Legal/ToS and rate limits are design inputs from Phase 3 onward

**Still open:** Phase 1 scope for MVP; which crosswalk seed data; per-source fetch vs links-only forever for FanGraphs/BBRef.

### ADR-010 — Impact curation & league digests (direction accepted)

**Decision:** v3 includes a **ranking / curation pipeline** that:

1. **Per game:** Orders (or tiers) highlight videos by **game impact** and surfaces **interesting** clips/plays beyond pure leverage.
2. **Per date (league-wide):** Produces digests of the most interesting **videos, plays, stats, and accomplishments** across that day’s games.
3. Is ideally driven by the same **AI / agent layer** that can consume BT-owned data and (later) multi-source connectors—not a permanent one-off sort hardcoded only in the UI.

**Why:** Core G4/G5 differentiator; answers “what should I watch?” better than MLB’s default media order; replaces the *intent* of dropped Featured Videos with something smarter.

**Consequence:**

- Curation artifacts are **BT-owned** and **cached** (e.g. `rankings` on game doc; `dayDigest/{yyyymmdd}`)
- Prefer **compute on ingestion cadence / post-game trail** (ADR-002 window), not on every client request
- Bootstrap with **heuristics** (Phase A) so UX works before full LLM spend; models refine later
- Ranking inputs start from live feed + media; expand via ADR-009

**Still open:** Exact impact features; when digests finalize (live vs end-of-day); free vs patron gating; model vs pure heuristic for MVP.

### ADR-011 — Inning feed & game package pipeline (direction accepted)

**Decision:** Enrichment runs on **baseball state transitions**:

1. **End of inning** → consume current BT game stats/plays for that game → append **insight items** to an in-game feed (snippets, notable stats, things to note).
2. **Game final** → produce a durable **game package** (what mattered: plays, videos, lines, accomplishments, narrative beats).
3. **Day digest / league rollup** → **reads game packages** (primary), not a fresh full-league raw re-analysis every time.

**Why:** Natural cadence; predictable Meter A AI cost (~1 call/inning + 1 package/game); clean dependency for ADR-010 day digests; live UX without per-user generation.

**Consequence:**

- Ingestion (ADR-002) must expose reliable **inning boundary** and **final** detection
- Store `insightFeed` (append-only) and `gamePackage` (replace-on-final, versioned)
- Impact video ranking can run inside package build and/or refine on package
- Idempotent handlers: same inning end must not duplicate feed items

**Still open:** Heuristic vs model for inning items; whether mid-inning “big play” interrupts are allowed later; package schema v1.

### ADR-012 — Ports & adapters (accepted)

**Amended 2026-10-18 by ADR-017–022:** the platform behind the ports is now Cloudflare + Postgres + Logto. The principle is unchanged; the table below is the current mapping (the Firebase version is in git history).

**Decision:** Isolate **platform-specific** code behind narrow **ports** (interfaces). Domain types and orchestration depend on ports only; platform SDKs live in `functions/src/adapters/<platform>/`.

| Port (examples) | Adapter (2026-10-18) | Consumers |
|-----------------|----------------------|-----------|
| `ScheduleRepository`, `GameRepository`, `GameProjectionRepository`, replay store | Postgres via Hyperdrive (ADR-018); in-memory for tests | Ingest, read APIs |
| `UserRepository`, `EntitlementsService` | Postgres (ADR-018) | Auth flows, Patreon sync |
| `IdentityProvider` (from `AuthVerifier`), `IdentityAdmin` | Logto (ADR-019); `LocalAuthVerifier` locally | HTTP handlers |
| `SecretsProvider` | Worker secrets | Worker bootstrap |
| `LiveGameHub` | Durable Objects (ADR-020) | Ingest publish, live route |
| `MlbStatsClient` | HTTP → Stats API | Ingest (plus `FixtureMlbStatsClient` for local) |

**Why:** pick a platform without painting into a corner (ADR-005, then ADR-017 — the Firebase → Cloudflare move is this ADR paying off); migration cost lands in adapters, not product logic.

**Consequence:**

- Shared `packages/domain` + `packages/ports` (names TBD); **no** `DocumentReference` in handlers.
- SPA calls **BT HTTP APIs**, never the datastore directly (also ADR-002 cost discipline).
- Second cloud adapter is **not** built until needed—one impl per port is enough.

### ADR-013 — Local dev, testing, lint & CI/CD (accepted)

**Note 2026-11-07 (owner: "2 and 3 - change both"):** deploys no longer follow this ADR's Firebase text. They run on Cloudflare through `.github/workflows/deploy.yml`: a preview Worker per pull request (S114), staging on every merge into `stage` (S118, S121), and production when the owner publishes a GitHub Release, after which `main` is fast-forwarded to mirror it (S121). The "staging project vs preview channels" question below is settled by those stories. The rest of this ADR (local dev, tests, lint, CI) stands as amended below; its deploy lines are kept as history.

**Amended 2026-10-19 by [ADR-026](#adr-026--performance-budgets-and-test-coverage-accepted-2026-10-19):** coverage floors raised (domain 95%; everything else 85% lines / 80% branches); Playwright e2e and performance budgets (size-limit, Lighthouse CI) are in.

**Amended 2026-10-18 by [ADR-017](#adr-017--platform-cloudflare-workers--neon-postgres-accepted-2026-10-18):** the Firebase Emulator Suite is replaced by the local Workers runtime. Requirements in the table below stand; the *how* changes:

| Production | Local / CI |
|------------|------------|
| Workers + Durable Objects + alarms + cache | `wrangler dev` or the Cloudflare Vite plugin — the same **workerd** runtime; one `pnpm dev` for API + web |
| Neon via Hyperdrive | **Postgres in Docker** (Neon's major version) via Hyperdrive `localConnectionString` — the `pnpm dev` default. Owner, 2026-10-18: *"I want whatever is the most standard in the industry that will work locally and be representative"*; in-memory repositories become test doubles only (S51) |
| Postgres in tests | **PGlite** (in-process Postgres, real JSONB/GIN) and/or Docker Postgres in CI |
| Logto | `LocalAuthVerifier` by default; optional Logto dev tenant or Logto OSS in Docker |
| MLB / Patreon | Fixtures, unchanged |

- Worker tests run in **`@cloudflare/vitest-pool-workers`** (tests execute inside workerd; isolated Durable Object storage per test; alarms runnable directly). Coverage there is likely **Istanbul**, not v8 — floors stay, the provider may change for that package.
- Not representative locally: Hyperdrive pooling/caching, Neon wake-up delay, edge cache distribution, Durable Object placement/eviction. Check those on a **preview deploy against a Neon branch** — never production.
- Deploy: GitHub Actions runs `wrangler deploy` with a Cloudflare API token (changing CI/deploy workflows still needs the owner's go-ahead).

**Decision:** Engineering workflow requirements for v3:

| Requirement | How |
|-------------|-----|
| **Local dev with minimal external setup** | Firebase **Emulator Suite** + committed **fixtures**; `pnpm dev` starts web + emulators; no Blaze project required for day-to-day work |
| **Extensive automated tests + coverage metrics** | **Vitest** (unit + integration); coverage via **v8**; reports in CI |
| **Tests must pass before merge** | GitHub **branch protection** requires CI `test` job; optional **pre-push** hook runs full suite locally |
| **Lint at build time** | `pnpm build` runs **lint** first (fails build on lint errors) |
| **Lint on commit** | **Husky** + **lint-staged** — ESLint (with fix where safe) + Prettier on staged files |
| **CI build + deploy** | **GitHub Actions** — on PR/push: install → lint → test (coverage) → build; on `main`: deploy to Firebase (Hosting + Functions) |

**Local dev model (serverless without the cloud) — superseded 2026-10-18; the current model is the amendment table at the top of this ADR:**

```text
pnpm dev
  ├─ Vite (web) ──────────► http://localhost:5173
  ├─ Firebase Emulators
  │    ├─ Auth      (9099)
  │    ├─ Firestore (8080)
  │    ├─ Functions (5001)  ← same handler code as production
  │    └─ Hosting   (5000) optional
  └─ Seed script loads fixtures/ (schedule + sample games) into emulator Firestore

External calls in local mode:
  MLB Stats API  → FixtureMlbStatsClient (default) or live if BT_USE_LIVE_MLB=1
  Patreon        → StubEntitlements / fixture webhook payloads
  AI providers   → StubEnrichment or recorded responses
```

**Emulators are not a different codebase** — Functions and Firestore adapters detect `FIRESTORE_EMULATOR_HOST` / emulator env and talk to local instances. Production deploy uses the same artifacts.

**Coverage policy (initial — tune when codebase exists):**

| Scope | Floor (lines) | Notes |
|-------|---------------|-------|
| `packages/domain` | **90%** | Pure logic; highest bar |
| `packages/ports` + adapters | **80%** | Repos, auth verifier, MLB client |
| `functions` handlers/services | **75%** | Integration tests against in-memory ports |
| `web` | **60%** → raise later | Component tests; e2e optional Phase 2 |

CI fails if coverage drops below thresholds (`vitest --coverage`).

**Tooling stack (proposed at scaffold):**

- **pnpm** workspaces monorepo
- **TypeScript** strict
- **ESLint** + **Prettier** (shared config root)
- **Husky** + **lint-staged**
- **Vitest** + **@vitest/coverage-v8** — default test runner for Vite + TypeScript monorepo (still the 2026 greenfield default vs Jest for this stack)
- **React Testing Library** + **user-event** — component tests
- **MSW** — mock HTTP in web + handler tests where useful
- **GitHub Actions** + Firebase deploy action (service account secret)

**Still open:** exact coverage thresholds per package; Playwright e2e in MVP or v3.1; staging project vs preview channels; Codecov vs built-in artifact only.

### ADR-014 — Client state management (accepted)

**Amended 2026-10-19 by [ADR-027](#adr-027--settings-live-on-the-account-accepted-2026-10-19):** settings require sign-in and live on the account. **Amended 2026-10-19 by [ADR-024](#adr-024--client-state-simple-direct-followable-accepted-2026-10-19) and [ADR-023](#adr-023--web-client-spa--installable-pwa-accepted-2026-10-19):** settings use one **Zustand** store; the live stream is the ADR-020 **WebSocket**, not SSE; a service worker now exists (PWA), but it caches the app shell and stored copies only — freshness stays server-declared.

**Decision:** Client state is **five separate concerns**. Only the first one gets a caching library; the other four must not be folded into it.

#### Client state kinds

| Kind | Holds | Home | Authority |
|------|-------|------|-----------|
| **Server read cache** | Schedule day, game document, standings, search results, replay artifacts | **TanStack Query** cache — one entry per BT store document | BT API (ADR-002) |
| **Navigational** | Date, `gamePk`, room/tab, search query | URL via React Router | The route when the view owns it; the host otherwise |
| **Settings** | Favorites, entry room, sort, autoplay, game-row slot, collapse non-favorites | One Zustand store, read **directly** by views; hydrated from the account (ADR-027) | The signed-in user's account; signed out = house defaults (ADR-027) |
| **Session + entitlements** | BT-signed session (Logto sign-in, ADR-019), server-enforced tier | Its own provider — **not** a cache entry | BT server (ADR-004) |
| **Ephemeral view** | Selected pitch, open at-bat, video position, nav drawer, layout `variant` | Local component state, or a prop from the host | The view (the host, for `variant`) |

```text
   BT /api/*  ─────────────►┐
   (authoritative)          │
                            ├──►  server read cache  ──►  views (typed hooks)
   BT WebSocket / poll (S18)►┘      (one entry per            ▲   ▲   ▲
                                    BT document)             │   │   │
   URL (date / gamePk / room) ──────────────────────────────►┘   │   │
   settings store (persisted) ──────────────────────────────────►┘   │
   local view state + host variant ─────────────────────────────────►┘

   session + entitlements ──► views,  and invalidates the read cache on change
```

**Rules:**

1. **One cache entry per BT store document.** Cache identity mirrors the projected **BT store shapes** — one entry per game, per schedule day, per standings date — not per component that happens to fetch. Every view of the same game (header, Live room, a compact pane hosted beside the scoreboard) reads that one entry and moves together. Keys are produced by that resource's descriptor (rule 9), never typed out at a call site.
2. **TanStack Query owns the read cache**, behind a thin BT layer (key factory + typed hooks in `web/src/api/`). Views never build a key and never call `fetch`. Resolves ADR-003's open data-fetching question.
3. **Freshness is server-declared.** Staleness derives from `windowMode` and `fetchedAt` on the payload, not from client constants. An `active`-window game refreshes; a `cache`-window game does not. "Faster live refresh" (FEATURES) is no longer a patron perk: it is the live push every fan gets (S149, ADR-020), and the `fasterLiveRefresh` entitlement is kept only for compatibility (S250; owner, 2026-11-28: "FEATURES says the live push is the faster refresh, and S250's flag stays only for compatibility.").
4. **Push and pull share one cache.** The S18 stream writes into the same key a one-shot read populated. There is no parallel "live game" object — that is exactly what lets a header and a Live room disagree.
5. **Views fetch their own data. Route loaders are not the data layer.** [VISUAL-DESIGN §5](./VISUAL-DESIGN.md) requires a game view hostable outside its own route (compact pane beside an expanded scoreboard), so data belongs to the view keyed by entity. React Router stays declarative.
6. **Settings are read directly by views**, from one persisted store. No presentation-profile layer between settings and views ([VISUAL-DESIGN D11 / §5a](./VISUAL-DESIGN.md#5a-settings-that-change-presentation)). Readable at render, so a view can sort or emphasize without an effect.
7. **Session and entitlements live in their own provider** and **invalidate** server data when they change, rather than being merged into it.
8. **Ephemeral and variant state stay local.** No global store entry for layout variant, drawer, or selected pitch. The host passes `variant` in.
9. **Type-safe end to end, one type source.** See below — non-negotiable.
10. **Follow-and-debug shape.** See below — a reader must be able to answer "where does this data come from and who changed it" by opening one file.

#### Type safety end to end (rule 9)

**One type source.** The types the handler returns are the types the view consumes: shared workspace packages (`@bt/domain`, plus `@bt/mlb-api` for **upstream** payloads only). `web/` already depends on `@bt/domain` and must keep doing so.

| Required | Forbidden |
|----------|-----------|
| Response types are named `<DomainType>Response` aliases of `@bt/domain` types (or the BT store-shape types it exports) — see [response aliases](#response-aliases--the-dto-seam-accepted-2026-09-13) | Hand-written response `interface`s in `web/`, or any client-side copy of a server shape |
| Route → response type declared once and consumed by **both** ends (see [the wire boundary](#the-wire-boundary-accepted)) | A second/parallel typing or validation stack on the client that can drift from the server's |
| Query descriptors that **bind a key to its payload type**, so `useQuery`, `getQueryData`, `setQueryData`, and `invalidateQueries` are all checked against that resource | Raw `["game", id]` string-array keys at call sites; unchecked `setQueryData` writes |
| `strict` TypeScript; no `any` in `web/src/api/` | `: any`, `as any`, `any[]`, or `as unknown as` to make a cache write compile |

**Mechanism:** each resource exports a **TanStack Query `queryOptions()` descriptor** (v5). That helper brands the key with its data type, so a cache write against `gameQuery(gamePk).queryKey` only accepts that game's payload type and a typo'd or wrong-shaped write is a **compile error**, not a runtime surprise. Views and stream handlers pass descriptors around; they never assemble key arrays by hand.

**What the descriptor does and does not prove.** A query descriptor infers its payload type from what `queryFn` *declares* it returns — a static inference, not knowledge of the wire. So the branding buys **internal consistency downstream of that declaration**: a cache entry cannot be read as the wrong type, and a stream handler cannot write a partial object or a raw upstream payload into a key a view reads as a full document. That is the bug class rule 4 depends on. It is **not** validation of what the server actually sent.

#### The wire boundary (accepted)

JSON on the wire is untyped, and that is a limitation of the medium rather than a design choice. The requirement is therefore: **data is typed right up to egress, typed again immediately on ingress, and the type comes from one place.** Runtime verification that the bytes match the type is **explicitly not required**.

**Decision — a typed BT API route contract.** One shared declaration maps each route to its response type (and its error-body type), and **both** ends consume that declaration. Routes are **version-prefixed** (`/api/v1/…`) and the table is **runtime-enumerable** so a spec can be generated from it — see [ADR-015](#adr-015--api-versioning--compatibility-accepted).

| End | Today (unbound) | Target |
|-----|-----------------|--------|
| Egress | `sendJson(res, status, body: unknown)` in `functions/src/handlers/api.ts` erases the type; nothing declares that `/api/games/:pk` returns `GameSnapshot` | `sendJson` is generic over the contract and keyed by route; each route sends through a `to<DomainType>Response` mapping function, so returning a wrong-shaped body **fails the `functions` typecheck** |
| Ingress | `getJson<T>` in [web/src/api/client.ts](../../web/src/api/client.ts) — the caller asserts the type it wants | The fetch helper is keyed by route and *derives* the `<DomainType>Response` type from the contract; call sites pass no type argument |

**Consequence:** exactly **one** unchecked `JSON.parse` → type step exists, inside the single ingress helper — not one per call site. Everything upstream and downstream of the wire is statically bound to the same declaration, so a handler and a view cannot disagree without breaking a typecheck.

**Not doing:** runtime response validation, and therefore **no** schema-first requirement. BT store shapes (S21) stay hand-written TypeScript types; no zod/valibot at the BT API boundary. Upstream MLB payloads keep their parsers in `@bt/mlb-api` — that is a different boundary, where the sender is not ours.

#### Response aliases — the DTO seam (accepted 2026-09-13)

Rule 9's "one type source" holds for today's single first-party client (`web/`), sharing a monorepo with the server. It stops holding the moment the API has a consumer that isn't ours to redeploy in lockstep — a third-party integration, a public API. That isn't planned (CLAUDE.md's product boundaries explicitly drop v2's public playback catalog APIs), but the seam to get there without a rewrite is cheap enough to lay now rather than retrofit later.

**Decision:** every route's response type in the [S26](https://github.com/jakelauer/baseball-theater/issues/158) table is a **named alias**, not the bare domain type — append `Response` to the domain type's name: `GameSnapshotResponse = GameSnapshot`, `ScheduleDayResponse = ScheduleDay`, and likewise for the error-body type. Declared beside the route table in `packages/domain/`, exported, and consumed by both ends — same "one declaration" rule 9 already requires, just named separately from its source.

The handler sends through a matching mapping function, `to<DomainType>Response(value: DomainType): <DomainType>Response`. Today that function is a **passthrough** — the alias is structurally identical to the domain type, so this is not a second, independently-authored shape and does not reopen the drift risk rule 9 forbids. Nothing to keep in sync exists yet.

**What this buys, for the price of one alias and one no-op function per route:** the domain type and the wire type are *named* separately even though they're *shaped* identically today. The day an internal-only reason forces a domain field to be removed, renamed, or reshaped while the wire needs to stay stable — the exact move a real external consumer would need protected — the seam to do it already exists: edit the mapping function to compute the old wire field from the new internal shape, and `<DomainType>Response` never has to change. Without this seam, that move isn't possible without touching the wire contract in the same commit as the internal refactor, because today they would be the same declaration.

**Still one type source, not two:** the alias is derived (`type XResponse = X`), not hand-copied, so there is nothing to maintain until a mapping actually diverges. If that day comes, the divergence lives in one named function, not scattered across handlers — and a mutual-assignability check (the same kind [S29](https://github.com/jakelauer/baseball-theater/issues/161) already uses for its fidelity gate) can keep proving the two stay in sync for as long as they're meant to.

**Not doing:** hand-authoring response shapes that diverge from the domain type today, or building a DTO catalog speculatively. This is a naming and indirection seam, not a parallel type system — that trade only gets made if a real external consumer shows up.

#### Follow-and-debug shape (rule 10)

Debuggability is a stated product-owner requirement, so it is a constraint, not a nicety.

| Rule | Why it helps |
|------|--------------|
| **One file per resource** under `web/src/api/` holding that resource's descriptor, hook, and cache writers | "How does a game load?" has one answer: open `web/src/api/game.ts` |
| **Hooks named for the thing** (`useGame`, `useScheduleDay`), returning the library's own states — not a bespoke wrapper type | Nothing to learn beyond the library; no second abstraction to step through |
| **Every cache write is a named exported function** in that resource file (e.g. `applyLiveGameUpdate`) | Grep the function name to find every writer. No inline `setQueryData` in a component or a stream callback |
| **No indirection layers** — no generic repository/service/facade over the query layer | The stack trace from a view to `fetch` is short and readable |
| **Query devtools enabled in dev builds** | Cache contents, key, freshness, and refetch reason are inspectable |
| ~~**Freshness is visible**, not just internal (`fetchedAt` / `windowMode` already render per D9)~~ **Amended 2026-11-16 (owner): the "Fetched … ago" label goes; a page with an open live WebSocket shows a Live marker instead** (owner, 2026-11-16: *"Remove the fetch label and replace it with a red dot and Live at the bottom of any page that has an active websocket, with the red dot glowing and slowly blinking"*; ratified 2026-11-19 in shell-scoreboard [A13](./visual/shell-scoreboard/amendments/A13.md), built by S148). `fetchedAt` / `windowMode` stay on every payload and in the query devtools | Whether a page is receiving live pushes is visible by looking at it; how old a cached copy is stays in the devtools and the payload |

**Why:** The SPA already hand-rolls `useState` + `useEffect` + `fetch` + a `cancelled` flag per page, which cannot dedupe, cannot patch a loaded entity in place, and gives every new surface a fresh chance to invent its own pattern. Naming the five kinds keeps a server-cache library from swallowing settings and view state (the usual Redux-era failure), and keeps ADR-002's "clients read BT" honest by deriving client cadence from server-declared freshness. TanStack Query also supplies the mechanics the live-data backlog needs anyway: cache writes for push patching, interval + focus/visibility refetch for polling, and request cancellation.

**Consequence:**

- `web/` gains `@tanstack/react-query` (+ devtools as a dev dependency), a query provider, and a typed hook layer; the two existing pages migrate off ad-hoc effects.
- Live delivery (SSE/WebSocket/poll) becomes a **cache writer**, not a second state tree.
- Server response shapes become a **shared contract**: changing a handler's payload without updating `@bt/domain` breaks the web typecheck, which is the intended failure.
- Settings work stays compatible with D11 — the store is a settings store, not a view-model.
- Entitlement-aware refresh has one seam (server policy → query options) instead of tier checks scattered through views.

**Invariants (what later graders check):**

| Invariant | Serves |
|-----------|--------|
| Two mounted views of the same entity update together from a single cache write | Rule 1 |
| A live payload updates the same key a one-shot read used; no second live state | Rule 4 |
| A game update **patches in place** — open at-bat, selected pitch, and video position survive | [VISUAL-DESIGN D7](./VISUAL-DESIGN.md#1-design-goals) |
| No `fetch(` under `web/src/pages/` or `web/src/components/`; reads go through typed hooks | Rule 2 |
| No client constant contradicts `windowMode` | Rule 3, ADR-002 |
| No `presentationProfile` / intermediate settings object | Rule 6, D11 |
| No global store entry for `variant`, drawer, or selected pitch | Rule 8, D10 |
| Response types are imported from `@bt/domain`; no locally declared server-response shapes in `web/` | Rule 9 |
| A wrong-shaped handler response **fails the `functions` typecheck**; no `body: unknown` on success paths | Route contract |
| Ingress call sites pass **no** type argument; exactly one cast, inside the single fetch helper | Route contract |
| No `any` / `as any` / `as unknown as` under `web/src/api/`; no raw key arrays at call sites | Rule 9 |
| A wrong-typed cache write **fails typecheck** (proven by a type-level test, e.g. `@ts-expect-error`) | Rule 9 |
| Each resource has one file under `web/src/api/`; no `setQueryData` outside it | Rule 10 |
| Data layer is testable in jsdom with no network (MSW per ADR-013); CI stays offline | ADR-013 |

**Non-goals (do not drift into these):**

- **No normalized entity graph** / Redux-style store. S21 hands the client pre-projected documents; document-level keys are enough.
- **No mutation or optimistic-update strategy.** At MVP the only client writes are local settings; account writes arrive with ADR-004.
- ~~No offline persistence or service worker~~ — superseded 2026-10-19 by ADR-023: a PWA service worker caches the shell and already-viewed copies; it never decides freshness.
- **No client-side normalization of MLB payloads** — that is the server's job (S21).
- **No replay scrub controller.** Variable-speed replay over ADR-002 replay artifacts is a real future state machine; it is out of scope here, and the cache design must not preclude it.

**Still open:** ~~settings-store mechanism~~ (Zustand — ADR-024); whether entitlement-driven refresh cadence lands with the first slice or waits for ADR-004 auth; React Router vs TanStack Router (unchanged by this ADR — see ADR-003).

### ADR-015 — API versioning & compatibility (accepted)

**Decision:** Four parts, which interlock:

1. **URL path versioning** — every BT API route is `/api/v{n}/…`, starting at **v1**, from the first commit that touches the boundary.
2. **Additive-only within a version** — inside `v1`, add fields/routes/optional params; never remove, rename, retype, or re-mean an existing one.
3. **OpenAPI generated from the route contract** — the [ADR-014](#adr-014--client-state-management-accepted) TypeScript route table is the source; the spec is a **derived artifact**, committed so it can be diffed.
4. **`oasdiff` as a CI gate** — a backward-incompatible diff against the committed baseline fails the build. Bumping to a new version is the sanctioned way to make one.

#### Why versioning *and* additive-only (they are not redundant)

The gate in (4) blocks breaking changes to v1. A gate with no legal exit is a gate that eventually gets disabled, so (1) is that exit: a breaking change is still possible, it just has to announce itself as `/api/v2` while v1 keeps answering. Additive-only is the discipline for ~all day-to-day change; versioning is the rarely-used escape hatch that keeps the discipline honest instead of aspirational.

Additive-only cannot stand alone because some changes are not expressible additively: removing a field that should not have shipped, renaming when the model was wrong, `string` → `number` or nullable → non-nullable, deleting a route, or **changing the meaning of a field while keeping its shape** (which no schema diff can catch). Without an escape hatch each of those is either "never fix it" or "break clients today," and payloads accumulate `plays`, `plays2`, `playsV2Correct` until the response is archaeology.

**Why the prefix ships now, before any second version exists:** versioning cannot be retrofitted without breaking. Once clients call `/api/schedule`, introducing `/api/v1/schedule` *is* a breaking change, and the unversioned path has to live forever as a de facto alias. One path segment today buys the option permanently.

#### What counts as breaking

| Breaking (needs a new version) | Additive (safe within a version) |
|--------------------------------|----------------------------------|
| Removing or renaming a response field or route | Adding a response field |
| Narrowing a type, or nullable → non-nullable | Widening a union, adding an enum member |
| Adding a **required** request parameter | Adding an optional request parameter |
| Changing status codes or error codes for existing conditions | Adding a new route or a new error code for a new condition |
| **Changing the meaning** of an existing field | Documentation, examples, ordering |

The last breaking row is the one tooling cannot detect. It is a review responsibility, called out here so nobody assumes a green `oasdiff` means "not breaking."

#### Client version pinning and deploy skew

Clients pin the version they were built against (the version lives in the route table, so it is compile-time, not a runtime string). Note **which mechanism actually protects a stale client**: additive-only. A browser holding old JS keeps working against a newer v1 server because it ignores fields it does not read — and that is genuinely safe here only because ADR-014 chose **not** to runtime-validate, making the client a tolerant reader by construction.

Versioning only matters at **sunset**. When a version is retired, the backstop is: `Deprecation` and `Sunset` response headers while it is winding down, per-version request logging so retirement is evidence-based rather than hopeful, and **HTTP 426 Upgrade Required** once it is gone, which the SPA turns into the "new version available — reload" affordance already carried in [FEATURES](./FEATURES.md) as *Update / change log UX*.

#### Tooling

| Job | Tool | Note |
|-----|------|------|
| Response schemas from TS types | **`ts-json-schema-generator`** | Actively maintained; works on plain exported types, so it does not dictate domain shapes. `typescript-json-schema` is in maintenance mode and defers to it |
| Assemble paths/operations | Small in-repo emitter | Walks the route table, `$ref`s the generated schemas |
| Breaking-change gate | **`oasdiff`** (`--fail-on ERR`) | Industry default: hundreds of checks, stable change IDs, severities, CLI + GitHub Action; an npm wrapper (`oasdiff-js`) exists for a pnpm repo |

**Rejected:** `ts-oas` — it emits OpenAPI directly but "requires interfaces/types in a specific format," which would let the spec tool dictate the shape of BT product domain types. Backwards.

**Consequence:**

- The ADR-014 route contract must be a **runtime-enumerable table** (`as const`), not only a type, because the emitter walks it. Response types stay bound through a `keyof`-constrained registry, so routes are still statically enforced rather than stringly-keyed.
- The committed spec is a **generated artifact under CI check** — regenerating must be part of the change, and a stale spec fails the build.
- The Hosting rewrite needs no change: `{ "source": "/api/**", "function": "api" }` already covers versioned paths.
- Deleting a version is a deliberate, logged, header-announced event — not a cleanup commit.

**Non-goals:**

- **Date-based version pinning** (Stripe/Shopify style). The gold standard at scale, but it carries a transformer-chain engineering tax that a first-party SPA cannot justify.
- **Header / media-type versioning.** More RESTful, but it breaks the URL-as-cache-key property that Hosting's cacheable GETs want, needs `Vary` discipline, and is undebuggable from a single curl line.
- **Query-param versioning** — an anti-pattern for permanent versioning.
- **Per-field versioning**, runtime response validation (ADR-014), and **multi-version mounting** until a v2 actually exists.

**Still open:** sunset window length once there is a public deploy; where the spec is published (repo artifact only vs a docs surface); whether `oasdiff` runs as the GitHub Action or the npm wrapper.

---

### ADR-016 — Generated client DAL from the OpenAPI spec (accepted)

**Decision:** The web client's data access layer is **generated from the committed OpenAPI spec**, not hand-written against the TypeScript route table. Tooling is `openapi-typescript` (types) plus `openapi-fetch` (a small typed fetch wrapper).

#### Why this changes the ingress rule from ADR-014

[ADR-014](#adr-014--client-state-management-accepted) said data is typed up to egress and typed again on ingress **from one declaration** — the TS route table, imported directly by both ends. [ADR-015](#adr-015--api-versioning--compatibility-accepted) then made the OpenAPI spec a *derived* artifact: committed, diffed by `oasdiff`, and consumed by **nothing**.

That last part is the problem. `oasdiff` compares the spec against its own previous self; it never compares the spec against reality. So if the emitter under-specifies a route — drops a field, gets nullability wrong, widens a union — the spec is quietly wrong, the gate stays green forever, and the error only surfaces when some future non-TS consumer trusts it.

Generating the client from the spec closes that loop. The spec stops being write-only documentation and becomes load-bearing: an under-specified spec now fails the client's typecheck, in CI, on the commit that introduced it.

#### The round-trip, and what it costs

The full path is: TS route table → JSON Schema → OpenAPI → generated TS client types. Every hop can lose fidelity. Unions may widen, branded and template-literal types flatten toward `string`, and `optional` versus `nullable` can blur.

**Guard:** a type-level assertion, checked in CI, that for every route in the table the generated response type and that route's **`<DomainType>Response` alias** are **mutually assignable**. If a hop loses fidelity, that assertion fails at build time rather than the loss being discovered at runtime. This guard is the reason the round-trip is acceptable; without it, this ADR would be trading a real property for a nominal one.

**Amended 2026-09-13 (backlog review):** the comparison target is the **response alias**, not the bare `@bt/domain` type. The two are structurally identical today, so nothing changes in practice — but the wire type is the alias ([ADR-014 §Response aliases](#response-aliases--the-dto-seam-accepted-2026-09-13)), and asserting against the domain type instead would, the day a `to<DomainType>Response` mapping function stops being a passthrough, force the alias back into lockstep with the domain type. That would silently defeat the DTO seam this guard is meant to coexist with. The spec emitter (ADR-015) sources its schemas from the same alias names for the same reason — they are literally the values in the route table.

**Honest accounting of what this buys.** Client and server here are one pnpm monorepo that already share `@bt/domain`, so this does not buy cross-language reuse — the usual reason to generate from a spec. It buys exactly one thing: proof that the spec is faithful. That is worth it because ADR-015 already committed to publishing and gating the spec; an unverified gate is worse than no gate, because it is trusted.

**Consequence:**

- ADR-014's "one declaration" becomes **one source, two hops**: the route table is still the origin, but ingress types arrive via the generated client.
- Generated output is committed, carries an `@generated` banner, and is **never hand-edited**. Regenerating must produce no diff, enforced in CI.
- [S25](https://github.com/jakelauer/baseball-theater/issues/157)'s query descriptors derive payload types from the generated client rather than importing `@bt/domain` directly. **Sequencing amended 2026-09-13 (backlog review):** S25 now ships **before** S29, deriving payload types through the S26 route table's `ApiResponseFor` in the interim — which satisfies ADR-014 rule 9 equally well — and S29 owns swapping those two imports to the generated client when it lands. This ADR describes the end state, not a prerequisite ordering: S29 is a fidelity check on the spec and blocks no product work, while S25 blocks eight stories.
- The tolerant-reader stance ADR-015 depends on is preserved: `openapi-fetch` performs **no runtime validation**.

**Rejected:**

- **Orval** — generates TanStack Query hooks per route, which would overlap and largely gut S25's ownership of the cache layer. The cache policy is a BT decision, not a codegen output.
- **openapi-generator** — the official generator, but it pulls a Java toolchain into a pnpm/Node repo and emits a large, hand-unfriendly client.
- **Generating the server from the spec.** The server stays TypeScript-first; the route table remains the origin. Inverting that would make the spec dictate BT domain shapes, which ADR-015 already rejected when it ruled out `ts-oas`.

**Non-goals:** runtime response validation (still rejected, per ADR-014); generating query hooks; publishing the spec to an external docs surface.

**Still open:** whether a future non-TS consumer ever justifies publishing the spec beyond a repo artifact.

### ADR-017 — Platform: Cloudflare Workers + Neon Postgres (accepted 2026-10-18)

**Supersedes** [ADR-005](#adr-005--hosting--runtime-accepted) (Firebase / GCP). **Amends** ADR-003 (hosting), ADR-006 (data store), ADR-012 (adapter names), ADR-013 (local dev + deploy).

**Decision:** Do not use Firebase at all. The owner, 2026-10-18: *"not doing Firebase at all, and instead doing a combination of Cloudflare-provided functionality and Postgres through Neon."*

| Concern | Service | Notes |
|---------|---------|-------|
| **HTTP API** | **Cloudflare Workers** | Read APIs, Patreon webhooks, auth callbacks, AI endpoints. Handlers stay thin (parse → service → JSON) |
| **Live games** | **Durable Objects** (part of Workers, not a separate choice) | Per in-window game: an ingest object (MLB → Postgres) and hub object(s) (WebSocket viewers) ([ADR-020](#adr-020--live-delivery--cadence-durable-objects-accepted-2026-10-18)) |
| **Cadence trigger** | **Cron Triggers** (1-minute floor) | Reads the schedule and wakes game objects for games entering the ADR-002 window. Sub-minute polling is the game object's alarm |
| **All durable data** | **Neon Postgres** via **Hyperdrive** | One store for everything ([ADR-018](#adr-018--storage-all-bt-data-in-postgres-accepted-2026-10-18)) |
| **Edge cache** | **Cloudflare cache** (+ Tiered Cache) | Graduated freshness ([ADR-021](#adr-021--graduated-cache-freshness-accepted-2026-10-18)). Finished games are served without touching Postgres |
| **Auth** | **Logto Cloud** | Behind identity ports ([ADR-019](#adr-019--identity-logto-behind-identity-ports-accepted-2026-10-18)) |
| **Web app** | **Workers static assets** | Mantine SPA (ADR-003/008); replaces Firebase Hosting and its `/api/**` rewrite |
| **Push notifications** | **Web Push** (VAPID) sent from a Worker | Replaces Firebase Cloud Messaging. Owner, 2026-10-18: *"Keep push notifications"* |
| **Secrets** | **Worker secrets** (`wrangler secret`) | Patreon client secret, encryption keys, Logto app secret, AI keys — never in repo |

**Why:**

- **Cost shape:** Workers Paid is a $5 floor with no egress charge on MLB fetches (the largest Firebase line in §2). Durable Objects, Cron and Hyperdrive fit inside its included usage at BT scale. The edge cache is **Workers Cache** (owner, 2026-10-30: "Workers cache"; S47): with it on, every request counts at the Workers request rate, static assets included, in exchange for ADR-021's tiered edge cache answering before the Worker runs.
- **Live UX:** a Durable Object is Cloudflare's native per-game state + WebSocket primitive; it is the BT-mediated hub CLAUDE.md asks for, without Firestore read amplification.
- **Querying game data:** Postgres JSONB with GIN indexes answers ad-hoc questions across large game blobs; Firestore cannot.
- **Auth:** Firebase Auth has no native passkeys, which already conflicted with ADR-004.

**Rough monthly cost (verify before relying on it):** in season ~$16–34 at 10k MAU (Workers $5 + Neon ~$11–29 + Logto free); off-season ~$8–15. Logto token overage adds ~$10 at 25k MAU and ~$60 at 50k MAU.

**Consequence:**

- The Firestore adapter from S7 (`functions/src/adapters/firestore/`) is **deleted**, not kept as a second adapter. Owner, 2026-10-18: *"Delete the adapter code."* Along with it go `firebase.json`, the Firebase dependencies, and the emulator workflow (S9 as written).
- `functions/src/local-server.ts` (Node `http`) becomes a Worker entry point; services and handlers carry over.
- Three vendors (Cloudflare, Neon, Logto), each behind ports.

**Rejected:** D1 (2 MB row / 10 GB database limits, weak for ad-hoc blob queries); D1 + Postgres split (owner chose one store); MongoDB Atlas (needs a self-run connection-gateway Durable Object; Flex jumps to ~$57/mo past 5 GB); PlanetScale Postgres ($5–10 flat, always on — the fallback if Neon's wake-up delay ever hurts; switching is an adapter-config change behind Hyperdrive).

**Still open:** environments (preview / staging / prod); IaC (wrangler config only vs Terraform); Neon and Durable Object region (default: us-east, near MLB and most users).

**Note 2026-11-24 (issue #532; owner, asked whether to turn on Cloudflare Smart Placement: "Yes, both environments (Recommended)"):** the staging and production Workers deploy with **Smart Placement** (`"placement": { "mode": "smart" }` in `wrangler.jsonc`'s `env.staging` and `env.production`). Without it a request ran in the data center that received it, and staging, run from Seattle against Neon in us-east-2, paid about 70 ms per Postgres round trip, so a cold 15-game digest spent most of its ~9 s waiting on the database. Smart Placement moves only the Worker's **fetch handler** near the back end it calls; Cloudflare may take up to 15 minutes after a deploy to analyse it. It does not move the cron's scheduled handler or the Durable Objects (each object lives where it was first created), and static assets are still served from the location nearest the fan. The setting sits on each env, not top-level, since Wrangler lets an env inherit a top-level `placement`: local `wrangler dev` and pull-request previews keep the default, as a preview's short-lived Worker sees too little traffic for the analysis to settle. `functions/src/deploy/bootstrap.test.ts` pins it.

### ADR-018 — Storage: all BT data in Postgres (accepted 2026-10-18)

**Supersedes** [ADR-006](#adr-006--data-stores-accepted-narrowed) (Firestore).

**Decision:** **Neon Postgres is the only durable store.** Owner, 2026-10-18: *"we want to do all of our storage in Postgres, not split across any other providing option."* No D1, KV, or R2 for BT data.

| Shape | Use |
|-------|-----|
| **Typed, indexed tables** | Schedule, game headers, users, identity links, entitlements, Patreon links, favorites, and per-game stat tables for predictable questions (e.g. `player_game_stats(game_pk, player_id, at_bats, …)` indexed on `(player_id, at_bats)`) |
| **JSONB documents** | Full game projections (`packages/domain/src/store.ts` documents), replay / diffPatch artifacts (S22). Read whole by `gamePk`; processing happens in business logic |
| **GIN indexes on JSONB** | Ad-hoc questions nobody planned for. A question that becomes routine is promoted to a typed column/table — the same "unmodeled → typed" loop as `pnpm mlb:scan-drift` |

**Rules:**

- Access only through repository ports (`ScheduleRepository`, `GameRepository`, `UserRepository`, `GameProjectionRepository`, replay store); a Postgres adapter under `functions/src/adapters/`.
- Workers reach Postgres through **Hyperdrive** (pooled connections); connections scale with games, not users.
- **One shared repository test suite** runs against the in-memory adapters and the Postgres adapter, so the two cannot drift.
- Durable Object storage holds only transient live state and alarm bookkeeping; a game object reloads from Postgres after eviction.
- Patreon refresh tokens are stored **encrypted** (key in Worker secrets).
- Design keeps Postgres idle outside live windows (edge cache + signed sessions), so Neon can scale to zero.

**Schema and migrations:** **Drizzle** — tables defined in TypeScript under `functions/src/adapters/postgres/`, SQL migrations generated by `drizzle-kit` and committed; the same schema runs on Neon, Hyperdrive and PGlite (owner, 2026-10-18: "Drizzle").

**Amended 2026-10-28 (owner): personal data downloads live in R2.** Asked whether ADR-018 should allow R2 for data downloads, as [ADR-028](#adr-028--personal-data-one-inventory-and-deletion-reaches-all-of-it-accepted-2026-10-23) plans (owner, 2026-10-27: *"The download should be hosted in R2 with an expiration (ideally a bucket age-out policy of 14 days)."*), the owner answered: *"Yes, amend ADR-018"*. The one exception to "No D1, KV, or R2 for BT data": the stored file a user downloads of their own data, behind the `ExportStore` port, aged out by an R2 bucket lifecycle rule after 14 days and deleted with the account. The records that file is made from stay in Postgres; nothing else moves to R2.

**Still open:** retention for old replay artifacts.

### ADR-019 — Identity: Logto behind identity ports (accepted 2026-10-18)

**Amends** [ADR-004](#adr-004--identity--patronage-accepted): Logto replaces Firebase Auth. Everything else in ADR-004 stands — Patreon is a linked account for tier, never login; payments stay on Patreon; entitlements are server-enforced.

**Decision:**

- **Logto Cloud** handles sign-in: **email** (passwordless) at launch, social sign-in optional later. **No passkeys at launch** — owner, 2026-10-18: *"No passkeys at launch."* Passkeys need Logto Pro (~$24/mo); revisit as a plan change, not a code change.
- **Logto is identity only.** Roles and entitlements live in BT, not Logto RBAC (a paid add-on).
- **BT owns the user ID.** `UserRepository` links `(provider, subject)` → BT `uid`; nothing keys on Logto's ID.
- **BT issues its own signed session** after Logto sign-in, carrying `uid`, role, and entitlements. Ordinary requests touch neither Logto nor Postgres, and Logto token use stays near one per sign-in (inside the free 50k/month).
- **Ports:** `IdentityProvider` (grows from `AuthVerifier`: completes sign-in, returns `{ provider, subject, email, emailVerified }`), a minimal `IdentityAdmin` (list / disable / delete), and a web `AuthClient` (`signIn` / `signOut` / `getSession` / `onChange`) — the only code that imports Logto's SDK. `LocalAuthVerifier` stays the local/CI default.
- **Patreon linking stays BT code** (OAuth + webhooks, per ADR-004). Logto's built-in Patreon connector is not used as a login method.
- **Sign-in email** goes through Logto's email connector (resolves ADR-004's "email delivery in prod"): a one-time code, plus a link in the same email if Logto supports both.

**Switching cost (by design):** a new `IdentityProvider` adapter; users sign in once by email; social logins relink by verified email.

**Email sign-in (owner, 2026-10-18):** *"Code if I have to choose, both if possible in a single email"* — a one-time code, plus a link in the same email if Logto supports it.

**Still open:** whether Logto can send code and link in one email (verify when the sign-in design story is sliced); Patreon-link UX inside Logto's flow vs BT's settings page.

#### Proposed amendment to ADR-019 (2026-12-01, S256): supporters' payments move from Patreon to Polar

**Status:** proposed. Drafted by S256 from the owner's answers; accepting it is the owner's decision, and nothing about payments is built until the owner accepts it, in a story of its own. Research behind it: `docs/v3/SUPPORT-MODEL.md` (how supporters fund BT) and `docs/v3/PAYMENTS-RESEARCH.md` (which provider), both research, not legal, tax or financial advice.

**What it changes in ADR-004, as amended by ADR-019:**

- **Payments / membership funding** no longer *"Remain on Patreon"* (ADR-004), and payments no longer *"stay on Patreon"* (ADR-019 above): they move to **Polar**, which the owner chose on 2026-12-01: *"Mmk, then yes, go with Polar"*. Polar's Starter plan (5% + 50¢ a payment) first, its Pro plan ($20 a month, 3.8% + 40¢) once revenue passes about $441–$909 a month (PAYMENTS-RESEARCH, Fees).
- **Merchant of record: Polar, not BT.** Polar sells to the supporter in its own name and collects and files US sales tax and EU VAT; BT registers for and files neither, and reports Polar's payouts as income.
- **What supporters buy:** one membership, monthly or yearly (owner, 2026-11-29: *"One membership"*), whose perks are only BT's own work, and a superfan upgrade, its shape and price still open (owner, 2026-12-01: *"Ditch the pure tip, but add a superfan upgrade which grants access to the Baseball Theater superfan Discord (and will grant AI credits if/when they exist - this should be documented with any related stories as well)"*), whose superfans' *"feature requests and questions will get priority for evaluation. That doesn't mean it's a guarantee that we'll make whatever they want"* (owner, 2026-12-01); no tip, which Polar's acceptable-use policy bans. So product gates no longer *"carry v2"* (Backer → Pro → Star → Premium): v2's four tiers retire, and `PatronTier`, `entitlementsForTier` and S215's staging override are reshaped in the stories SUPPORT-MODEL's What follows lists.
- **How a payment reaches BT's entitlements:** Polar's webhooks (Standard Webhooks: an HMAC-SHA256 that Web Crypto verifies inside the Worker) reach a BT endpoint in place of Patreon's; BT drops an event whose `webhook-id` it has already applied, then reads the customer's current state from Polar (its customer state, looked up by BT's own user id as Polar's external id) and writes the `entitlements` row from it, versioned so a late, older event never undoes a newer one. So ADR-022's *"Patreon webhooks: dedupe on Patreon's event ID, and set the tier rather than adjust it"* becomes Polar's: dedupe on `webhook-id`, and set the membership state rather than adjust it. Entitlements stay server-enforced, and Logto stays identity only.
- **AI credits, if they are ever built:** the balance lives in BT's own Postgres ledger, and Polar is only the checkout, tax and subscription rail (the coordinator's reading of the owner's *"ok, so about managing tokens internally - I assume Polar can do webhooks or something to tell you if the amount changed for some reason internally"*, 2026-12-01, not an explicit owner choice).
- **Personal data:** Polar's customer and subscription ids and the membership's status join ADR-028's inventory and the classification manifest (`functions/src/services/data-classification.ts`); the card and the billing address stay at Polar.

**What it leaves to S259:** former Patreon backers: whether a former backer links Patreon once so BT can read the level they had, what they get for it (membership for a time, under the model the owner chose), and what becomes of ADR-004's Patreon link, its stored refresh token and its webhooks once no tier is read from Patreon.

**Not decided here:** prices; whether the superfan upgrade is a second plan, an add-on to the membership or a one-off purchase; and Polar's written answers to the questions in PAYMENTS-RESEARCH (Written questions for Polar's support). Polar's acceptable-use policy lists Discord server access as acceptable and Polar has a built-in Discord Invite benefit (both read by the coordinator on 2026-12-01), so the superfan Discord access is sellable; what remains is which product shape carries it, since the same policy bans "community access" without defining it.

#### Proposed amendment to ADR-019 (2026-12-04, S259): the Patreon link is one lookup

**Status:** proposed. Drafted by S259 (its AC 6a); accepting it is the owner's decision, and S259 builds nothing until the owner accepts it.

**Why:** ADR-004, as amended by ADR-019 above (*"Patreon linking stays BT code (OAuth + webhooks, per ADR-004)"*; ADR-004's **Tiers without re-auth**: a refresh token stored server-side, access tokens refreshed without the user, campaign webhooks setting entitlements), describes a permanent link that keeps Patreon access. The owner asked for something narrower on 2026-11-28: *"I probably will want to just retire all Patreon tiers, but include the patreon connector to figure out what backer level the person was and give them a great deal or an automatic backer status on the new tiers"*; asked that day whether to add the full Patreon connector (OAuth, pledge webhooks setting tiers, Unlink), he answered *"Not yet"*. Standings-search-settings A11 (ratified 2026-12-03) draws that narrow link, with no Patreon action after the check (*"Both go (Recommended)"*).

**What it changes in ADR-004, as amended by ADR-019:**

- **The Patreon link is one lookup.** A signed-in fan starts it from Settings; BT sends them to Patreon's OAuth asking only the `identity` scope, with a `state` BT signs, binds to the fan's session and lets expire; on their return BT exchanges the code, reads the fan's identity and membership of BT's campaign once (and that one member with the creator's token, `/api/oauth2/v2/members/{id}`, when the fan's own token doesn't show their support), then discards the tokens.
- **No Patreon token is stored and nothing stays linked.** ADR-004's stored refresh token and the note ADR-019 left in ADR-004, *"Patreon refresh tokens are stored encrypted in Postgres"*, no longer apply, and there is no Patreon webhook route and no scheduled read of a fan's Patreon, until a story builds the full connector. So when an account is deleted, BT holds no Patreon access to revoke.
- **What BT keeps is the claim.** For a backer it finds, BT keeps the Patreon user id on the account, the lifetime support, the tier shown, when it was claimed and when the membership it gives ends, and a keyed hash of the Patreon user id that outlives the account (owner, 2026-12-03: *"Yes, kept for good (Recommended)"*), so one Patreon account is thanked once. Entitlements stay server-enforced, and who is a member is S299's rule.

**Not decided here:** the full connector (pledge webhooks, a tier that follows Patreon month to month, Unlink, "Manage on Patreon"), which stays *"Not yet"*; and payments, which S256's proposed amendment above covers.

### ADR-020 — Live delivery & cadence: Durable Objects (accepted 2026-10-18)

**Narrows** ADR-002 ("transport to clients" was not decided), ADR-014's open transport question, and S18's SSE/WebSocket port.

**Decision — two layers of Durable Objects per in-window game:**

```text
Cron (1 min) ──ensure running──► game-ingest:<gamePk>      polls MLB on its alarm
                                    │ 1. write Postgres (versioned, ADR-022)
                                    │ 2. publish(update) to every registered hub
                                    ▼
                                 game-hub:<gamePk>:<region>   one by default; regional only if needed
                                    │ broadcast (hibernated WebSockets, one-way)
                                    ▼
                                 viewers
```

- **Ingest object** (`game-ingest:${gamePk}`, one per in-window game): polls MLB on its alarm, writes the projection to Postgres, **then** publishes to that game's hubs. Write first, publish second, so viewers never see an unsaved update. It owns MLB → Postgres only.
- **Hub objects** (`game-hub:${gamePk}:${region}`): hold viewer WebSockets and broadcast what ingest publishes. **One hub per game by default.** Owner, 2026-10-18: *"I don’t think we think those need to be split, except maybe regionally, for speed reasons."* Regional hubs are added by changing the Worker's routing rule (`request.cf.continent` / region → hub name + location hint); clients don't change.
- **Objects talk by direct RPC** (`env.GAME_HUB.get(id).publish(update)`); ingest and the default hub share a location hint, so the hop is a few ms.
- **Hub registration is a lease.** A hub registers with its game's ingest object when its first viewer connects, renews periodically, and unregisters when its last viewer leaves. Ingest keeps the registry in its storage and drops hubs whose lease expires or whose publishes keep failing.
- **WebSockets only for games still in the ADR-002 active window.** Finished and older games are cached HTTP (ADR-021). At window end ingest publishes the final state, hubs close their sockets, and alarms stop.
- **One-way:** viewers send nothing over the socket (Cloudflare auto-answers pings); any user action is an ordinary HTTP API call. Owner, 2026-10-18: *"I don’t think they would need to send anything to like over that connection."*
- **WebSocket Hibernation API**, so a hub with idle viewers is not billed duration.
- Ports: the ingest service (the S16 cadence loop) and `LiveGameHub` stay separate adapters.

**Recovery — every layer rebuilds from Postgres, the source of truth:**

| Layer | Fails how | Recovers by |
|-------|-----------|-------------|
| **Ingest** | Crash / eviction / deploy | Its persisted alarm restarts it; the cron's idempotent "ensure running" call is the backstop. State (`lastChangedAt`, last version, hub registry) is in its storage |
| **Hub** | Crash / eviction / deploy (drops its sockets) | Viewers reconnect to the same name; the fresh hub re-registers with ingest and loads the latest state from Postgres to send on connect. If ingest is down, hubs go quiet until it returns |
| **Client** | Socket dropped | Reconnect with backoff + jitter, passing its last version in the URL (`?since=<version>`); the hub sends full state if it is behind. A skipped version → fetch full state over HTTP. Repeated failure → fall back to short-polling the cached endpoint. Also reconnect on tab-visible / network-online |

Calls between objects retry on errors flagged `retryable`. Every deploy restarts every object, so the reconnect path is exercised routinely, not just on rare failures.

**Why:** expected peak is hundreds of viewers per game, far inside one hub's capacity; the split keeps MLB polling independent of viewer fan-out; within Workers Paid included usage (~$0 extra).

**Amended 2026-11-16 (owner): the scoreboard gets a live connection too.** Owner, told the scoreboard only re-fetched its day: *"the scoreboard should have a live connection"*; asked when it connects: *"While a game is live"* (only on a day with a game in its live window, from 2 hours before first pitch to 3 hours after the game, the rule game pages use); asked whether through one socket per day or one per live game: *"One socket per day"*. So a third object, `day-hub:${date}`, holds the scoreboard's viewers for one date: the day hub leases from each in-window game's ingest object of its date (re-checked on renewal, so later games join), on a game's update the day hub reads its day (the stored day joined to each game's one stored state, which a single switch feeds from the live feed while the game is in its window and from MLB's schedule otherwise, S150) and pushes that day's scoreboard over one hibernated, one-way WebSocket. Versioned and applied only if newer (ADR-022); recovery as for a game hub. S150 and S149 build it.

**Note 2026-11-25 (S220, from issue #538): how far the objects and the cron sit from the database.** Smart Placement (issue #532) moves only the fetch handler near Neon (us-east-2); Durable Objects and the cron run where they are, and each Postgres query pays the distance (staging measured about 70 ms a round trip from far away). So every database scope of an ingest object's alarm or call, a game hub's call, a day hub's call or alarm, and each cron job (ingest start-up, the month refresh, the 7-day re-check, the owed purges) logs one structured line, `event: "db-round-trips"`, with its `kind` (`ingest`, `hub`, `day-hub`, `cron`), its `job`, and the number of database round trips it made with their total and largest time in ms, counted by one wrapper on the connection (`inDatabaseScope`); a request's scope logs nothing. Read them with `wrangler tail` or in Workers Logs, filtered by `kind`. Staging creates each ingest object with a `locationHint` (`BT_INGEST_LOCATION_HINT`, `enam`, set in staging's vars only; both callers, the cron and the hubs' lease, get the object through `gameIngestStub`) and sets `placement.hint` to `enam` (the Cloudflare region holding Neon's us-east-2; the hint takes only Cloudflare's region codes, and `aws:us-east-2`, first written here, was refused at upload: issue #629), which with Smart Placement seeds the placement rather than pinning it (that would be mode `targeted` with a region) and is expected to bring the cron near the database, as its `cron` lines will show; production carries neither. A hint counts only when an object is first created, so games already in their window keep their place. Production takes the hints only through a later change the owner approves once staging's numbers, compared with production's, show they help.

### ADR-021 — Graduated cache freshness (accepted 2026-10-18)

**Narrows** ADR-002's open "TTL / when refresh-on-read fires".

**Decision:** Outside the live window, how long a game (or schedule) is cached grows with how long it has gone unchanged. Owner, 2026-10-18: *"a graduated exponential cache duration, where each fetch that sees no changes increases the cache duration … with a max cap and or a like max increase cap."*

- **Rule:** cache lifetime = `f(now − lastChangedAt)`, with a floor and a cap. Starting ladder (tunable): 10m → 15m → 30m → 2h → 10h → 24h → 48h cap. A detected change resets `lastChangedAt`, so the lifetime falls back to the floor.
- **One pure function** in `packages/domain` (next to the window logic), unit-tested for the steps, reset, and cap.
- **Applied twice:** the edge `s-maxage` (how often a request reaches the Worker) and the MLB refresh-on-read (whether the Worker asks MLB again).
- **`stale-while-revalidate`** so viewers never wait on a refresh; **Tiered Cache** so a miss checks other data centers first.
- **The cap is the staleness guarantee** for late MLB scoring corrections; ingest may also purge a game it knows changed.
- **Amended 2026-11-13 — standings only:** standings keep the graduated lifetime but not the 48h cap; their cap is 30 days (owner, 2026-11-13: *"Make an exception for standings. They should still use the graduated thing, but make it an exception for the 48h cap. Increase the cap to 30 days."*). The ladder carries on past 48h for them (S139), in the edge's `s-maxage` only, never a long browser `max-age`, which couldn't be purged. Games and schedules keep the 48h cap unless a reason is stated (the 2026-11-23 amendment below).
- **Amended 2026-11-23: a hard cap of 30 days; 48h stays the default.** Owner, 2026-11-23, while B399 (#399, the slow month calendar) was being fixed: *"48 hours would be long enough if we have the CRON shorter than that"*, then *"we should increase the ADR-021 cap to 30 days though, but require a reason for it to exceed 48 hours."*
    - Every lifetime still stops at 48h unless a reason is stated for going longer. The longest any lifetime may be is 30 days.
    - The owner's example of a reason: a scheduled refresh that runs more often than every 48h.
    - Past 48h, the cap's staleness guarantee weakens. A cached answer is then only as fresh as the stated reason keeps it.
    - **Exception to the 30-day cap: a past calendar year's schedule months.** A month answer for a month before MLB's today's year may be kept at the edge as long as the edge allows. Owner, 2026-11-23: *"Oh, also - schedule months from past years should be cached for an entire year. The cron should include the whole schedule (past and future) for the current calendar year (the entire year)."*, then *"in fact, for prior years, I'd make the cache as long as possible, like 100 years"*.
        - The reason a lifetime past 48h needs is the owner's direction: a finished year's schedule no longer changes.
        - The lifetime is in `s-maxage` only, never a long browser `max-age`, as the standings amendment says.
        - Its value is 2,147,483,647 s (2^31−1, about 68 years), not 100 years (3,155,760,000 s). That is the largest value every 32-bit signed parser accepts. RFC 9111 has a cache treat anything larger as 2^31.
        - Corrections still reach fans, because the long lifetime is given only to a URL that names its own content: the month answer's content hash, which the client learns from a short-lived versions answer. A backfill's correction, or a new field, changes the hash and so the URL. A month asked for without its version keeps the ladder.
        - The current year's and next year's months keep the 48h cap, kept fresh by a refresh every ~6h.
        - For those in-window months, refresh-on-read follows the refresh's record of when each month was last checked, not the ladder: a month is asked of MLB on read only when that record is older than the refresh's interval plus a margin.
        - S194 builds all of this.
- **Amended 2026-11-24: the edge is the read cache for past data, and the cron owns its freshness.** Owner, 2026-11-24, first: *"when I was talking about caching, I meant we should set headers that will be respected by the cloudflare edge cache"*; then, after we found that a past day still paid an MLB call on an edge-cache miss: *"Yes, I agree, that's how it should work. 99.9% of the time, viewing past days will be serving unchanging data. I can't think of any reason for that data to change besides historical stat changes, which are quite rare. I was hoping that the 6hrly cron job would result in both a fresh set of data AND an updated edge cache"*.
    - **Past, finished data:** a stored schedule day, game or day digest whose date is before MLB's today, out of the live window (`windowMode: "cache"`) and settled (every game final, postponed or cancelled, or moved to another day, such as a suspended game resumed later). A digest counts only when every one of its games was read; a partial one keeps the floor lifetime. Today's and future days are untouched: they keep refresh-on-read and the ladder.
    - **No refresh on read.** The Worker serves such data from Postgres and never asks MLB on a read; it asks MLB on read only for data it doesn't hold at all. The "applied twice" rule above no longer applies its second half (refresh-on-read) to it. Its freshness is the cron's (ADR-002): S194's six-hourly month refresh re-checks each day's schedule of the current and next year, game ingest covers a game's live window, and a re-check of each finished game's full detail (its feed and its highlight clips) runs for the 7 days after it was played, about every 6 h. Owner, 2026-11-24, asked how game detail should stay fresh, chose *"Cron re-checks recent games (Recommended)"*: *"The cron also re-ingests each game's full detail for recently finished days (e.g. the last 7 days, when corrections actually happen), and purges the edge copy only when something changed"*. A correction MLB makes to a game, and so to its day's digest, more than 7 days after it was played is never picked up.
    - **Long edge lifetimes.** Such a response carries `s-maxage` at the 30-day hard cap (the reason the 2026-11-23 amendment asks for: the cron re-checks a day of the current year every ~6 h and purges it on change; a day of an earlier year, outside S194's refresh, is not re-checked at all) and a long `stale-while-revalidate`, plus a short browser `max-age`, never a long one, since a browser's copy can't be purged. Today, live and other in-window responses keep the ladder.
    - **Purged on change.** When any writer (the cron, or a read's own write such as `?refresh=1`) stores a real change (a new version, ADR-022) to such a day or game, it purges that URL's edge copy in every data center (day, digest and game URLs), through a port with a Cloudflare adapter (ADR-012), at most 30 URLs per purge request. A day or game stored for the first time counts as a change. An unchanged re-check purges nothing. A browser that already holds the copy keeps it for up to its one-hour `max-age`. Without the purge credentials the Worker logs and purges nothing, and a correction then waits out the edge lifetime.
    - S212 builds this.

**Why:** finished games stop costing MLB calls and Postgres reads within hours, without a fixed "forever" TTL that would hide corrections. The long lifetimes are a past year's schedule month at a URL naming its exact content (the 2026-11-23 amendment), so a correction is a new URL, and a past, finished day, game or digest, which the cron purges from the edge when it changes (the 2026-11-24 amendment).

### ADR-022 — Idempotent updates (accepted 2026-10-18)

**Decision:** No part of the live path has to care whether an update arrives twice or out of order. Owner, 2026-10-18: *"I don't want to be having to care about sending the same update twice. I want that to be no issue."*

- **Every update carries a monotonic per-game `version`**, and every consumer keeps the highest version it has applied and **applies only if newer**:

| Layer | Mechanism | A duplicate / stale update does |
|-------|-----------|---------------------------------|
| Postgres | `INSERT … ON CONFLICT (game_pk) DO UPDATE … WHERE excluded.version > games.version` | Nothing (zero rows) |
| Ingest → hub `publish` | Hub keeps `lastVersion`; ignores `≤` | Nothing |
| Hub → viewers | Broadcasts only versions newer than its last | Never sent |
| Client cache (TanStack Query) | Applies only if `version > cachedVersion` | Ignored |
| Reconnect `?since=` | Full state if behind, otherwise nothing | Nothing |

- **Send states, not commands.** "The game at version N" is safe to apply twice; "add a run" is not. Patches, if used, name their base version; a mismatch fetches full state.
- **Versions** come from the conditional write (a counter) or MLB's feed timestamp (`metaData.timeStamp`); "no change" is a content-hash comparison, so an unchanged poll creates no version.
- **One writer per game** (Cloudflare runs at most one instance per object name); the conditional write still protects against a slip.
- **Side effects get a dedupe record:**
  - Push notifications: insert `(gamePk, event, userId)` under a unique constraint before sending; a conflict means already sent.
  - Patreon webhooks: dedupe on Patreon's event ID, and set the tier rather than adjust it.
  - AI enrichment: keyed by `(gamePk, version)`, so a retry reuses the result.
- **Proof:** the apply-if-newer rule is a pure function in `packages/domain`, tested by feeding duplicated and shuffled updates and asserting the same final state.

**Note 2026-11-24 (S216): an on-read refresh answers from the data it formed and writes after the response.** When a read of a day, a game or a digest refreshes from MLB (an out-of-window `cache` refresh; an active game's writes stay with its ingest object, which still writes Postgres before it publishes, ADR-020), it answers from the snapshot it stamped and the rows the game-state switch stored, never reading back what it just wrote. The answer never carries a version the store hasn't accepted: the writes that carry its version (the state row, then the snapshot, version-guarded and batched per day) stay awaited before the answer, and a write a newer stored version refuses is reported by the write itself, and only then is the stored row read and answered. Only writes that carry no version of the answer (the projections, the request's one edge purge, a late playMetrics write) run after the response, through the `BackgroundWork` port (the Worker's `ctx.waitUntil`, inside the request's database scope); a deferred write a newer version refuses is logged and dropped. A cold 15-game digest went from 144 database round trips to at most 9, 7 of them before it answers (the owner, 2026-11-24: *"Perhaps we're storing stuff in our DB, then fetching it, before returning it (as opposed to forming the data to be stored and returning it while we store it)?"*).

**Note 2026-11-28 (B577): a digest's read waits only for what it ranks with.** A game the digest's batch fetches is asked only its feed, content and GraphQL content before the answer (a Worker holds six connections at once and queues the rest, so a cold day's other asks held the answer for seconds); its playMetrics, uniforms, rule settings and player of the game are asked after the response by the request that ran its fetch, each within 15 s, and stored as its next version (for a past, finished game that write purges its day's digest at the edge, so the next read re-ranks with the playMetrics). A stale stored game keeps its stored playMetrics until then. The game read still answers with them, as S216 above describes.

### ADR-023 — Web client: SPA + installable PWA (accepted 2026-10-19)

**Amends** [ADR-003](#adr-003--client-delivery-accepted) (SSR stays out, with a measured trigger) and reverses the "PWA dropped for MVP" decision in [FEATURES](./FEATURES.md) and [ADR-014](#adr-014--client-state-management-accepted)'s non-goals. Owner, 2026-10-19: *"I'm interested in having it be a PWA though"*; scope *"definitely install + fast shell, but if it can fetch in the background, offline might be nice"*; timing **at launch**; install UX **a quiet prompt in Settings**.

**SSR — stay a SPA.** Current guidance (late 2026) from the React team is to start new apps on a framework (Next.js, React Router framework mode, TanStack Start) with server rendering and Server Components, and all three run on Workers. For BT that buys a faster first paint on slow phones and link previews / indexing for free, and costs hydration, a server/client split in every component, a loader-based data model that conflicts with ADR-014 rule 5, and caching complexity. BT is an app-like live viewer whose screens are mostly personal or updating, so:

- **Link previews:** the Worker injects per-route Open Graph tags into `index.html` as it serves it (`HTMLRewriter`) — no app-wide SSR.
- **First paint:** the service worker serves the cached shell on repeat visits; the shell may also be prerendered at build time.
- **Trigger to revisit:** a page misses its ADR-026 LCP budget and code-splitting does not fix it.

**PWA (at launch):**

| Piece | Decision |
|-------|----------|
| Install | Web app manifest, icons from the BT mark (VISUAL-DESIGN favicon rule — not a team logo), `display: standalone`. A quiet **Install app** row in Settings plus the browser's own prompt; no pop-ups or banners |
| Service worker | Registered at **scope `/`** so later Web Push attaches to it without migration. Built with `vite-plugin-pwa` (Workbox) |
| App shell | Precached (HTML, JS, CSS, fonts, icons); a new build is picked up by the update flow below, never served stale forever |
| Data | **Not** owned by the service worker. Freshness stays server-declared (ADR-014 rule 3, ADR-021); live updates stay on the WebSocket (ADR-020). The worker stores the latest copy it was given and never decides what is current |
| Offline reading | Anything already viewed stays readable offline, marked with its age; on open (and on any background wake) the app prefetches today's scoreboard and favorite teams' games. Offline copies obey Hide Scores exactly like live views |
| Background refresh | Opportunistic only: Periodic Background Sync where the browser offers it (Chromium, installed); a push (when notifications ship) may pre-cache the game it is about. iOS has no silent push — every push shows a notification |
| Updates | A new service worker waits, and the app shows an "update available" notice; this is where S28's stale-client upgrade lands |
| Standalone chrome | Safe-area insets, status-bar color, offline state, install row and update notice need design amendments to the ratified surfaces (rule 18) before they are built |

**Notifications stay Later** (FEATURES), but depend on this: background push needs a service worker everywhere, and on iPhone/iPad only an installed PWA receives push at all. Owner, 2026-10-19: *"Notifications can be later but IIRC it has to be a PWA for them to work in the background."*

**Still open:** React Router vs TanStack Router (unchanged); whether the shell is prerendered at build time (decide from ADR-026 measurements).

### ADR-024 — Client state: simple, direct, followable (accepted 2026-10-19)

**Narrows** [ADR-014](#adr-014--client-state-management-accepted) (its "settings-store mechanism" open question) and updates its transport to ADR-020. Owner, 2026-10-19: *"something intuitive that doesn't so fundamentally change the code that you can't understand anything. Like attribute based systems are hard bc you can't follow the code easily, you can't go to the definition to see how it is used. I like simple direct ones."*

- **Test:** from any value a view renders, go-to-definition reaches where it comes from and who writes it. A mechanism that breaks that is rejected.
- **Server data:** TanStack Query, only through named typed hooks (`useGame(gamePk)`) and `queryOptions()` descriptors in `web/src/api/` (ADR-014 rules 2, 9, 10).
- **Settings:** one **Zustand** store, read with a plain hook (`useSettings()`) and written through plain named functions. Persisted to the browser.
- **Session:** its own provider (ADR-014 rule 7).
- **Everything else:** `useState` and props.
- **Rejected:** MobX and other proxy/observable stores, signals, decorator- or attribute-driven reactivity, Redux-style action/reducer indirection, context used as a global store. `experimentalDecorators` comes out of `tsconfig.base.json` (nothing uses it).
- **Live transport:** the hub WebSocket (ADR-020) writes into the same cache entry through the resource's named cache writer, apply-if-newer (ADR-022). ADR-014's "SSE" wording is superseded.

### ADR-025 — Code that stays understandable: comments and one implementation (accepted 2026-10-19)

Owner, 2026-10-19: *"I prioritize intuitive code that is highly maintainable, and what I'm wary of with AI coding is replicating the same code in many places as agents solve individualized problems."*

**Comments.** Owner: *"Code must have outstanding comments, which are part of code reviews, and must get updated if the code changes in a way that invalidates what is there."*

- Comments say **why** and **what is assumed** — not what each line does. Every exported function, type and component has one; so does any non-obvious block.
- A change that makes a comment untrue updates it **in the same commit**. A stale comment is a defect, not a nit.
- A script lists functions a change touched whose comment did not change; the agent re-reads each before finishing. Heuristic, so it flags rather than fails.
- Every code review checks comments against the code.

**One implementation per calculation.** Owner: *"If each agent individually adds that, we might get 3 different implementations of the same calculation, and they might not agree. It is very important that we detect those scenarios. … I would prefer that agents proactively check while they plan their code as well."*

1. **Structural.** Every value derived from game or schedule data (e.g. pitches per inning) is **one named, tested function in `packages/domain`**. Views, the game list, and notifications call it and only format the result. A lint rule bars arithmetic over BT data types inside `web/` components.
2. **While planning.** Every story starts with a **reuse check**: search existing domain functions, components and hooks for what the change needs, and record what was reused or why not. It is part of the story template and visible to reviews.
3. **Detection.** `jscpd` in `pnpm verify` catches copy-paste. A fresh-context **duplication review** — looking for logic that means the same thing written differently — runs with each backlog review (every 3 done stories).

### ADR-026 — Performance budgets and test coverage (accepted 2026-10-19)

**Amends** [ADR-013](#adr-013--local-dev-testing-lint--cicd-accepted)'s coverage policy and resolves its "Playwright e2e" open question. Owner, 2026-10-19: *"I also want to track metrics like page load time and time to render and stuff, ideally at build time if it's feasible, to understand when we're exceeding a declared goal time. We also ought to have great test coverage."* Numbers below: owner, 2026-10-19, *"I'm on board with all your recommendations."*

**Budgets** (throttled mid-range phone profile, fixtures, built app):

| Metric | Budget | How it is measured |
|--------|--------|--------------------|
| JavaScript before the page is usable | ≤ **210 KB** gzipped (raised from 200 KB; owner, 2026-11-28, asked whether the entry-JavaScript budget should go above 200 KB gzipped when S108 landed about 40 bytes over: "Raise to 210 KB (Recommended)", "Room for S108 and the next several web stories; keep watching it.") | `size-limit` on the build, in `pnpm verify` (deterministic) |
| Largest Contentful Paint | < **2.5 s** | Lighthouse CI, median of 3–5 runs, in CI |
| Interaction to Next Paint | < **200 ms** | Lab proxy: Total Blocking Time in Lighthouse CI, failing over 400 ms on the median of 3 runs (owner, 2026-11-24, after the 200 ms limit kept failing on slow CI runners: "Median of several and raise the budget to 400"); real INP from production Web Vitals later |
| Cumulative Layout Shift | < **0.1** | Lighthouse CI |
| Render cost of heavy views (Live, Box, scoreboard) | Render counts per update stay at their recorded baseline | React Profiler assertions in tests; absolute times are too noisy to gate |

A budget miss fails the check and names the page and metric. Changing a budget is a recorded decision, never a silent edit.

**Amended 2026-10-29 (owner): Largest Contentful Paint is tiered.** Owner, 2026-10-29 (of the Lighthouse budget, written as S61): *"Increase the budget for S61 to five seconds. and we can figure out the problems later. Actually make it green at 2 1/2 seconds or lower, yellow under five seconds, and red over five seconds if it’s red, we are blocking. If it’s yellow, we’re warning, but allowing"*. Green: at or under **2.5 s**. Yellow: over 2.5 s and under **5 s** — Lighthouse CI warns, naming the page and the number, and the build passes. Red: **5 s** or more — the build fails. The first measurement (S62, 2026-10-29) was 3.19 s on the scoreboard and a game page, dominated by render-blocking font stylesheets and the entry script; fixing it is left for later. The other budgets are unchanged. Lighthouse CI in CI: owner go-ahead, 2026-10-19 (above).

**Coverage floors** (lines / branches):

| Scope | Floor |
|-------|-------|
| `packages/domain` | **95%** |
| `web`, `functions`, `packages/mlb-api`, `packages/ports` + adapters | **85% lines, 80% branches** |

- Every state a ratified design draws (loading, empty, error, hidden score, offline) has a test on the component that renders it.
- **Playwright** end-to-end tests cover the main flows (scoreboard → game rooms, standings, search, settings, install/update) against fixtures. ~~Screenshot comparison to the ratified PNGs is deferred — high upkeep.~~

**Amended 2026-10-28 (owner): UI stories compare screenshots to the ratified designs.** Owner, 2026-10-28: *"I also want to modify the acceptance critera for the UI stories as you suggested, to compare screenshots to the designs. At least for now. If we have major mismatches consistently, I'll have to revisit."* The comparison is by eye, not a pixel diff: the frames use made-up data (Sep 21, 2026, photos) and the app renders the committed fixtures, so an automated diff would never match. For each surface and state a UI story builds, its run captures the built page at every pairing the ratified frame is drawn at (Playwright against fixtures) and pairs each screenshot with its frame in the story's ledger entry; captures live in `docs/v3/design-checks/<story>/`, because files beside the frames would break those folders' sealed manifests (wording owner-approved 2026-10-28: *"Yes, reword"*). The story is not `done` until the owner has looked and said it matches, quoted in the ledger; neither the agent nor a grader can declare a match. A mismatch the owner names is fixed in the same story. "At least for now": if the comparisons keep turning up major mismatches, the owner revisits this approach.

### ADR-027 — Settings live on the account (accepted 2026-10-19)

**Amends** [ADR-014](#adr-014--client-state-management-accepted) (settings authority was "the user, local first; patron sync later") and [ADR-024](#adr-024--client-state-simple-direct-followable-accepted-2026-10-19) (the Zustand store). Owner, 2026-10-19: *"Hide settings for signed out users. Settings aren't available without signin"*; settings live **on the account**; sync is **free for everyone** signed in; build on the local dev sign-in now.

- **Signed out:** no Settings page and no Settings nav item; every view uses the fixed house defaults (Hide Scores off, no favorites, default slot, Opens First default, Video Player dialog).
- **Signed in:** settings are a BT document on the account — `GET` / `PUT /api/v1/me/settings`, stored through a repository port (in-memory locally, Postgres per ADR-018), the same on every device.
- **Client:** views still read **one Zustand store** with `useSettings()` (ADR-024). It is hydrated from the account after sign-in and written through named setters that save to the account; it is persisted on the device only as a cache for instant reads and offline (ADR-023). Sign-out clears it back to defaults. This is the first client write: a plain save of the whole settings document, apply-if-newer by `version` (ADR-022) — no optimistic-update framework.
- **Patronage:** cross-device sync is no longer a patron perk; it is how settings work for any signed-in user.
- **Order:** built now against the local dev sign-in (S8's `dev:` session); Logto plugs in later through the identity port (ADR-019).

### ADR-028 — Personal data: one inventory, and deletion reaches all of it (accepted 2026-10-23)

Owner, 2026-10-23: *"I need tools to allow a user to delete all of their data, and it needs to include every single user data source. [...] I don't want it to be possible to store PII anywhere without having automation to delete it supported. If it isn't programmatically enforceable it needs to be part of some kind of review or scan."* Accepted with the plan below: *"Yes"* to download-then-delete, ageing-out copies, immediate deletion with maximal verification, and building it before account settings (FEATURES [Delete your data](./FEATURES.md#delete-your-data-g3)).

**Decision:**

- **One inventory, in code.** Every place BT keeps personal data (a database table or column, an outside service such as Logto or Patreon, the browser) is an entry that implements the `PersonalDataStore` port in `packages/ports`: `exportFor(uid)` and `deleteFor(uid)`. One registry lists them all. Export and deletion walk the registry, so a store that isn't registered can't be reached, and the checks below fail the build when one isn't.
- **Enforced in code wherever possible:**
  - A **data classification manifest** labels every stored table and field (the in-memory repositories now, the Postgres schema from S50) as `personal`, naming the registered store that deletes it, or `none`. A test fails on anything unlabeled.
  - The shared repository contract (S46) gains a **deletion case**: write data for a user, `deleteFor` them, and nothing of theirs remains while another user's data is untouched.
  - Every outside-service adapter under `functions/src/adapters/` is labeled in the manifest.
  - **Browser storage** (`localStorage`, `sessionStorage`, IndexedDB, Cache Storage) is touched only by `web/src/storage/`, which labels each key. A check fails on any other use.
- **Reviewed where code can't check:** logs, new outside services and backup retention are on the backlog review's checklist whenever a story adds a place data is kept. Server logs never carry email or other personal fields.
- **Download and delete are separate** (owner, 2026-10-27, replacing 2026-10-23's download-then-delete: *"Deleting and downloading aren't connected. If someone wants to delete their data, they can do it without downloading. If they want to download, they can do it without deleting. If they want to do both, they have to download first, then delete. There is no support for "download and delete in one action" unless that's a legal requirement."*). No law found requires combining them: access/portability and erasure are separate rights (GDPR Art. 20, Art. 17). This is not legal advice; the deploy theme's legal check confirms it. Deletion no longer needs proof of an export, so S77's deletion token goes.
- **Downloads are stored files that age out** (owner, 2026-10-27: *"The download should be hosted in R2 with an expiration (ideally a bucket age-out policy of 14 days). If the account is deleted after that, the data is lost. If not, they can request a new download. They can request a download twice per day."*):
  - Requesting a download writes the export to an `ExportStore` port. In production that is **Cloudflare R2**, with a bucket lifecycle rule that deletes objects after **14 days**. Locally it is an in-memory adapter that honours the same 14 days.
  - At most **2 requests per user in any rolling 24 hours** (owner, 2026-10-27: *"Rolling 24 hours"*). Further requests are refused with when the next is allowed.
  - **Delivery** (owner, 2026-10-27: *"Both"*): Settings shows a link to the current download and its expiry until it ages out, **and** BT emails the user a link when it's ready. The emailed link leads to BT, where a signed-in request fetches the file, so the email carries no data. Outbound email is new to BT (Logto sends only sign-in mail): a `Mailer` port with an in-memory dev adapter. In production it is **Cloudflare Email** (owner, 2026-10-27: *"Cloudflare email"*).
  - **Deleting the account deletes the download too** (owner, 2026-10-27: *"Delete them together with a warning shown and a link to the download."*): while a download hasn't aged out, the delete confirmation warns that it will be deleted as well and links to it, so the user can save it first.
- **Immediate, with maximal verification** (owner: *"Immediately, but with maximal verification including typing a phrase"*): the server checks a typed phrase and a recent sign-in (a fresh emailed code through Logto; locally a fresh `dev:` session). Deletion then runs at once across every registered store, the stored download included. It is idempotent and resumes if a store fails partway.
- **What can only age out** (owner: *"If that's legal, then yes"*): database backups and point-in-time history, Patreon's own records (BT deletes its copy and revokes its access) and service logs are listed below with how long they last. A restored backup would bring deleted users back, so BT keeps a **deletion log** of deleted `uid`s, with nothing else, and re-applies it after any restore. Common guidance treats backup copies as acceptable when they are never used and are deleted on schedule. This is not legal advice; confirm before launch.
- **Patreon campaign members who are not BT users, kept for a set time** (S298; owner, 2026-12-03, asked through /pending whether BT should snapshot its Patreon campaign's members before the tiers are retired: *"Yes, snapshot first (Recommended)"*, its option reading *"a new story reads every member of BT's Patreon campaign once with your creator token (Patreon user id, tier, status, lifetime support, pledge start) before you retire the tiers; S259 then reads a linking fan's old tier from it; rows are deleted once claimed and the rest age out after a set time."*). This is the owner's decision to keep, for `PATREON_SNAPSHOT_RETENTION_DAYS` (one year: *"One year (Recommended)"*), personal data about people who never signed up to BT, and only about members who ever paid (*"Only those who paid (Recommended)"*). Such a person has no BT account to delete; their row goes when S259's claim takes it or when it ages out. A BT user whose account holds their Patreon user id reaches it through the registry like any other store.

**Inventory** (kept current by the stories that add a store):

| Where | What | Deleted by | Ages out |
|-------|------|-----------|----------|
| BT database: users | email, display name, Patreon user ID, role, entitlements | `deleteFor` | Backups: the Neon restore window |
| BT database: identity links | `(provider, subject)` → uid | `deleteFor` | Same |
| BT database: settings | favorites, preferences | `deleteFor` | Same |
| BT database: Patreon link (later) | encrypted refresh token | `deleteFor`, after revoking | Same |
| Cloud storage: data downloads | the user's export files and their download-request times | `deleteFor` | 14-day R2 lifecycle rule |
| BT database: Patreon members snapshot | per member of BT's Patreon campaign who ever paid, read once with the creator's token (S298): the Patreon user id, the tiers they were entitled to then (each tier's id, title and amount), `patron_status`, `campaign_lifetime_support_cents`, `pledge_relationship_start` and when it was read; no email, name, address, note or member id | S259's claim (`take`), `deleteFor` for a BT user whose account holds the Patreon user id, and the cron's age-out | `PATREON_SNAPSHOT_RETENTION_DAYS` (365) after its read, then the Neon restore window |
| Logto | account, email | `IdentityAdmin.deleteAccount` | Logto's own logs |
| Cloudflare Email | the address a download-ready email went to | — | Cloudflare's retention; labeled in the manifest when its adapter lands |
| Patreon | membership, pledge | BT deletes its copy and revokes access | Patreon's records are Patreon's |
| Browser | session token, cached settings, offline caches; while a sign-in is under way, Logto's in-flight sign-in keys (`logto.*`) and the page to return to after sign-in (`bt.signInReturnTo`), kept in the tab's own storage (S116, S120; owner, 2026-11-07: "2 and 3 - change both") | `web/src/storage/` on sign-out and deletion | — |
| Push subscriptions (Later) | endpoint | `deleteFor` | — |
| Server and email logs | must not carry personal fields | — | Provider retention |

Game chat's two rows (S184) are gone with chat (owner, 2026-11-28, asked "You dropped game chat. ADR-028's personal-data inventory still lists two places chat would have kept fans' questions: 'BT database: game chat (S184)' and 'AI provider: game chat (S184)'. Inventory rows are yours to change. Remove them?": *"Remove both rows (Recommended)"*).

**Why:** stores multiply (database, Logto, Patreon, browser, push), and a store added without a deletion path is invisible until someone asks to be deleted. Making the inventory the only way to reach data, and the build fail without it, keeps "delete everything" true as the system grows.

**Consequence:** S76 builds the port, registry, manifest and checks; S77 the export and deletion API; S80 separates them (owner, 2026-10-27): stored downloads behind `ExportStore`, the rate limit, the `Mailer` port, and deletion without a token; S78 the design amendment for the Settings flow; S79 builds it. The R2 adapter, its lifecycle rule and the Cloudflare Email adapter come with the Worker and deploy work. S50 (Postgres) and every later store register in the same change that adds them.

### ADR-029 — Highlight search asks MLB on every query, for now (accepted 2026-11-02)

Owner, 2026-11-02, asked what highlight search should look through at launch (only the games BT has already saved, or MLB's own search each time): *"MLB's own search on every query, for now. It can match the existing site (repo is called baseball-theater)."* Asked whether to record it as an ADR: *"Yes"*. This is the separate ADR that [ADR-002](#adr-002--data-access-topology-for-schedule--game-details-accepted) asked media and search to have.

**Decision:**

- **Search is answered by MLB, per query, on the server.** `GET /api/v1/search/highlights` asks MLB's GraphQL `Search` operation (`fastball-gateway.mlb.com/graphql`), as the current site does, through `MlbStatsClient` in `packages/ports`; the handler maps MLB's results to BT's response. Nothing is indexed or stored for search.
- **The browser still reads only BT.** Clients call BT's route, never MLB (ADR-002's "clients read BT" holds, and question 9 below stays answered *no*). Video files still play from MLB's hosts, as ADR-002 allows. The PWA's service worker no longer fetches from MLB's clip CDN: it did, to save a clip to disk for S151's Download (owner, 2026-11-28, asked which parts of the speed review's rules PR to draft: *"R1–R6 plus R7 (Recommended)"*, the option that also named this sentence), until S251 removed Download and the worker's download route (owner, 2026-11-28: *"Let's ditch the download option. We already have the direct link"*).
- **Offline locally and in CI.** The fixture client answers searches from recorded MLB responses (`fixtures/search-*.json`, recorded with S14's recorder), so `pnpm verify` never needs the network.
- **"For now."** This is the launch answer, not the end state: a search over BT's own stored games (a GIN index on the `games` JSONB exists since S50) or a historical index can replace it later, behind the same route and port.

**Why:** MLB's search already covers every highlight it has published, so search is complete on day one with nothing to build or keep in sync; the current site has worked this way. The cost is a request to MLB per search, the per-request pattern ADR-002 moved the game and schedule surfaces away from; search is the one surface allowed it, and only server-side.

**Consequence:** S5 builds it (its notes, 2026-11-02). One small GraphQL POST helper in `functions/src/adapters/http/` serves both this host and S94's `data-graph.mlb.com` (ADR-025). Open question 3 is answered by this ADR.

### ADR-030 — Build and check architecture: units, a task graph, and checks only for what a change reaches (accepted 2026-11-26)

**Status: accepted 2026-11-26.** The owner, asked "Do you accept ADR-030 as drafted? …": *"Accept as written (Recommended)"*, which covers each law rewording and new law rule 11 lists (S168, AC 1). The owner, 2026-11-21: *"I don't think it makes sense that we run such extensive build and test suites for small changes, and I would expect a build to parallelize many pieces with their own tests and stuff"*, and of the story: *"The story should describe the end state in general terms that won't be invalidated by feature iteration within the existing system."* So each rule below is stated over whatever the workspace holds; today's names are examples. It replaces the parts of ADR-013 and S152's setup that make `pnpm verify` one chain (`build` → `dup:check` → `test:coverage` → `size`, with the backlog, tools and selector suites run from the root outside Turborepo).

**Settings the checks read** (S168's grader and law tests read these lines; changing one is an amendment):

- Entry point: `pnpm verify`
- Full-run switch: `BT_VERIFY_FULL=1` (also `pnpm verify --full`)
- Base branch: `stage`
- Law-test unit: `scripts/laws`
- Finishing gate: `full-cached` (the full graph, unchanged tasks replayed from the local cache; the owner, 2026-11-26: *"Full suite, cached"*, rule 8)
- Concurrency: `50%`
- Toolchain files: `pnpm-lock.yaml`, `tsconfig.base.json`, `.nvmrc`, `turbo.json`, `eslint.config.js`

**Decision:**

1. **A unit is a workspace package, and every area with its own code and tests is one.** `pnpm-workspace.yaml` lists every directory that holds Vitest tests, a `vitest.config.*` or TypeScript/JavaScript source: today's `packages/*`, `functions` and `web`, plus three new units, `scripts` (`@bt/scripts`: `scripts/backlog-vault/` and the loose `scripts/*.ts`), `tools` (`@bt/tools`: the ESLint rules, the jscpd and size-limit helpers, `comments-stale`) and `e2e` (`@bt/e2e`: the spec selector and the design-review tool; its Playwright specs stay out of the local check, law P8). A file belongs to the nearest unit above it. The root `vitest.config.ts` (a `projects` list for `pnpm test` and `pnpm test:watch`) is removed; `pnpm test` becomes `turbo run test` and watching runs inside a unit (`pnpm --filter <unit> exec vitest`). The two Python test files under `scripts/claude-review/` are not Vitest and keep their own workflow step.
    **Note, 2026-11-26** (a factual consequence, not a change to this rule): that day the owner retired Claude's in-pull-request review (*"I'm thinking we should ditch the PR review because it's just wasting tokens at this point."*), and its `test_post_review.py` went with it. One Python test file is left, `scripts/claude-review/test_plan_review.py`, and it has no workflow step of its own: `scripts/backlog-vault/plan-review.test.ts` runs it inside `@bt/scripts#test`.
2. **Each unit has the tasks that apply to what it holds, under four names,** defined in its own `package.json`: `lint` (it has TypeScript or JavaScript source), `typecheck` (it has TypeScript), `test` (it has tests; with coverage and its floors where its config sets them, law L6; today's `test:coverage` is renamed `test`, and a plain run without coverage stays a developer convenience), and `build` (it emits an artifact). A `build` that only type-checks (`tsc --noEmit`, today's `domain`, `ports`, `mlb-api` and `functions`) is not a build: those units have `typecheck` alone, and `web`'s `build` is `vite build` alone, its `tsc` now its `typecheck`. A check that reads a unit's built output is that unit's task: the bundle-size check becomes `@bt/web#size` (law L5), after `@bt/web#build`.
3. **Repo-wide checks are few, and each is its own root task.** A check is repo-wide only when it must read files of every unit at once and runs no ESLint, `tsc` or Vitest. Two are: `//#backlog:check` (the backlog and ledger's tree checks, law L9's tree part) and `//#dup:check` (jscpd compares code across units, law L7). A third, `//#format:md` (Prettier's check of Markdown outside `docs/`, a CI step today), joins the graph so CI and the local check run one list. No root task folds in another step, and no root script the local check or CI runs calls ESLint, `tsc` or Vitest; `lint:fix`, `test:watch`, `format` and the commit hooks' lint-staged are conveniences outside the graph. `backlog:check --live` and the API spec checks are the exceptions named in rule 7. `turbo.json` holds only the graph's tasks (and persistent dev tasks); a convenience is a unit script run with `pnpm --filter`, never a `turbo.json` task.
    **Amended 2026-12-02 (owner, S294):** The owner, asked whether dropping `//#backlog:check` and `backlog:check --live` from the product's task graph and CI may amend ADR-030's rules 3, 7 and 11 (S294, 2026-12-02), chose *"Amend ADR-030 (Recommended)"*. The backlog's records left this repository for the private `jakelauer/baseball-theater-backlog` at S294's cut, so the product's graph can't read them: `//#backlog:check` is no longer a root task, and the records' tree checks (laws L8, L9's tree part and L13) run in that repository's own CI (`.github/workflows/check.yml`: on every push, on demand and every 6 hours), which installs this repository's backlog tool from `stage` and runs `cli.ts check` against its records. Two root tasks remain: `//#dup:check` and `//#format:md`. The command `pnpm backlog:check` stays, as the backlog CI and the commit helper (`pnpm backlog:commit`) run it.
4. **The law tests that read the whole repository live in the law-test unit, `scripts`.** Laws P8 and P11's tests (`verify-chain.test.ts`, `ci-law.test.ts`), `laws.test.ts` and the rest of `scripts/backlog-vault/` are `@bt/scripts#test`. Its inputs name every file outside `scripts/` those tests read (the root and every unit's `package.json`, each listed by name, `turbo.json`, `.github/workflows/**`, `docs/v3/LAWS.md` and whatever else they read when it is built), so a change to a workflow or a manifest reruns them and a change to a `web` component does not.
    **Amended 2026-11-28 (owner, S225):** asked *"may the law tests that read the product tree move into their own workspace unit, with inputs narrowed to the files they read, so the backlog tool's own tests stop rerunning on every app change? It amends ADR-030 rule 4 and rewords laws L16, L17 and every law row naming @bt/scripts#test. Every push to stage and main still runs everything fresh."*, the owner chose *"Yes, their own unit (Recommended)"*. So the law-test unit is `scripts/laws` (`@bt/laws`): every test that enforces a row of `docs/v3/LAWS.md`, or reads files outside `scripts/` to check a property of the product tree, is `@bt/laws#test`, and the backlog tool's own tests (the ledger, text records, claims, run journal, debt scripts, the local check's narrowing, ledger record and stamp, and the commit hook, run on their own code and temporary repositories) are `@bt/backlog-vault#test` in `scripts/backlog-vault`, which declares, beside its own unit, only the files outside it that its tests copy or run: the root `package.json`, the shell scripts beside it, `scripts/claude-review/**` (the Python `plan-review.test.ts` runs) and the commit hook's entry `scripts/pre-commit-tests.ts`. Turborepo does not support a unit nested inside another, so `scripts/` stopped being one unit and rule 1's `scripts` became these two; the loose `scripts/*.ts` moved into `scripts/backlog-vault/`, leaving only the commit hook's entry, `scripts/pre-commit-tests.ts`, which `.husky/pre-commit` runs. `@bt/laws` depends on `@bt/backlog-vault` (its tests import the tool's modules), so a change to the tool reruns both. `@bt/laws#test` declares `functions/src/**` because `test-load.test.ts` reads every file under it to keep the HTTP test servers on the loopback address their requests go to. `@bt/laws#test` declares `scripts/**` because `product-tree.test.ts`'s pnpm-commands test lists `scripts/` and reads every shell script there but the graders, the graders' runner among them, which law L12 keeps out of `turbo.json`: only the whole folder puts a script added later in the task's hash, at the cost of a rerun when a grader changes, and three `!` inputs after it leave out the git-ignored `node_modules/`, `.turbo/` and `coverage/` folders under `scripts/`, because Turborepo hashes git-ignored files an outside glob matches (unlike `$TURBO_DEFAULT$`) and every run rewrites those, so the law tests would never replay (S225's pre-PR review). The barrier tests in `product-tree.test.ts` (S224 AC 5) expand their directory entries against a pinned list of the tracked paths under `web/src/`, `web/public/`, `packages/domain/`, `e2e/flows/`, `e2e/design/`, `fixtures/` and `.husky/` (`scripts/laws/fixtures/s224-scope-tracked.txt`), not the live tree, so the live tree under those folders is no longer checked: naming those folders would rerun the law tests on every app change, and law L16 allows no narrower input than a whole folder (S225's pre-PR review). `@bt/laws#test` declares `docs/v3/**` because `laws.test.ts`, `build-graph.test.ts`, `merge-safety.test.ts`, `check-at-commit.test.ts` and `product-tree.test.ts` read the laws registry, this ADR's settings, the backlog notes and the ledger. `@bt/laws#test` declares `changelog.d/**` because `check-at-commit.test.ts`, `merge-safety.test.ts` and `worktree-for.test.ts` archive or copy the changelog fragments a finished story's records need. It declares neither `docs/**` nor `releases/**`, which no law test reads. Where rule 11 and law P11 name `@bt/scripts#test` or `@bt/scripts`, the task is now `@bt/laws#test` and the unit `@bt/laws`; the note under rule 1 runs `plan-review.test.ts` in `@bt/backlog-vault#test`. Every push to `stage` and `main` still runs every task fresh (rule 10), so a test sorted into the wrong group shows there before it ships.
    **Corrected 2026-12-02 (S294, the coordinator's ruling on the owner's answer to rule 3's amendment):** the sentence above giving why `@bt/laws#test` declares `docs/v3/**` no longer holds as written: since the cut no law test reads the ledger or the backlog notes, which are not in this tree (law L20 checks none came back). `@bt/laws#test` declares `docs/v3/**` because `laws.test.ts`, `build-graph.test.ts` and the barrier and pnpm-commands tests read the laws registry, this ADR's settings and frame note 00's rules, `check-at-commit.test.ts`, `merge-safety.test.ts` and `product-tree.test.ts` read `FEATURES.md` and `INTENT.md`, `tool-isolation.test.ts` reads `ARCHITECTURE.md`, and law L20's test reads that `docs/v3/` holds no record.
5. **Tasks depend only on what they consume.** `typecheck` and `lint` depend on `^typecheck` (they read the dependencies' types; type-aware lint needs them); `test` depends on `^typecheck` too, because Turborepo puts a dependency's source into a task's hash only through a dependency edge, so a `domain` change must change `functions#test`'s hash; `build` depends on `^typecheck`; `size` on its own `build`. No unit's task depends on another unit's `test` or `lint`, and no task depends on a root task or a root task on a unit's task. So `domain`'s tests no longer wait for anything, `web`'s and `functions`' tests start once the (seconds-long) type checks below them pass, and units with no dependency path between them run side by side. The alternative, Turborepo's "transit" tasks (empty tasks that carry hashes without waiting), starts tests sooner but needs AC 3's wording amended; it is not proposed.
6. **Every task declares its inputs.** Each task in `turbo.json` lists `inputs`: `$TURBO_DEFAULT$` (the unit's own tracked files) plus each file or directory outside the unit it reads, by name, never a wider glob (`../**`, `$TURBO_ROOT$/**`). An outside input names a file, or a directory followed by `/**`, with no glob character and no `.` or `..` segment before that, so `$TURBO_ROOT$/*/**` or `$TURBO_ROOT$/./**` is as wide as `$TURBO_ROOT$/**` and is refused; inside the unit, the whole unit is `$TURBO_DEFAULT$`, never `**/*`. So the law-test unit's manifest inputs are listed one by name (`$TURBO_ROOT$/web/package.json`, …), and law (c) checks every unit's `package.json` is among them. `globalDependencies` holds only the toolchain files that reach every task: `pnpm-lock.yaml`, `tsconfig.base.json`, `.nvmrc`, `turbo.json` and `eslint.config.js` (every unit's `lint` reads it). Everything else is an input of exactly its readers: `fixtures/**`, `openapi/**`, `wrangler.jsonc`, `releases/**`, `.github/workflows/**` and `scripts/preview-pr-open.sh` of `@bt/functions#test`; `tools/eslint-rules/**` of every `lint` (the rules every lint loads; a change to one reruns every lint, which is what it can change); `.jscpd.json` of `//#dup:check`; `.size-limit.json` of `@bt/web#size`. **Cross-unit reads** with no workspace dependency, each declared as a named input of its reader and allowed by S168 AC 8: `web/vite.config.ts` imports `functions/src/deploy/vite-plugin.ts` (an input of `@bt/web#build`, `#lint` and `#typecheck`), and `functions/src/deploy/vite-plugin.test.ts` reads `web/vite.config.ts` (an input of `@bt/functions#test`), both from S146; `@bt/tools#lint` lints the root `eslint.config.js`; `e2e/` imports `scripts/backlog-vault/design-reference.ts` (an input of `@bt/e2e#lint`, `#typecheck` and `#test`), since the design-capture specs and the design-review tool must resolve a capture to its ratified frame through one function rather than two copies that could drift; and e2e's spec selector (`e2e/select-specs.ts`) reads every unit's `package.json` (each named as an input of `@bt/e2e#test`), since it picks the browser specs a change reaches by walking the workspace's dependency graph, which only those manifests record. (Owner's amendment, 2026-11-26, asked whether S168 may add these two to this list: *"Yes, add both"*.) Besides these, S168's isolated runs found readers of shared files that belong to no unit, each now a named input of exactly its readers: `fixtures/**` of `@bt/domain#test`, `@bt/mlb-api#test` and `@bt/web#test`, `openapi/**` of `@bt/web#test`, the root `package.json` and `.prettierrc` of `@bt/functions#test`, the root `package.json` of the root tasks whose commands it holds (`//#dup:check`, `//#format:md`) and of `@bt/web#size` (its command runs the root `size` script), every unit's directory of `//#format:md` (Prettier checks Markdown anywhere in one; S168's pre-PR review), and `.jscpd.json`, `.size-limit.json` and the root `package.json` of `@bt/tools#test`; the law-test unit's `test` reads the files its law tests check, by name. Moving the plugin into a unit `web` depends on would remove the first two, and is left to a later story.
7. **The local check runs what a change reaches.** `pnpm verify` stays the one entry point and one exit code. It finds the change against the merge base with `origin/stage` (falling back to `stage`; a stacked story's base takes in the branch below it, which only widens the run): committed, uncommitted and untracked files alike (the untracked ones from `git ls-files --others --exclude-standard`, since Turborepo's `--affected` misses them), and runs `turbo run lint typecheck test build size backlog:check dup:check format:md` for the units those files are in, their dependents, and the root tasks whose inputs they reach, reading and writing the local Turborepo cache. The task list is written out, name by name, on the entry point's `turbo run` lines (never built in a variable), since S168's checks read it there. A changed file that lies in no unit, is no task's declared input and is no `globalDependencies` file (a new top-level directory, say) runs the law-test unit's `test` and every root task with a write-only cache: no task declares that file, so none of their hashes changes and a plain run would replay a cached pass. The entry point adds those tasks itself, so a non-empty change never runs nothing, and law (a) then sees the file. A change to a `globalDependencies` file, or `BT_VERIFY_FULL=1` / `--full` (the full-run switch), runs every task. With the switch the entry point also passes Turborepo `--cache=local:w` (write only; `--force` does the same but cannot be combined with `--cache`), so every task executes and none replays, whatever cache is present (a `.turbo` cache CI restored included); results are still written, so later narrowed runs can replay them. "Reads no cache" in rules 8 and 10 means this switch. `scripts/audit.sh story <ID> --reverify` sets the switch for its `pnpm verify` run (it judges the repository as a whole, where a narrowed run at a pushed commit would compare it with itself and find nothing), and so does a release's check: the published-release run of Deploy's `verify` job (rule 10), the gate production deploys behind. A finishing gate whose recorded answer were `full` would set it as well; the recorded answer is `full-cached` (rule 8), which runs every task with the cache read (`pnpm verify --all`). **Concurrency:** Turborepo runs at `--concurrency=50%` of the machine's cores and each unit's Vitest at `--maxWorkers=50%`, since issue #643 recorded `web` tests passing alone and timing out at Vitest's 5 s limit on a 4-core container at load average about 15; the setting is one place (the entry point) and CI uses the same. The cross-worktree lock (`scripts/with-verify-lock.sh`) stays. `pnpm backlog:check --live` (reads GitHub) and `pnpm api:spec --check` / `pnpm api:breaking` stay CI steps for now beside the graph; the spec checks become `@bt/functions#api:check` in the graph if the owner prefers one list.
    **Amended 2026-12-02 (owner, S294):** The owner, asked whether dropping `//#backlog:check` and `backlog:check --live` from the product's task graph and CI may amend ADR-030's rules 3, 7 and 11 (S294, 2026-12-02), chose *"Amend ADR-030 (Recommended)"*. The task list above loses `backlog:check` (`turbo run lint typecheck test build size dup:check format:md`), and `pnpm backlog:check --live` is no longer a CI step beside the graph: the backlog repository's CI runs it (law L9's live parts) against the issues, which stay in this repository.
8. **The finishing gate — a question for the owner.** CLAUDE.md, `docs/v3/LOOP.md` §7 step 3.5 and law P11 say a story's finish (`scripts/audit.sh story`) and a bug's one finishing run run `pnpm verify` for real, with no cache. **Recommended: the finishing gate runs the full graph fresh** (mode `full`: `BT_VERIFY_FULL=1`, no cache read), so a shipped story is checked against everything, not only what its diff reached; iteration runs (a parked checkpoint, a fix round's mid-way checks) narrow and use the cache. Alternatives: the full graph replaying unchanged tasks from the local cache (mode `full-cached`; faster; the ledger names each replay), or the narrowed run (mode `narrowed`; fastest; a story is then proven only for what it reached until `stage`'s fresh run). **The owner's answer** (2026-11-26, asked "When a story finishes (its `audit.sh story` run), what should its `pnpm verify` check?"): *"Full suite, cached"*, so the finishing gate is mode `full-cached`: `scripts/audit.sh story` runs `pnpm verify --all` (every task, the local cache read and written), and its ledger entry names each task replayed (rule 9); `--reverify` still runs it fresh (`BT_VERIFY_FULL=1`).
9. **The ledger records what the gate did.** `scripts/audit.sh story` runs the gate with Turborepo's run summary (`--summarize`) and writes three lists into its fragment: the tasks that ran, those replayed from the cache and those not affected, so a narrowed or replayed run is never recorded as the whole gate.
10. **CI uses the same graph and entry point.** A pull request's verify step calls `pnpm verify` with its base set to the pull request's base and the Turborepo cache restored (its own last run, else `stage`'s), so it runs the affected tasks and replays or skips the rest. Every push to `stage` or `main`, and every run of Deploy's `verify` job (a push to `stage` before `staging-inputs` and `staging`, a published release, a manual run), sets `BT_VERIFY_FULL=1`, which reads no cache (rule 7): a narrowed run there would compare `stage` with itself, find nothing and let staging deploy unchecked, and the fresh full run is what catches a wrong narrowing or a missing input before it ships (S152; owner, 2026-11-19: *"Stage reruns everything (Recommended)"*). `ci-passed` stays the one required result. **`functions`' test sharding stays** (its tests are the longest task): each shard job runs `pnpm verify` limited to `@bt/functions#test` with `BT_COVERAGE_SHARD=<i>/<n>` (declared in the task's `env`), and the merge job checks the merged coverage against `functions/vitest.config.ts`'s floors; no shard calls Vitest outside the graph.
11. **Laws.** Every enforced law in `docs/v3/LAWS.md` names the task that enforces it (`<unit>#<task>` or `//#<task>`), and `laws.test.ts` checks that task is in the full graph. Proposed rewordings, each for the owner's acceptance:
    - **P11:** *"CI runs `pnpm verify` on every change to code, so every law it holds also holds in CI. On a pull request it runs the tasks the change reaches (against the pull request's base) and replays or skips the rest from Turborepo's cache; when the change reaches `functions`, its `test` task runs split across the `functions-shard` jobs, their merged coverage checked against the same floors by `functions-coverage`. Every push to `stage` or `main`, and Deploy's `verify` job on every event it runs for, runs the full graph fresh, reading no cache. `ci-passed` requires every check for a code change. A local `pnpm verify` runs the tasks the change reaches with the local cache, the full graph on `BT_VERIFY_FULL=1`, and a story's finishing gate as ADR-030 rule 8 records. A docs-only change runs only the docs checks …"* (the docs-only and Markdown sentences unchanged); enforced by `@bt/scripts#test`. **Amended 2026-11-26 (owner):** those two sentences could not stay as accepted, since the root `test:backlog` script is gone (the docs job runs the law-test unit's `test`) and the verify job's "Markdown format" step became the graph's `//#format:md` task (S168 AC 6: no second list of steps), so P11 says how the docs-only and Markdown checks now run. The owner, asked by S168's pre-PR review which P11 should say, the rewording or the two accepted sentences: *"Approve the rewording (Recommended)"*.
    - **P8:** *"`pnpm verify` starts no browser: no task in its graph runs Playwright or Lighthouse"*; its test reads the graph's task scripts rather than the root chain; `@bt/scripts#test`.
    - **L6:** *"Every unit with tests meets its coverage floor"*: the three new units get floors at their measured coverage rounded down (rule 21's ratchet) when they become units; enforced by each unit's `test`.
    - **L5:** step `@bt/web#size`; **L7:** step `//#dup:check`; **L9** (tree part): `//#backlog:check`; the lint laws (L1, L2, L8, L11, P1, P3, P5): each unit's `lint`; the test laws: their unit's `test`.
    - **Proposed new laws**, enforced by tests in `@bt/scripts`: **(a)** every Vitest test file and `vitest.config.*`, tracked or untracked (`git ls-files --cached --others --exclude-standard`), lies in exactly one unit, and each unit has the tasks that apply to it (rule 2); **(b)** no unit's task depends on another unit's `test` or `lint`, and no edge joins a root task and a unit's task (rule 5); **(c)** every task declares its inputs, no input is wider than rule 6 allows, the law-test unit's inputs name every unit's `package.json`, and `globalDependencies` holds only the toolchain list (rule 6); **(d)** a change to one source file in a leaf unit makes only that unit's tasks, the root tasks and law-test task that declare the file, and its declared cross-unit readers execute, every other task replaying (S168 AC 8).
    **Amended 2026-12-02 (owner, S294):** The owner, asked whether dropping `//#backlog:check` and `backlog:check --live` from the product's task graph and CI may amend ADR-030's rules 3, 7 and 11 (S294, 2026-12-02), chose *"Amend ADR-030 (Recommended)"*. A law may name **backlog CI** as its step instead of a task of this graph: L8, L9 and L13 run in the backlog repository's CI (owner, 2026-12-02, asked whether they may: *"Approve all three (Recommended)"*), and `laws.test.ts` checks such a law's enforcing file exists here rather than looking for its task in the graph. L9's tree part no longer names `//#backlog:check`.

**Why:** the owner asked for areas that build and check on their own and in parallel. A small change today runs nearly every check, mostly one after another: three root suites outside Turborepo, `^test:coverage` making every package's tests wait for its dependencies' tests, global inputs that make an edit to a fixture or a workflow invalidate `domain`, and a local run with no cache. Units, per-task inputs and a graph with only the edges a task consumes let Turborepo skip and parallelize; `stage`'s fresh full run keeps a wrong narrowing from shipping.

**Trade-offs:** a narrowed run is only as right as the declared inputs: an undeclared read lets a change replay a stale pass until the next `stage` run catches it, which S168 AC 4's isolated runs are meant to find first. Parallel units load the machine more (hence the concurrency cap, which leaves some speed unused). Three new workspace packages add manifests (and, through S146's `build-inputs.ts`, each new `package.json` becomes a staging build input: an edit redeploys staging needlessly, never misses one). Laws and docs that say "`pnpm verify` runs every check" change wording.

**Consequence:** S168 builds rules 1–11 after acceptance, in checkpoint commits ordered by its acceptance criteria; a new workspace package and a changed `pnpm verify` are drift (a backlog review follows). If the owner amends a rule, S168's later criteria are read as amended (its AC 1).

### ADR-031 — Savant's requests and readings live in a private package BT composes when it can read it (accepted 2026-12-03)

**Status: accepted** (2026-12-03, S296 AC 1(b)). Asked "Do you accept ADR-031 as drafted?", with the extension below named as the agent's proposal, the owner chose *"Accept (Recommended)"*. Drafted by S296, which builds it. The owner, 2026-12-03, answering S264's question about the private repository: *"I created it and called it baseball-theater-savant, and I want to put everything savant-sourced in there, not just video"*; asked whether that includes what has already shipped: *"Move existing too"*; asked what moves: *"Fetching and reading move (Recommended)"*; asked about the recordings: *"Raw moves, figures stay (Recommended)"*; asked (on S264) what a production deploy that can't read the package does: *"Fail the deploy (Recommended)"*; asked for the go-ahead to change the workflows and build files this ADR names: *"Yes, go ahead (Recommended)"*. This is the ADR S264 reserved as ADR-031 (its AC 2); its video part is S264's, below. **An extension the owner accepted with this ADR (the agent's proposal, accepted in the same answer):** the owner's answer covers a production deploy; rule 7 also fails CI's `verify` on every push to `stage` and `main`, Deploy's `verify` job, and the staging deploy when they can't read the package, so staging, which production is released from, never runs without it either.

**Context.** BT's code that asks Baseball Savant and reads its answers (S103's per-pitch game feed, S105's ballpark field drawings, their recordings, and the tools that ask Savant) is in this public repository. Everything else BT does with Savant's figures (the stored `savant` projection, `mergeSavantPitches`, `savantPullDue`, `readSavantField`, S230's and S233's computations over stored facts, S237's ranking, `keepVenueFields` and `sanitizeFieldSvg`, the tables and the routes) is BT's own computation over what it stores and stays public (S296 AC 1(a)). The public checkout must still install, run and verify with no access to the private repository, and production must never lose Savant's figures silently.

**Decision:**

1. **One private package holds every Savant request and reading.** The private repository `jakelauer/baseball-theater-savant` is one package, named `@bt/savant`, with its own `package.json`, lockfile, test command (`pnpm test`) and README. It holds the URLs and host, the two reads (the game feed and a venue's field drawing), the upstream types and parser, the mapper into BT's `SavantPitch` shape, what the recorder, the drift scan and the identity check need of Savant, the recordings S296 AC 1(e) moves (`savant-gf-*.json`, `savant-field-*.svg`, the bundled drawings), their tests, and S237's cross-check against Savant's percentiles (S296 AC 11). It makes no request of its own: each read takes the `fetch` BT hands it, which BT builds with `withBtUserAgent`, so law L19 (BT names itself, a refusal is never retried) holds for every Savant request. Its exports are typed against a port in `packages/ports` (the reads BT asks of it, `null` when Savant answers nothing), so BT's typecheck catches a package that no longer fits.
2. **Only `functions` imports it, through one adapter.** One file under `functions/src/adapters/savant/` imports `@bt/savant` and composes its reads with BT's fetch; `HttpMlbStatsClient`'s two Savant methods delegate to it (or a port of their own, S296's reuse check decides), and the app logs once at start which it composed. `web`, `packages/*`, `e2e` and `tools` never import or name it, and no browser bundle holds it. The fixture client reads the `savant` figures kept in the projected game files, which stay public (AC 1(e)), and answers no field drawing.
3. **The stub, and how the optional import works.** `functions/package.json` depends on `"@bt/savant": "link:./.savant"`. `functions/.savant` is a git-ignored link that `functions`' `postinstall` script (`node src/scripts/savant-link.ts`, run by every `pnpm install`, `--frozen-lockfile` included) points either at the package's checkout, when one is found, or at the stub, `functions/src/adapters/savant/stub/`, a package of the same name in this repository whose reads answer `null`, as Savant answering nothing does today (S103's pull and S105's keep already handle `null`). The lockfile records only `link:./.savant`, the same with or without the package, so `pnpm install --frozen-lockfile`, `pnpm dev` and `pnpm verify` succeed in a public checkout; every tool (TypeScript, `tsx`, Vitest, Wrangler's bundler and the workerd tests) resolves `@bt/savant` through `node_modules` the same way, so no per-tool alias is needed. The script also writes `functions/.savant-ref` (git-ignored): `stub`, or the package's commit (with a `-dirty-<hash>` suffix for uncommitted changes), which the cache and the deploy read (rules 6 and 7). `pnpm --filter @bt/functions savant:link` reruns it after the checkout changes.
4. **Where the checkout is found.** The directory `BT_SAVANT_DIR` names, else `baseball-theater-savant` beside the main checkout (the parent of `git rev-parse --git-common-dir`'s checkout, so every worktree finds the same clone, as the coordinator's is), always outside this repository's tree, worktrees included. A directory that holds no package named `@bt/savant` (missing, empty, or something else) counts as no package: the link script points at the stub, writes `stub` and says so in one line, and only a job that requires the package (rule 7) then fails. The package's checkout is installed on its own (`pnpm install --frozen-lockfile` there), since a `link:` dependency brings none of its dependencies.
5. **BT's types without copying them.** The package imports BT's types (`SavantPitch` from `@bt/domain`, the port from `@bt/ports`) with `import type` only, so nothing of BT's is bundled from it or copied into it. In BT's own typecheck those imports resolve to the composing checkout's sources through `paths` in `functions/tsconfig.json`; in the package's repository they resolve to a public checkout beside it (`../baseball-theater`, its README says how to give another). The package's own runtime dependencies (zod for its parser) are its own.
6. **Which build the cache replays.** `turbo.json` names `functions/.savant-ref` as an input of `@bt/functions#lint`, `#typecheck` and `#test` (inside the unit, but git-ignored, so `$TURBO_DEFAULT$` does not hash it), so a task run with the stub never replays for a run with the package, or with another commit of it.
7. **What CI and the deploy build, and with what access.** Deploys build a pinned commit of the package, never whatever its default branch holds: `functions/package.json` records it (`"btSavant": { "commit": "<sha>" }`), moved forward by a public pull request when the package changes, so a release and its rollback rebuild the same package. Read access is one secret the owner adds, `SAVANT_DEPLOY_KEY`: the private half of a read-only deploy key on `jakelauer/baseball-theater-savant`, stored as this repository's Actions secret (the agent never sees or writes its value). A job that composes the package writes the key to a file only the runner can read under `$RUNNER_TEMP`, clones the pinned commit into `$RUNNER_TEMP/baseball-theater-savant` before its `pnpm install --frozen-lockfile`, installs it, exports `BT_SAVANT_DIR`, and removes the key file as soon as the clone's fetch ends, before the install (which runs with no key in its environment and no dependency script), and again in a later step that runs whatever failed (`always()`; in the staging deploy `!cancelled()`, since law P11's check keeps `always()` out of that job, and a cancelled run's GitHub-hosted runner is discarded with its temp folder). Per workflow that runs `pnpm install --frozen-lockfile`:
    - **`ci.yml` changes.** Its `verify` job composes the package on every push to `stage` and `main`, and fails if the secret is missing, the clone fails, or `functions/.savant-ref` is not the pinned commit, so a change that breaks the package's fit shows on `stage`; on a pull request it composes the package when the secret is available (this repository's own branches) and runs the public path otherwise (pull requests from forks, which GitHub gives no secrets), saying which in the job summary. Its `docs` job (a docs-only change: the law tests and the Markdown check) runs `pnpm install --frozen-lockfile` with the stub linked and composes nothing, so it is unaffected. Its `functions-shard`, `functions-coverage`, `flows` and `lighthouse` jobs run the public path: the tests run against a fake package (S296 AC 5), and the browser flows read the projected figures.
    - **`deploy.yml` changes.** Its `verify`, `staging` and `production` jobs compose the pinned package and **fail** when they can't, before anything deploys (AC 1(d): *"Fail the deploy (Recommended)"*), so production and staging never silently lose Savant's figures and drawings; each names the package commit in its summary. `preview` always builds the public path (previews and pull requests from forks build without it), and says so. `staging-inputs` needs no key (rule 8). `preview-teardown`, `mirror-main` and `production-logto` build no Worker and are unaffected.
    - **`design-capture.yml` is unaffected:** its captures run the app on the fixtures, which read the projected figures with the stub composed, as they do today.
    - **`copy-baseball-data.yml` is unaffected:** it copies stored rows between databases and asks nothing of Savant.
    - **`preview-cleanup.yml` is unaffected:** it deletes stale previews and builds nothing.
8. **The deploy's build-inputs record sees the package.** `functions/src/deploy/build-inputs.ts` (S146) records files by their blob in this repository, so it never sees a package checked out elsewhere. The pin in `functions/package.json` is already one of its named inputs (every workspace `package.json`), so a pin that arrives, moves or goes changes a recorded hash. The record also gains the composed ref (`functions/.savant-ref` at record time) under a new format (`bt-build-inputs/3`), and `check` answers `unchanged` only when that ref equals HEAD's pin (a preview, which always composes the stub (rule 9), passes `--savant stub` to compare with that instead); a format-2 record is never trusted, so the first staging deploy after this ADR always runs.
9. **Which deployed Workers compose it (`wrangler.jsonc`).** One Worker script, `baseball-theater`, in three environments: `staging` and `production` compose the package (rule 7), `preview` the stub. Composition happens at bundle time through module resolution, so `wrangler.jsonc` needs no binding, variable or alias, and is unchanged; `pnpm-workspace.yaml` is unchanged too, since the package is a `link:` dependency, not a workspace member.
10. **How the package's tests reach BT's public code.** Where a test needs BT's code (S296 AC 11 runs S237's ranking statement, built from `PERCENTILE_METRICS`, BT's migrations on PGlite and `PERCENTILE_CLOSENESS_TOLERANCE`), it imports it from a public checkout at a path it is given (`BT_PUBLIC_DIR`, else the sibling `../baseball-theater`), never a copy; its CI checks that checkout out beside it. Its recorder and drift scan write and read recordings only in its own checkout, never in this repository's `fixtures/`; without the package, BT's recorder and identity check skip Savant and say so in one line.
11. **S264 adds to the same package.** S264's video address (its key and the function that builds it) joins `@bt/savant` under this ADR, composed by the same adapter; where the key lives and how S297's law checks it are S264's and S297's.

**Alternatives weighed.** **A private registry** (GitHub Packages) with `@bt/savant` as an optional dependency: every install that wants it needs a token, every package change needs a publish, and the lockfile would name a tarball a public checkout can't fetch, so `--frozen-lockfile` would rest on pnpm skipping an optional dependency it is refused, which this ADR does not rely on. **A git dependency** (`github:jakelauer/baseball-theater-savant#<sha>`): the lockfile resolves it, so a public install must fetch it and fails without access. **A git submodule:** it lives inside the tree, which S264's AC 6 and S297's AC 3 rule out (the key is read only from a checkout outside it), and every public clone carries a submodule it can't fetch. **A bundler alias per tool** (Vite's and Vitest's `resolve.alias`, Wrangler's `--alias`, TypeScript's `paths`): each of the five tools that load `functions` needs its own copy of the switch, and they could disagree; one link in `node_modules` serves them all.

**Why:** the owner asked for everything Savant-sourced in the private repository; a `link:` dependency switched at install keeps the lockfile identical for everyone, so the public path needs no access and no special flags; a pin and the fail-the-deploy rule keep production's Savant data from changing or vanishing unnoticed.

**Trade-offs:** a developer editing the package reruns `savant:link` (or `pnpm install`) before BT's cached tasks see the edit, since the ref is written at install. The Worker bundle carries the package's own copy of its dependencies (a second zod). A package change ships in two steps: the private repository's commit, then the public pin. The public tree keeps a stub and a link script that do nothing for a fan.

**Consequence:** S296 builds it after acceptance: the package, the stub, the adapter, the link script, the pin, `turbo.json`'s input, `build-inputs.ts`'s format, and the `ci.yml` and `deploy.yml` steps; the owner adds `SAVANT_DEPLOY_KEY` (S296 AC 1(c)) before the first deploy that needs it. S264's text is then edited to build on this ADR (the coordinator's edit).

---

## 4. Impact curation pipeline

**Status:** Direction accepted (ADR-010) · implementation open  
**Product detail:** [FEATURES — Impact curation](./FEATURES.md#impact-curation-g2-g4-g5)

### Mental model

```text
BT game docs (plays, linescore, media)
        │
        ├──► §5 inning insights (live feed)
        │
        └──► §5 game package (on final)
                    │
                    ├──► video impact order (ADR-010)
                    └──► day digest inputs (ADR-010)
```

Day digests should **prefer finished game packages** over re-walking raw feeds.

### Why not rank in the browser

- Needs **full play context** joined to clips (often incomplete in client-only media lists)
- Should be **shared** across all viewers of a game (coalesce compute)
- Fits serverless jobs on **inning/final transitions** and post-game trail
- Keeps API keys and model calls server-side

### Heuristic bootstrap (Phase A)

Cheap signals available from Stats API–shaped data BT already stores:

| Signal | Use |
|--------|-----|
| Runs scored on play / score went from tie or deficit to lead | Boost impact |
| Walk-off / extra innings / late innings | Boost |
| Home run, steal of home, triple play, etc. | Boost + “interesting” |
| Media keywords (`walk-off`, `home-run`, `diving`, …) | Soft boost when play link missing |
| Recap / condensed game | Pin or separate tier (“full story”) vs single-play clips |

Output: stable ordered list of media ids + optional labels (`impact`, `highlight`, `curiosity`).

### Model / agent layer (Phase B–D)

- **Input:** Structured feature bundle per candidate clip/play (not raw “sort these URLs” with no context)
- **Output:** Scores + short rationale (for UI and debugging); store with `modelVersion` / `promptVersion`
- **Agent path:** Same tools as multi-source knowledge—pull rarity (Savant), season context (FanGraphs), etc., when ranking “interesting”
- **League digest:** Aggregate top-N from **game packages** for a date; recompute as late games finish and packages appear

### Storage sketch

```text
games/{gamePk}/curation
  videoOrder: [{ mediaId, score, labels[], rationale? }]
  computedAt, method: heuristic|model|agent

games/{gamePk}/package          # ADR-011 — see §5
days/{yyyymmdd}/digest
  sources: [gamePk…]            # packages consulted
  topVideos[], topPlays[], topStats[], accomplishments[]
  computedAt, coverage: { gamesFinal, gamesInProgress }
```

### Open design knobs

- Live re-rank during game vs only inside final package
- How aggressively to demote ceremonial / interview clips in “impact” sort
- Digest as a **page** vs modules on the scoreboard
- Entitlement: free users get heuristic order; patrons get model digests—or everyone gets both

---

## 5. Inning insight feed & game package

**Status:** Direction accepted (ADR-011) · implementation open  
**Product detail:** [FEATURES — Inning / game insight pipeline](./FEATURES.md#inning--game-insight-pipeline-g2-g4-g5)

### Pipeline

```text
ADR-002 ingest detects:
  linescore.inning advanced / isTopBottom flipped  →  INNING_END
  status → final                                     →  GAME_FINAL

INNING_END(gamePk, inning, half?)
  → load BT snapshot (box, scoring plays this inning, cumulative lines)
  → optional: new media since last tick
  → producer (heuristic | model)
  → append insight items to games/{gamePk}/insightFeed

GAME_FINAL(gamePk)
  → load full BT game + media + insightFeed
  → build games/{gamePk}/package
       · narrative / key moments
       · impact-sorted videos (or pointer to curation)
       · standout batting/pitching lines
       · accomplishments / milestones
       · raw refs (playIds, mediaIds) for provenance
  → enqueue day-digest refresh for game’s date
```

### Insight item (sketch)

```text
{
  id, gamePk, inning, half?, createdAt,
  kind: note | stat | play | video | accomplishment,
  title, body?,
  refs: { playIds[], mediaIds[], playerIds[] },
  salience: number,   # for feed ranking / day rollup
  method: heuristic | model
}
```

### Game package (sketch)

```text
{
  gamePk, finalAt, version,
  headline,
  keyMoments[],          # ordered
  videoOrder[],          # or link to curation doc
  standoutLines[],
  accomplishments[],
  insightHighlights[],   # best items from inning feed
  method, modelVersion?
}
```

### Triggering vs polling

- **Do not** schedule “AI every minute for every game” blindly.
- On each ADR-002 ingest tick: compare previous vs new state; if inning boundary or final **transition**, fire the corresponding job **once** (idempotency key: `gamePk:inning:half` or `gamePk:final`).
- Extra innings: same INNING_END path.

### Cost intuition (Meter A)

Season month ~450 games × ~10 innings ≈ **4,500 inning jobs** + **450 packages**.

| If each job is mini-class ~3k in / 400 out | Ballpark |
|---------------------------------------------|----------|
| Inning insights only | ~**$3–6**/mo |
| + packages | ~**$5–10**/mo |
| Mid-tier model for both | often ~**$50–150**/mo |

Still far more predictable than per-user chat. Heuristics for “stat notes” can zero out most inning AI until you want prose.

### Open design knobs

- Top of inning vs end of full inning only
- Quiet innings: skip model if heuristic finds nothing (save $)
- Package rebuild if late media arrives in post-game trail
- Whether insight feed is free; package depth patron-gated

---

## System contexts (to flesh out)

### Clients

Read schedule and game state from BT. Live updates reflect ingestion cadence / push—not per-tab MLB polls. Mechanisms TBD (ADR-003). Host AI/insight UI against BT APIs. **UI: Mantine (ADR-008).**

### Application / API layer

Expose BT-owned schedule and game resources; auth session; entitlement-aware AI/insight endpoints. Refresh-on-read for out-of-window paths must be **safe under concurrency** (single-flight per game/day key). Prefer serverless-friendly request handling (ADR-005).

### Data ingestion & cache

**Primary path (ADR-002):**

- Discover which games are inside `[start − lead, end + trail]`
- On cadence, fetch upstream and upsert BT state
- Outside window: serve store; optionally refresh when a reader hits stale/missing data

**Parameters to specify later**

| Parameter | Intent | Value |
|-----------|--------|-------|
| Pre-game lead | When active polling starts | TBD |
| Post-game trail | When active polling stops | TBD |
| In-game / in-window interval | How often to check while active | TBD (may differ pre/live/post) |
| Out-of-window TTL / stale rule | When a user request triggers refresh | TBD |
| Coalescing | Merge concurrent refresh triggers | Required |

### Enrichment & AI

- Jobs or request-time handlers that use BT game/schedule (and later other sources) as **grounding**
- **Multi-source connectors** and entity crosswalks ([§3](#3-external-sources--knowledge-layer-direction-accepted), ADR-009)
- **Impact curation** — per-game video ranking + league-day digests ([§4](#4-impact-curation-pipeline), ADR-010)
- **Inning feed + game packages** ([§5](#5-inning-insight-feed--game-package), ADR-011) — day digests consume packages
- Outputs stored or streamed for clients (recaps, summaries, analysis, deep links, foreign metrics, curated lists, live insight feeds)
- Cost, rate limits, and entitlement checks are part of the design—not optional

### Identity, billing, entitlements

- **BT auth** for sessions — Logto email code (plus link if supported), no passkeys at launch; BT-signed session (ADR-019)
- **Patreon OAuth** only to **link** an account and sync **pledge/tier** (not a login)
- Sync path: OAuth link + webhook and/or periodic refresh → entitlements on the user record
- Migration: v2 Patreon-session users → BT auth, then reconnect Patreon

### Media playback

_TBD_ — discovery vs file delivery; offline. Not covered by ADR-002 unless we extend it.

### Observability & ops

_TBD_ — at least: ingestion lag, upstream error rate, refresh-on-read rate, per-game window membership, **AI cost/latency**, **auth/Patreon sync health**, **infra cost**.

### Security baseline

- **No open SSRF-style MLB proxy** for core schedule/game UX
- Secret management; entitlement checks; **rate limits / budgets** on MLB-facing egress and AI providers
- Separate auth tokens from Patreon credentials

---

## Repo & package shape

**Status:** Direction accepted (ADR-012/013) · layout finalized at scaffold

**Monorepo (pnpm workspaces):**

```text
baseball-theater/
  packages/
    domain/          # types, pure logic (no Cloudflare / Postgres / Logto imports)
    ports/           # interfaces only
  functions/
    src/
      adapters/postgres/   # repositories via Hyperdrive
      adapters/logto/      # IdentityProvider
      adapters/fixtures/   # FixtureMlbStatsClient, stubs
      handlers/
      services/
  web/                 # Vite + Mantine SPA
  fixtures/            # JSON seed data for local dev & tests
  .github/workflows/   # ci.yml, deploy.yml
  wrangler.jsonc       # Workers, Durable Objects, Hyperdrive, cron, assets
```

**Scripts (target DX):**

| Script | Does |
|--------|------|
| `pnpm dev` | Local Workers runtime + Vite + fixtures (one command, zero cloud setup) |
| `pnpm test` | Vitest all packages |
| `pnpm test:coverage` | Vitest + thresholds |
| `pnpm lint` | ESLint entire repo |
| `pnpm build` | **lint** → typecheck → web build → functions build |

**Assumptions:**

- New codebase under `baseball-theater` (this workspace; `baseball-theater-v3` until the repository was renamed on 2026-11-16)
- No requirement to import v2 packages

---

## BT store shapes

Ingest does not hand the UI an upstream tree. Each fetched `GameSnapshot` is
projected (`projectGame` in `packages/domain/src/projections.ts`, pure) into
five BT-owned documents declared in `packages/domain/src/store.ts`, and written
through `GameProjectionRepository` (`functions/src/services/projection-store.ts`;
memory adapter today; Postgres JSONB per ADR-018).

| Document | Type | Carries |
|----------|------|---------|
| Game header | `GameHeaderDoc` | gamePk, dates, status, teams, venue |
| Linescore | `GameLinescoreDoc` | `LinescoreSummary` — innings, count, outs |
| Plays | `GamePlaysDoc` | the `AtBat[]` list plus `playCount` |
| Boxscore | `GameBoxscoreDoc` | per-team `BoxscoreTeamTable` (`BoxscoreBattingRow` / `BoxscorePitchingRow`) |
| Media | `GameMediaDoc` | `MediaHighlight[]` when content is present |

`GameProjection` is the five together. Every document extends
`GameDocumentMeta`, so each carries `gamePk`, `fetchedAt`, and `windowMode` on
its own — a reader can refresh the linescore of a live game without refetching
its play-by-play, and a live patch rewrites one document rather than the game.

Boxscore rows are derived from the at-bats until the MLB client fetches upstream
boxscore lines (S13); the shape does not change when that source arrives.

## 6. Developer experience, testing & delivery

See **ADR-013** for the full decision. Summary:

### Local development

Goal: **`git clone` → `pnpm install` → `pnpm dev`** — Docker is the one prerequisite; no Cloudflare, Neon, or Logto account, no API keys, no Patreon app.

1. The **local Workers runtime** (workerd, via wrangler or the Cloudflare Vite plugin) runs the Worker, Durable Objects, alarms, and cache locally.
2. **`fixtures/`** holds schedule/game JSON (from real MLB responses, checked in), seeded into **Postgres in Docker** — the one prerequisite (S51). In-memory repositories are test doubles only.
3. **Ports + fixture adapters** satisfy ingest and read paths without network.
4. **Optional live mode:** `BT_USE_LIVE_MLB=1`, for debugging upstream only.

You're running **the same Worker code** against **local services** and **fake upstreams** (ADR-013, amended by ADR-017).

### Testing

| Layer | Tool | What |
|-------|------|------|
| Unit | Vitest | Domain logic, mappers, impact heuristics, coordinate math |
| Integration | Vitest (`@cloudflare/vitest-pool-workers`) | Handlers and Durable Objects inside workerd against in-memory port fakes |
| Repository contract | Vitest + PGlite / Docker Postgres | One shared suite run against the in-memory and Postgres adapters |
| E2E | Playwright (later) | Smoke paths through deployed preview |

Tests run in CI on every PR. Coverage report uploaded as CI artifact (Codecov optional).

### Lint & commit hooks

| When | What |
|------|------|
| **Commit** (lint-staged) | ESLint + Prettier on staged files |
| **Build** | Full-repo lint (hard fail) |
| **CI** | Lint + test + build (required checks) |

### GitHub Actions

**`ci.yml`** (pull_request + push to `main`):

1. `pnpm install --frozen-lockfile`
2. `pnpm lint`
3. `pnpm test:coverage`
4. `pnpm build`

**`deploy.yml`** (push to `main`, after CI green):

1. Build artifacts
2. `wrangler deploy` using a Cloudflare API token secret
3. (Optional) preview deploy per PR (Workers preview versions) against a Neon branch

**Branch protection on `main`:** require `ci` workflow success before merge.

---

## Open architecture questions

_None of these block scaffolding. Defaults are fine until tuned._

1. Concrete **lead / trail / interval** values (and whether they vary by status)? Out-of-window TTL follows [ADR-021](#adr-021--graduated-cache-freshness-accepted-2026-10-18); its ladder values are tunable.
2. ~~Client sync: **poll the BT API**, **Firestore listeners**, or hybrid?~~ → **Narrowed** by [ADR-014](#adr-014--client-state-management-accepted): clients read BT over HTTP, and **BT-mediated push and poll both write the one server read cache** — never direct Firestore listeners on hot game docs. Transport **decided** by [ADR-020](#adr-020--live-delivery--cadence-durable-objects-accepted-2026-10-18): WebSocket from the game's Durable Object, one-way, in-window games only. Cadence values still open.
3. ~~Historical highlight index (v2 ES) vs live MLB GraphQL search?~~ → **Decided** by [ADR-029](#adr-029--highlight-search-asks-mlb-on-every-query-for-now-accepted-2026-11-02): live MLB GraphQL search, server-side, for now.
4. **Patreon** OAuth link + webhook/refresh + patron migration UX (auth: Logto email sign-in at launch, no passkeys at launch — ADR-019; Patreon ≠ login)
5. AI provider(s) when enrichment ships; heuristic vs model for first impact-sort
6. Crosswalk seed + refresh when Phase 1 deep links ship
7. ~~**Scaffold repo**~~ → done (pnpm monorepo + local API + Vite SPA)
8. Cutover mechanics when ready (dns, beta, flags)
9. Any client→MLB direct path (e.g. GraphQL search CORS)?
