# ILIACode frontend

The Next.js App Router serves a TypeScript workspace with a local Inter font, Tailwind CSS and Lucide icons. All browser requests go through the same-origin API proxy.

| File | Responsibility |
| --- | --- |
| `src/app/page.tsx`, `layout.tsx`, `globals.css` | Workspace entry, metadata, global styles and responsive layout |
| `src/components/AppShell.tsx` | Role selector, navigation, conversations and memory controls |
| `src/components/ChatWorkspace.tsx` | Streaming chat, Markdown, code highlighting, citations and cancellation |
| `src/components/Repository.tsx` | Explorer, tabs, Monaco editor and diff, confirmations and pytest output |
| `src/components/Observatory.tsx` | Recharts dashboard, security scenarios, B5 reports and audit records |
| `src/api.ts` | Typed API operations, HTTP errors and incremental SSE parsing |
| `scripts/monaco.mjs` | Copies the installed editor assets into the local static directory before dev and build |
| `tests/workspace.spec.ts` | Playwright journeys against the local frontend and API |

See the [B6 platform guide](../README.md) for setup, configuration, contracts and verification.
