# frontend

- `index.html`: upload page for phones (opened via QR). Sends each video to `POST /upload`, shows progress, retries on network errors. Served by `backend/main.py` at `/`.
- Result page: next stage.
