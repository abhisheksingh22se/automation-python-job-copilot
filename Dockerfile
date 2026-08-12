FROM mcr.microsoft.com/playwright/python:v1.43.0-jammy

WORKDIR /app

# Set Python environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    PORT=8000

# Install Python requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY . .

# Ensure data directories exist
RUN mkdir -p /app/data/resumes /app/data/screenshots

EXPOSE 8000

# Launch server
CMD ["python", "run.py"]
