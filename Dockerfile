FROM python:3.10-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code and resources
COPY backend/ ./backend/
COPY frontend/ ./frontend/
COPY ai_agent/ ./ai_agent/
COPY sample_logs/ ./sample_logs/

# Expose the application port
EXPOSE 8010

# Run FastAPI with uvicorn using the new module structure
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8010"]
