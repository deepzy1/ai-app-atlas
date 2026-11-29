FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home atlas && mkdir -p /var/data && chown atlas:atlas /var/data
COPY --chown=atlas:atlas backend ./backend
COPY --chown=atlas:atlas frontend ./frontend
COPY --chown=atlas:atlas data/catalog ./data/catalog
USER atlas
ENV PORT=8000 DATABASE_URL=sqlite:////var/data/atlas.db
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
