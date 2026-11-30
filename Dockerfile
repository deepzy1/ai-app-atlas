FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock && useradd --uid 1000 --create-home atlas && mkdir -p /var/data && chown atlas:atlas /var/data
COPY --chown=atlas:atlas backend ./backend
COPY --chown=atlas:atlas frontend ./frontend
COPY --chown=atlas:atlas data/catalog ./data/catalog
COPY --chown=atlas:atlas scripts/sqlite_backup.py ./scripts/sqlite_backup.py
USER atlas
ENV PORT=8000 DATABASE_URL=sqlite:////var/data/atlas.db PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["sh", "-c", "umask 077; exec uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-access-log --no-server-header"]
