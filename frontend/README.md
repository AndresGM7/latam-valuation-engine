# latam-valuation-engine — CANVAS Wizard (frontend)

React + TypeScript single-page app that lets an entrepreneur walk through
the **Business Model Canvas + Value Proposition Design**, answering the
financial plan's questions in the block each belongs to, and sends them to
the FastAPI backend (`POST /api/v1/canvas/plan`) for a nominal plan in local
currency with a Monte Carlo range, sensitivity and checks.

The wizard follows the methodology in:

- Osterwalder & Pigneur (2010) *Business Model Generation* — 9 CANVAS blocks
- Osterwalder et al. (2014) *Value Proposition Design* — customer jobs / pains / gains ↔ products / pain relievers / gain creators
- Bland & Osterwalder (2019) *Testing Business Ideas* — library of 44 experiments and the **3 types of fit** (problem-solution / product-market / business-model)
- The *Planeación Financiera bajo CANVAS* methodology by Andrés Felipe Giraldo M. & Harold Mauricio Ramos P.

---

## Stack

| Layer        | Tech |
|--------------|------|
| Bundler      | Vite 5 |
| Framework    | React 18 + TypeScript 5 |
| Routing      | react-router-dom 6 |
| API state    | @tanstack/react-query 5 |
| Forms        | react-hook-form 7 + zod 3 + @hookform/resolvers |
| Styling      | TailwindCSS 3; colors are CSS variables in `src/index.css` (dark screen, white print), Piazzolla + Chivo Mono served from the build |
| Charts       | hand-drawn SVG (`src/components/Tornado.tsx`, sensitivity tornado on one explicit scale) |

---

## Quick start

### Prerequisites

- Node.js ≥ 20 (developed on 22.23.1)
- npm ≥ 10
- The Python backend running locally on `http://localhost:8000` (see
  the repo's `README.md` — `uvicorn src.api.main:app --reload --port 8000`)

### Install + build

```bash
cd frontend
npm install
npm run build       # type-checks then bundles into dist/
```

### Dev (with backend proxy)

```bash
cd frontend
npm run dev         # serves http://localhost:5173
```

The Vite dev server proxies `/api/*` to `http://localhost:8000` (see
`vite.config.ts`). You can override the API base URL with the
`VITE_API_BASE_URL` env var.

### Type-check only

```bash
npm run typecheck
```

### One-shot build verification

A script that runs install + typecheck + build and prints the dist/
contents:

```bash
./build_check.sh           # POSIX (git-bash, mac, Linux)
./build_check.ps1          # Windows PowerShell
```

---

## Endpoints consumed

The frontend talks to **exactly** these FastAPI routes (no others are
invented):

| Method | Path                                   | Used in step |
|--------|----------------------------------------|--------------|
| GET    | `/api/v1/canvas/countries`             | Currency of the amount fields |
| GET    | `/api/v1/canvas/industries`            | Step 8 (reference industry) |
| POST   | `/api/v1/canvas/plan`                  | Step 10 (calculate) |

The response shapes live in `src/api/client.ts`; the request body of
`POST /api/v1/canvas/plan` is built by `toQuestionnaire` in `src/lib/plan.ts`.

---

## 11-step wizard

Each step is its own file under `src/components/steps/` and is
mounted by `src/components/CanvasWizard.tsx` (which is itself just an
orchestrator: the list of steps beside it and the canvas map above each step, which fills with the user's entries as they type). The canvas blocks hold words; the plan's numbers
are asked under the block they belong to (`src/components/planFields.tsx`)
and kept in one place, `state.plan`.

| # | Component                  | Purpose |
|---|----------------------------|---------|
| 1 | `WelcomeStep.tsx`          | Name, country, horizon + methodology overview |
| 2 | `CustomerSegmentsStep.tsx` | Up to 3 segments × {jobs / pains / gains}; market size and its source |
| 3 | `ValuePropositionStep.tsx` | Headline, products, what the product relieves and creates for the customer; price, variable cost, purchases per customer |
| 4 | `ChannelsStep.tsx`         | Channels across awareness → after-sales; distribution share and marketing budget |
| 5 | `RelationshipsStep.tsx`    | Relationship types per segment; sales on credit and days to collect |
| 6 | `RevenueStreamsStep.tsx`   | How money comes in; penetration, ceiling and growth |
| 7 | `KeyBlocksStep.tsx`        | Resources (assets, people), activities (capacity, overheads), partners (payment and inventory terms) |
| 8 | `CostStructureStep.tsx`    | Cost structure listed from the answers; industry, first year, financing |
| 9 | `ExperimentsStep.tsx`      | Bland & Osterwalder experiments for the weaker canvas fit |
| 10 | `ReviewStep.tsx`          | Canvas fits, plan summary, sends `POST /api/v1/canvas/plan` |
| 11 | `ResultsStep.tsx`         | Canvas board with the plan's figures, central case, range, sensitivity, checks, ledger |


---

## Project structure

```
frontend/
├── build_check.sh          # POSIX verification script
├── build_check.ps1         # Windows verification script
├── index.html
├── package.json
├── postcss.config.js
├── tailwind.config.js
├── tsconfig.json
├── vite.config.ts
├── public/
│   └── favicon.svg
└── src/
    ├── App.tsx              # router + layout
    ├── main.tsx             # React entrypoint
    ├── index.css            # Tailwind + global styles
    ├── api/
    │   └── client.ts        # TypeScript client for the FastAPI backend
    ├── components/
    │   ├── CanvasWizard.tsx # orchestrator: step list, canvas map and the current step
    │   ├── Stepper.tsx      # canvas map (CanvasMap) + list of steps
    │   ├── CanvasBoard.tsx  # the canvas with the plan's figures, on the results page
    │   ├── Tornado.tsx      # sensitivity tornado in SVG
    │   ├── ui.tsx           # shared primitives (ProgressBar, Card, Field, ...)
    │   └── steps/
    │       ├── WelcomeStep.tsx
    │       ├── CustomerSegmentsStep.tsx
    │       ├── ValuePropositionStep.tsx
    │       ├── ChannelsStep.tsx
    │       ├── RevenueStreamsStep.tsx
    │       ├── KeyBlocksStep.tsx
    │       ├── CostStructureStep.tsx
    │       ├── ExperimentsStep.tsx
    │       ├── ReviewStep.tsx
    │       └── ResultsStep.tsx
    └── lib/
        ├── wizardStore.tsx  # React context + reducer + fit/financial helpers
        ├── canvasBlocks.ts  # the nine blocks, their grid and how full each one is
        ├── livePreview.tsx  # words a step is typing, shown in the map before it saves them
        └── ledger.ts        # the results ledger in Spanish (labels, values with units)
```

---

## Deployment

The frontend is a static SPA — `npm run build` produces `dist/` with
`index.html` + hashed JS/CSS bundles.

### Option A — Netlify / Vercel / Cloudflare Pages

- Build command: `npm run build`
- Publish directory: `dist`
- Set `VITE_API_BASE_URL` to your FastAPI origin (or use the
  `/api` proxy in `vite.config.ts` if both are on the same domain).

### Option B — Same domain as the FastAPI backend (recommended)

Configure FastAPI (or a reverse proxy like Nginx / Caddy) to serve
`frontend/dist/` on `/` and forward `/api/*` to uvicorn. Example with
`uvicorn.mount`:

```python
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

app = FastAPI()
# ... register your routers ...
app.mount("/", StaticFiles(directory="frontend/dist", html=True), name="ui")
```

### Option C — GitHub Pages

See the existing `landing/` directory in the repo for an example
single-page deploy via `gh-pages`. The wizard follows the same shape
but is much larger.

---

## Notes

- No emoji in the UI (per house style).
- The draft is saved in `localStorage` under `latam-valuation-engine:draft:v1`
  (`restoreDraft` in `src/lib/wizardStore.tsx`); change the key when the shape
  of `BusinessModel` changes in a way old drafts cannot follow.
- Mobile-responsive (`grid-cols-1 md:grid-cols-2/3`).
- The `frontend` job of `.github/workflows/ci.yml` runs `npm ci` and
  `npm run build`; the `docker` job runs `scripts/check-plan.mjs` against the API.
- The problem-solution and product-market fits are computed in the browser
  from what the canvas says (`computeCanvasFitScores`); the business-model fit
  comes from the engine with the plan (`metrics.business_model_fit`).
