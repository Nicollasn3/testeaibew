#!/usr/bin/env python3
"""
Servidor FastAPI para os agentes jurídicos.
Execução: uvicorn server:app --host 0.0.0.0 --port 8000 --reload
"""
import uvicorn


if __name__ == "__main__":
    uvicorn.run(
        "app.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
