# Customer Support RAG Frontend

Responsive web interface for the Customer Support RAG platform. It provides the foundation for the operations console, customer chat, knowledge management, and human-escalation workflows.

The frontend is fully contained in `frontend/` and uses React, strict TypeScript, Vite, Bun, Tailwind CSS v4, and Shadcn/UI.

## Technology stack

| Area         | Technology               | Responsibility                                                   |
| ------------ | ------------------------ | ---------------------------------------------------------------- |
| UI runtime   | React 19                 | Component composition and interface state                        |
| Language     | TypeScript               | Strict application and API contracts                             |
| Tooling      | Vite + Bun               | Development server, dependency management, and production builds |
| Styling      | Tailwind CSS v4          | Responsive utility styling and design tokens                     |
| Components   | Shadcn/UI + Base UI      | Accessible, locally owned interface primitives                   |
| Routing      | React Router             | Client-side routes and route boundaries                          |
| Server state | TanStack Query           | Gateway requests, caching, retries, and refresh behavior         |
| Validation   | Zod                      | Browser environment validation                                   |
| Icons        | Lucide React             | Consistent interface iconography                                 |
| Fonts        | Manrope + DM Sans        | Self-hosted fonts from the Google Fonts catalog via Fontsource   |
| Testing      | Vitest + Testing Library | Unit and component behavior tests                                |
| Quality      | Oxlint + Prettier        | Static analysis and formatting                                   |

No secrets belong in frontend code or frontend environment files. Variables prefixed with `VITE_` are bundled into browser-readable JavaScript.

## Current routes

| Route            | Purpose                                      | Current state           |
| ---------------- | -------------------------------------------- | ----------------------- |
| `/`              | Operations overview and live platform health | Implemented             |
| `/knowledge`     | Knowledge and repository management          | Reserved for Task 2.3   |
| `/conversations` | Recent conversation index and active chat    | Implemented in Task 2.2 |
| `/escalations`   | Human-support escalation queue               | Reserved for Task 2.4   |

Unknown routes redirect to the overview. Reserved routes currently display intentional planned-feature pages so their navigation and feature boundaries can be reviewed before implementation.

## Project structure

```text
frontend/
├── src/
│   ├── app/          # route composition and application-wide providers
│   ├── components/
│   │   ├── brand/    # shared product identity
│   │   ├── layout/   # responsive application shell and navigation
│   │   └── ui/       # locally owned Shadcn/UI primitives
│   ├── config/       # validated browser environment configuration
│   ├── features/     # feature-owned pages, components, and tests
│   ├── hooks/        # reusable application and query hooks
│   ├── lib/          # API client and framework-independent utilities
│   ├── services/     # typed Gateway service functions
│   ├── test/         # shared test environment setup
│   └── types/        # shared TypeScript contracts
├── components.json   # Shadcn/UI registry configuration
├── vite.config.ts    # Vite, Tailwind, aliases, and Vitest configuration
└── package.json      # Bun scripts and dependencies
```

### Architectural conventions

- Keep feature-specific code inside `src/features/<feature-name>/`.
- Put transport calls in `src/services/`, not directly in visual components.
- Use TanStack Query hooks for remote/server state and ordinary React hooks for local interface behavior.
- Define reusable API contracts in `src/types/` and validate untrusted runtime configuration with Zod.
- Use the shared `apiRequest` client for JSON Gateway calls so timeouts and error envelopes behave consistently.
- Extend existing Shadcn/UI primitives before introducing one-off visual components.
- Use Lucide icons instead of emoji or mixed icon libraries.
- Design mobile-first and verify every feature at phone, tablet, and desktop widths.

## Requirements

- Bun 1.4 or newer
- Customer Support RAG Gateway available over HTTPS
- Trusted local TLS certificate when using the default development Gateway
- PostgreSQL, Redis, and MinIO running for a fully healthy dashboard

The default local services are:

```text
Frontend: http://localhost:5173
Gateway:  https://localhost:18100
API docs: https://localhost:18100/docs
```

Vite may select another frontend port if `5173` is occupied. To require a specific port:

```bash
bun run dev -- --host 127.0.0.1 --port 15173 --strictPort
```

## Local setup

From the repository root:

```bash
cd frontend
bun install
cp .env.example .env.local
bun run dev
```

On Windows PowerShell:

```powershell
cd frontend
bun.cmd install
Copy-Item .env.example .env.local
bun.cmd run dev
```

If PowerShell blocks the `bun.ps1` shim, continue using `bun.cmd`; changing the machine execution policy is not required.

## Environment configuration

| Variable                  | Default                   | Purpose                                  |
| ------------------------- | ------------------------- | ---------------------------------------- |
| `VITE_API_BASE_URL`       | `https://localhost:18100` | Gateway origin without a trailing slash  |
| `VITE_REQUEST_TIMEOUT_MS` | `30000`                   | Default JSON API timeout in milliseconds |

Environment parsing occurs in `src/config/env.ts`. Invalid values stop startup early instead of allowing a partially configured application to run.

Local overrides belong in `.env.local`, which is ignored by Git. Keep `.env.example` limited to safe placeholders.

## Gateway integration

The dashboard currently requests:

```text
GET /api/v1/health
```

Gateway access follows this flow:

1. `src/services/gateway.service.ts` declares the typed operation.
2. `src/lib/api-client.ts` applies the base URL, headers, timeout, and normalized errors.
3. `src/hooks/use-system-health.ts` owns caching and automatic refresh through TanStack Query.
4. The overview feature renders loading, healthy, degraded, and unavailable states.

The Gateway returns HTTP `500` with useful service diagnostics when one dependency is degraded. The health service explicitly accepts that status so the dashboard can identify the failed dependency rather than replacing it with an opaque network error.

## Shadcn/UI components

Task 2.1 installed the required components:

- Button
- Dialog
- Scroll Area
- Badge
- Table
- Tabs
- Input
- Card
- Dropdown Menu
- Sheet

Additional foundation components include Avatar, Separator, Skeleton, and Tooltip.

Add another registry component from `frontend/` with:

```bash
bunx --bun shadcn@latest add <component-name>
```

On Windows environments that block PowerShell shims:

```powershell
bunx.cmd --bun shadcn@latest add <component-name>
```

Generated component files are application source code and should be reviewed, formatted, and committed.

## Available commands

| Command                | Purpose                                             |
| ---------------------- | --------------------------------------------------- |
| `bun run dev`          | Start the Vite development server                   |
| `bun run build`        | Type-check and create an optimized production build |
| `bun run preview`      | Serve the generated production build locally        |
| `bun run lint`         | Run Oxlint against `src/`                           |
| `bun run test`         | Run the Vitest suite once                           |
| `bun run test:watch`   | Run Vitest in watch mode                            |
| `bun run format`       | Format supported files and sort Tailwind classes    |
| `bun run format:check` | Check formatting without modifying files            |

Before requesting review, run the complete frontend gate:

```bash
bun run format:check
bun run lint
bun run test
bun run build
```

## Testing guidance

When adding a feature:

- Keep tests next to the feature or module they exercise.
- Prefer behavior and accessible-role assertions over implementation-detail assertions.
- Test typed integration edge cases such as successful responses, Gateway errors, degraded responses, and timeouts.
- Verify keyboard operation and visible focus states for dialogs, menus, sheets, and tabs.
- Check responsive layouts at approximately 320px, 375px, 768px, 1024px, and 1440px widths.
- Confirm the browser console has no uncaught errors and the Network panel shows expected Gateway requests.

## Production build

Create the static production bundle with:

```bash
bun run build
```

Build output is written to `frontend/dist/` and is intentionally ignored by Git. Route-level lazy loading separates feature pages into independent chunks.

Preview the exact generated bundle with:

```bash
bun run preview
```

The production host must route unknown client paths back to `index.html` so React Router can resolve refreshed URLs such as `/knowledge`.

## Troubleshooting

### Dashboard reports that the Gateway is unavailable

1. Confirm `https://localhost:18100/api/v1/health` opens successfully.
2. Confirm the local TLS certificate is trusted by the browser.
3. Check `VITE_API_BASE_URL` in `.env.local`.
4. Restart Vite after changing an environment variable.
5. Inspect the browser Console and Network panels for TLS, CORS, or connection failures.

### Bun is blocked in PowerShell

Use `bun.cmd` and `bunx.cmd`. This bypasses the blocked PowerShell wrapper while using the same installed Bun runtime.

### A frontend port is already occupied

Allow Vite to choose another port or pass `--port <port> --strictPort` explicitly.

### Formatting changes many Tailwind classes

This is expected when running Prettier with `prettier-plugin-tailwindcss`. Commit the consistently sorted output after reviewing it.

## Planned work

- **Task 2.2:** Customer-facing WSS chat with genuine provider chunk streaming, safe Markdown and highlighted code, reconnect/session restoration, recent-session browsing, typing states, a launcher hidden from the conversation workspace, explicit provider-quota feedback, and escalation banners.
- **Task 2.3:** Uploads, processing status, document inspection, deletion, and GitHub repository synchronization controls.
- **Task 2.4:** Escalated-session queue and live human-agent takeover workflow.
