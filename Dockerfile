FROM python:3.12-slim
WORKDIR /opt/spool
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN python -m pip install --no-cache-dir --only-binary=:all: -r requirements.txt
COPY core.py app.py cli.py ./
COPY templates/ templates/
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --retries=6 CMD ["python","-c","import httpx; httpx.get('http://127.0.0.1:8000/api/status',trust_env=False).raise_for_status()"]
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","8000","--no-proxy-headers"]
