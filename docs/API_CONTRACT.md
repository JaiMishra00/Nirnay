# API Contract

## Day 1 health check

`GET /api/health` takes no parameters or authorization. When the process can serve requests it returns HTTP 200 with `Content-Type: application/json`.

```json
{"status":"ok"}
```

The check covers API availability. It performs no model or database calls. For local development, forward `/api` unchanged from Vite to `http://127.0.0.1:8000`. The health route is also described by the generated OpenAPI schema at `/openapi.json`.
