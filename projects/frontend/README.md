# projects/frontend

Reference for the whiteboard UI. How to run it is [develop-locally.md](../../docs/how-to/develop-locally.md).

React 19 + Vite + ReactFlow, with dagre doing the layout and KaTeX rendering math through `react-markdown`, `remark-math` and `rehype-katex`. A deployable unit: it talks to `projects/backend` over a WebSocket at `/ws/reason`.

| File | Holds |
|---|---|
| `src/App.tsx` | `FlowBoard`: the graph, the socket, history and input |
| `src/MathNode.tsx` | the `mathNode` custom node, its colours and the probe button |
| `src/layoutGraph.ts` | dagre layout and the pan extent |
| `src/types.ts` | the node and message shapes shared with the backend |
| `eslint-github-formatter.mjs` | the GitHub formatter `npm run lint` uses under CI |

## Commands

```sh
npm ci            # install from package-lock.json
npm run dev       # dev server on :5173 (FE_HOST / FE_PORT)
npm run build     # production build to dist/
npm run lint      # eslint
npm run typecheck # tsc for both tsconfig projects
npm run test      # vitest
```

From the repo root, `just dev-frontend`, `just test-frontend` and `just build-frontend` do the same with the environment already wired.

## Notes

- The backend URL is hardcoded in `src/App.tsx`. Point it at `ws://localhost:8000/ws/reason` for local development ([D31](../../docs/explanation/decisions/frontend.md)).
- `vite.config.ts` is checked by `tsconfig.node.json`, and `src` by `tsconfig.json` ([D32](../../docs/explanation/decisions/frontend.md)).
- There is exactly one Vite config, and it is TypeScript. A `.js` one would silently win ([D33](../../docs/explanation/decisions/frontend.md)).
- Node 22 is the floor; Node 20 is too old for vite and vitest 4 ([D34](../../docs/explanation/decisions/frontend.md)).
- `package.json` overrides `katex` to the direct pin to keep every consumer on the patched version ([D29](../../docs/explanation/decisions/frontend.md)).
- `d3-force` is still a dependency and is imported nowhere; the layout is dagre ([D30](../../docs/explanation/decisions/frontend.md)).
- Tailwind v4 is in `devDependencies`, has no config, and is imported by no CSS. It is probably unused.
