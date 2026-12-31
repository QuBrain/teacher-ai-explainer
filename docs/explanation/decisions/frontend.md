# Decisions: frontend

Explanation. Each entry is one decision and the reason for it; a comment cites the number and stops. Index: [decisions.md](../decisions.md).

### D29 KaTeX is held to one version by an npm override

`"overrides": { "katex": "$katex" }` in `projects/frontend/package.json` keeps every KaTeX consumer on the direct pin. `rehype-katex@7`, `remark-math@6` (through `micromark-extension-math@3`) and `react-katex@3` all declare `katex@^0.16`, and without the override npm installs a nested 0.16.x copy that predates the fix for GHSA-238p-pmpm-9mq7, a prototype-pollution bypass of `trust`. `$katex` keeps the override in lockstep with the direct dependency, so bump `katex` in `dependencies` once, not twice. Removing the override resurrects five low-severity `npm audit` findings.

### D30 Layout is dagre, not a force simulation

`src/layoutGraph.ts` positions nodes with dagre, left to right, so a reasoning tree reads as a sequence rather than a cloud that settles wherever it likes. `d3-force` is still in `package.json` and imports nothing: it is the one dependency a reader should not assume is live.

### D31 The WebSocket URL is hardcoded

`src/App.tsx` points at the deployed Cloud Run backend. For local development, change the one string to `ws://localhost:8000/ws/reason`. An environment variable was rejected because the frontend is static: whatever is baked in at build time is what ships, so a variable would move the edit rather than remove it.

### D32 The `vite.config.ts` runs under a second TypeScript project

It executes in Node, so it belongs to `tsconfig.node.json` (`types: ["node"]`), not `tsconfig.json`, which includes only `src`. `npm run typecheck` checks both, and `@types/node` is required for `process.env`.

### D33 Exactly one Vite config, in TypeScript

Vite resolves configs in the order `.js`, `.mjs`, `.ts`, so a stray `vite.config.js` silently wins over the TypeScript one. The duplicate was removed and must not come back.

### D34 Node 22 is the floor

`vite` requires `^20.19.0 || >=22.12.0` and `vitest` 4 requires `^20.0.0 || ^22.0.0 || >=24.0.0`, so Node 20 is too old for this frontend.
