# From nothing to a reasoning graph

Tutorial. You need no prior knowledge of this repository. By the end you will have the app running and will have watched a model build a graph.

## What you are about to run

A web page where you type a STEM question. Instead of answering in a wall of text, a model adds one **node** at a time to a whiteboard: the given information, the principle, each derivation step, any correction it makes, and the final answer. Each node is connected to the one that caused it, so you can see how the answer was reached.

Two servers do this:

- a **backend** in Python, which talks to the model and pushes nodes out over a WebSocket;
- a **frontend** in React, which draws them.

## Before you start

You need:

- [Docker](https://docs.docker.com/get-docker/) and either VS Code with the Dev Containers extension or the `devcontainer` CLI; **or** [uv](https://docs.astral.sh/uv/getting-started/installation/), [Node 22+](https://nodejs.org/) and [just](https://github.com/casey/just#installation);
- an API key for one LLM provider, unless you run a model locally with Ollama.

## Step 1: get the code

```sh
git clone https://github.com/QuBrain/teacher-ai-explainer.git
cd teacher-ai-explainer
```

## Step 2: install

With the dev container:

```sh
devcontainer up --workspace-folder .
```

It installs Python 3.11, Node 22, uv and just, then syncs every unit for you.

Without it:

```sh
just bootstrap
```

That checks your tools and then syncs each unit from its own lock file. A few minutes the first time.

## Step 3: choose a model

```sh
cp .env.example .env
```

Open `.env` and set two values:

```sh
LLM_PROVIDER=gemini
LLM_API_KEY=your-key-here
```

Swap `gemini` for `openai`, `anthropic` or `ollama`. For Ollama, leave `LLM_API_KEY` empty. The providers are listed in [configuration.md](../reference/configuration.md).

## Step 4: start it

```sh
just dev
```

Two servers start: the backend on port 8000 and the frontend on port 5173. Open <http://localhost:5173>.

If the page loads but the graph never appears, the frontend is still pointing at a deployed backend. Follow step 5.

## Step 5: point the frontend at your backend

Open `projects/frontend/src/App.tsx` and find one line:

```ts
const ws = new WebSocket("wss://professor-backend-656601378878.us-central1.run.app/ws/reason");
```

Replace the URL with `"ws://localhost:8000/ws/reason"` and reload. The frontend is static, so this URL is the only way to redirect it ([D31](../explanation/decisions/frontend.md)).

## Step 6: ask something

Type a question you want explained, such as:

> Explain why the derivative of sin(x) is cos(x).

Press **Teach Me**. Nodes appear one at a time, about a second apart, and the graph lays itself out left to right. The bar at the top fills as the answer nears completion, and **Stop** ends the answer early.

## Step 7: ask about one step

Every node has a `?` button. Click it and the model adds a single `Alternative` node under that step, explaining it another way. The original step stays where it is.

## What you have

You now have a running app, a graph you built by asking a question, and the four directories that make it: `libs/`, `projects/`, `utils/` and `docs/`.

Next:

- run the tests before you change anything: [develop-locally.md](../how-to/develop-locally.md);
- read what the shelves are for: [AGENTS.md](../../AGENTS.md);
- find out why a thing is the way it is: [decisions.md](../explanation/decisions.md).
