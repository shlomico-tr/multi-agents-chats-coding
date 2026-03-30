FROM python:3.12-slim-bookworm AS builder
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

FROM python:3.12-slim-bookworm AS runner
WORKDIR /app
RUN groupadd --system --gid 1001 appgroup && \
    useradd --system --uid 1001 --gid appgroup --no-create-home appuser
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
COPY --from=builder /app/app/ ./app/
COPY --from=builder /app/agents.yaml ./
COPY --from=builder /app/workflow-config.yaml ./
RUN chown -R appuser:appgroup /app
USER appuser
EXPOSE 5000
ENV PORT=5000
ENV HOST=0.0.0.0
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "5000"]
