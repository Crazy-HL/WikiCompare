# WikiCompare Standalone

This folder contains the standalone WikiCompare system extracted from the experiment site.

It keeps the WikiCompare comparison interface and recent chart/display improvements, but removes the user-study flow, administrator dashboard, questionnaires, ChatGPT condition, and experiment data storage.

## Run locally

Start the backend:

```bash
cd /Users/hl/Documents/WikiCompare_standalone/server
python3 server.py
```

Start the frontend in another terminal:

```bash
cd /Users/hl/Documents/WikiCompare_standalone/client
npm install
npm run serve
```

Open:

- Frontend: http://localhost:8080/
- Backend: http://localhost:8888/

## Notes

- `server/.env` was intentionally not copied from the experiment site to avoid carrying private local secrets into this standalone folder.
- Experiment-only folders such as `client/src/components/experiment`, `client/src/experiment`, `server/experiment`, and `server/experiment_data` are intentionally absent.
- The frozen study material HTML snapshots are kept in `server/material_snapshots/` so the standalone WikiCompare preset materials match the WikiCompare condition used during the experiment, without including participant/admin data.
- Preset material loading disables LLM text-attribute extraction by default, matching the participant WikiCompare condition. Use **Regenerate** only if you intentionally want to bypass the frozen snapshot and fetch/recompute fresh content.
