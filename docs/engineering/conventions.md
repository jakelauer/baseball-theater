# Baseball Theater v3 — agent conventions

Clean-slate rewrite of baseball.theater. Planning docs in `docs/v3/` are the product/architecture source of truth. This file captures **how the code is actually written today**.

## Stack (locked)

- **pnpm** workspaces · **Node ≥ 24** (`.nvmrc`)
- **TypeScript** strict, ESM (`.js` extensions in relative imports)
- **Vitest** (+ coverage thresholds per package)
- **React 19 + Vite + Mantine 7** SPA (`web/`)
- **Cloudflare Workers + Durable Objects** (API, live games, cron, static assets) · **Neon Postgres via Hyperdrive** (all durable data) · **Logto** (identity) are the prod target (ADR-017–022); **local default is fixture MLB data + Postgres in Docker** (`compose.yaml`, Postgres 18 like Neon; `pnpm dev` starts and seeds it, S51), with PGlite for tests and the Node server — in-memory repos are test doubles only (no cloud required)
- Ports & adapters: domain/ports stay cloud-agnostic (ADR-012)

## Monorepo layout

| Path               | Role                                                                                                                                                               |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `packages/domain`  | Pure types + logic (no I/O). Coordinates, plays, entitlements, impact, window                                                                                      |
| `packages/ports`   | Interfaces only (`MlbStatsClient`, repos, auth)                                                                                                                    |
| `packages/mlb-api` | Upstream MLB Stats API types + zod parsers, leaf-path coverage diff, replay fold (no I/O)                                                                          |
| `functions`        | Ingest services, HTTP handlers, fixture/memory adapters, local Node server (→ Worker entry, ADR-017)                                                               |
| `web`              | Mantine SPA; fetches `/api/*` via Vite proxy                                                                                                                       |
| `fixtures/`        | Committed schedule/game/plays JSON for local + CI                                                                                                                  |
| `docs/v3/`         | INTENT / ORIGIN / FEATURES / VISUAL-DESIGN / ARCHITECTURE / BACKLOG (frame note 00) / LOOP / LAWS; the records (ledger, frame notes 01–06) are in the backlog repo |
| `CHANGELOG.md`     | User-facing, impact-first record of what shipped (root, not `docs/v3/`) — see Agent / loop rules                                                                   |

Do **not** put Cloudflare, Postgres, Logto, or other platform SDKs (or Express) into `packages/domain`. Put cloud impls under `functions/src/adapters/`.

## Code style

- **Formatting is ESLint's job for `.ts`/`.tsx`/`.js`/`.jsx`/`.mjs`/`.cjs`** (`eslint.config.js`, `@stylistic` rules) — tabs, Allman brace style (opening brace on its own line), double quotes, semicolons, trailing commas, 180-char lines. Prettier does not run on those extensions (`.prettierignore`) because it cannot express Allman brace placement; it still formats JSON/Markdown/YAML/CSS/HTML (`.prettierrc`: tabs at width 4, 120-char lines, no prose wrap; YAML gets 4 spaces since it cannot hold tabs). Recorded fixtures and the frozen OpenAPI baseline are excluded (`.prettierignore`); `pnpm api:spec` formats the spec with this same config. Run `pnpm lint --fix` rather than hand-formatting.
- `tsconfig.base.json` also carries `verbatimModuleSyntax` (type-only imports need `import type`), `noFallthroughCasesInSwitch`, `noImplicitOverride`, `allowUnusedLabels`, `noErrorTruncation` (no `experimentalDecorators` — ADR-024) — full `strict` + `noUncheckedIndexedAccess` + `moduleResolution: "Bundler"` stay as the safety/resolution baseline (not relaxed).
- Prefer small focused modules; match neighboring file patterns
- Named exports; avoid default exports except Vite/React entrypoints
- **Import domain by subpath** (S228): `import { x } from "@bt/domain/<module>"`, the module under `packages/domain/src/` that declares `x`, never the bare `@bt/domain` or `@bt/domain/index` (ESLint's `no-restricted-imports` fails both; `packages/domain/src/index.ts` is kept only for the private Savant package, which nothing in BT may import). Vitest's import graph then follows only the modules a file really imports, so a domain change re-runs only the tests that import what changed (the commit hook's selection), not nearly every `functions` and `web` test. A new domain module needs no export line: the package's `./*` pattern exports every file
- Domain functions are pure and unit-tested; keep thresholds high in `packages/domain`
- **MLB upstream types:** do **not** copy v2 `baseball-theater-engine` sources. Model the same _style_: named interfaces that reference each other, split by purpose (live / schedule / content / …). Avoid gigantic anonymous nested object types. Keep upstream types separate from BT product domain.
- Handlers stay thin: parse request → call service → `sendJson`
- **Comments are part of the code** (ADR-025): every exported function/type/component and every non-obvious block says _why_ and what it assumes; a change that makes a comment untrue updates it in the same commit
- **One implementation per calculation** (ADR-025): any value derived from BT data (e.g. pitches per inning) is one named, tested function in `packages/domain`; views, lists and notifications call it and only format. **Before planning code, search for an existing function/component/hook and reuse it** — record the reuse check in the story work
- Client state stays simple and followable (ADR-024): TanStack Query via named hooks, one Zustand settings store, `useState`/props otherwise — no proxy/observable, signal, or decorator-driven state
- Web: Mantine components, React Router routes in `web/src/routes.tsx`
- Do not add `useMemo`/`useCallback` by default (React Compiler-friendly)
- No drive-by refactors; no unsolicited markdown docs outside the task
- Prefer editing existing files over creating new abstractions

## Data & fixtures

- Schedule/game reads go through ports (`MlbStatsClient`, `ScheduleRepository`, `GameRepository`)
- Local/CI: `FixtureMlbStatsClient` reads `fixtures/schedule-*.json`, `fixtures/game-*.json`, `fixtures/plays-*.json`
- Play-level Statcast fields live on `GameSnapshot.plays` (`AtBat` / `PitchEvent` in domain)
- Pitch plate location uses `plateToStrikeZonePct`; trajectories use `samplePitchTrajectory` / kinematics — **not** v2’s hacky `%` formulas
- **Dev update flow:** after recording new fixtures (or periodically in season), run `pnpm mlb:scan-drift` — it diffs each raw payload against its parser and reports unmodeled paths to triage into typed fields or backlog stories. Offline by default; `BT_USE_LIVE_MLB=1 … --date= --game=` records a fresh game first
- **Live UX:** clients read BT only. Ingest cadence owns MLB pulls (ADR-002). Project upstream into durable BT store shapes before polishing UI. Watched-game updates go through a BT-mediated hub, never browser→MLB: per in-window game an ingest Durable Object writes Postgres then publishes to hub object(s) that push one-way over hibernated WebSockets (ADR-020); every update is versioned and applied only if newer, so duplicates are harmless (ADR-022); finished games are cached HTTP with graduated freshness (ADR-021)

## Testing

- Colocate `*.test.ts(x)` next to source
- Web tests: jsdom + `web/src/test/setup.ts` (mocks `matchMedia` for Mantine)
- Functions tests run in Node against fixtures, with memory repos as doubles or PGlite where they compose the app, and `*.workerd.test.ts` run the real Worker inside workerd via `@cloudflare/vitest-pool-workers` (`functions/vitest.workers.config.ts`, S45) — its `HYPERDRIVE` binding pointed at a migrated PGlite served over a socket (`functions/src/test/pglite-server.ts`, S51), so no Docker is needed in CI
- Coverage floors are enforced in each package’s `vitest.config.ts`
- **Truth gate:** `pnpm verify` (see `.claude/skills/verify/SKILL.md`). Every area with code and tests is a workspace unit (`packages/*`, `functions`, `web`, `scripts/backlog-vault`, `scripts/laws`, `tools`, `e2e`) with its own `lint`, `typecheck`, `test` and `build` tasks in Turborepo's graph (`turbo.json`, ADR-030); to watch one unit's tests run `pnpm --filter <unit> exec vitest`. The law tests that read the product tree run as `@bt/laws#test` (`scripts/laws/`), and the backlog tool's own tests as `@bt/backlog-vault#test` (`scripts/backlog-vault/`), each only when a change reaches the files it declares (ADR-030 rule 4, S225; owner, 2026-11-28: "Yes, their own unit (Recommended)").
- **What `pnpm verify` runs** (ADR-030, S168): the tasks a change reaches, each unit's `lint`, `typecheck`, `test` (with its coverage floors), `build` and `size`, and the root `dup:check` and `format:md` tasks, for the files that differ from the merge base with `stage` (committed, uncommitted and untracked alike), their units' dependents and the tasks that name them as inputs, replaying unchanged tasks from the local Turborepo cache, at half the cores. `pnpm verify --full` (or `BT_VERIFY_FULL=1`) executes every task again, reading no cache: `scripts/audit.sh story --reverify` and Deploy's `verify` job use it. The records' own check, `pnpm backlog:check`, is no task of it since the records moved to their own repository (S294; owner, 2026-12-02: _"Amend ADR-030 (Recommended)"_): the backlog repository's CI runs it after every push, and `pnpm backlog:commit` runs its fast part before every push.
- **The finishing gate** (`scripts/audit.sh story`) runs the full graph with the local cache, replaying unchanged tasks (`pnpm verify --all`; owner, 2026-11-26: "Full suite, cached"), and its ledger entry lists the tasks that ran, were replayed and were not affected.
- Every push to `stage` or `main` runs everything: CI sets `BT_VERIFY_FULL=1` there, so a wrong narrowing or an undeclared input shows on `stage` before it ships.

## Quality automation

- Husky + lint-staged on commit (ESLint --fix + Prettier)
- CI (`.github/workflows/ci.yml`): `pnpm verify`, the same task graph (a pull request runs what it reaches; a push to `stage` or `main` every task, fresh)
- `pnpm verify` fails when any unit's `lint` task fails (`pnpm lint` runs them all; `pnpm build` no longer lints, ADR-030)

## Product boundaries (do not reintroduce)

Dropped from v2: featured/tagged video feeds, team pages, Chromecast, public playback catalog APIs, no-hitter bot, `/schedule` surface, Patreon-as-login. (PWA is back — installable at launch, ADR-023.)

Auth direction: Logto (email sign-in at launch, **no passkeys at launch**) behind identity ports; BT owns the user ID and session; Patreon = linked payments/tier only (ADR-019).
