FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY hunar ./hunar
COPY web ./web
COPY seed ./seed
ENV PORT=8080
# On Cloud Run the service account needs roles/aiplatform.user. Set APPROVER_PIN.
CMD exec uvicorn --factory hunar.app:create --host 0.0.0.0 --port $PORT
