@echo off
uv run uvicorn src.gateway.main:app --reload --host 0.0.0.0 --port 18100 --ssl-keyfile="./localhost+2-key.pem" --ssl-certfile="./localhost+2.pem"
