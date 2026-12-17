# 1. Use a lightweight Python/Linux base image
FROM python:3.11-slim

# Prevent .pyc clutter, ensure unbuffered logs, and use a shared Playwright path
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

# 2. Set the working directory inside the container
WORKDIR /app

# 3. Copy just the requirements file first (for caching)
COPY requirements.txt .

# 4. Install the Python libraries
RUN pip install --no-cache-dir -r requirements.txt

# 5. Install Playwright's Chromium browser and Linux system dependencies
RUN playwright install --with-deps chromium && chmod -R 755 /ms-playwright

# 6. Copy all application code into the container
COPY . .

# 7. Normalize line endings on start.sh and make it executable
RUN sed -i 's/\r$//' start.sh && chmod +x start.sh

# 8. Run as a non-root user for better container security
RUN useradd -m -u 10001 appuser && chown -R appuser:appuser /app
USER appuser

# 9. Start the service
CMD ["./start.sh"]
