FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY apps/api-gateway ./apps/api-gateway
COPY services ./services
COPY packages/api-contracts ./packages/api-contracts
COPY database ./database
COPY ai ./ai
EXPOSE 8000
CMD ["uvicorn", "apps.api-gateway.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
