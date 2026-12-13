# JAYDES frontend

A small React app that fetches `GET /states` from the API and shows the
states in a table.

```bash
cd frontend
npm install
npm run dev
```

By default it calls the deployed server. To use a local API server, copy
`.env.example` to `.env` and set `VITE_API_URL=http://127.0.0.1:8000`.
