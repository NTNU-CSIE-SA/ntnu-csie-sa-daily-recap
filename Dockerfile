FROM python:3.11-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV TZ=Asia/Taipei
ENV PYTHONDONTWRITEBYTECODE=1

# Create non-root user
RUN groupadd -r ncsa-dr && useradd -r -g ncsa-dr ncsa-dr

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    tzdata \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip wheel

# Install Python dependencies
RUN pip install --no-cache-dir -e .[all]

# Copy application code
COPY . .

# Create necessary directories
RUN mkdir -p data/daily logs && \
    chown -R ncsa-dr:ncsa-dr /app

# Switch to non-root user
USER ncsa-dr

# Expose health check port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/healthz || exit 1

# Run the application
CMD ["python", "-m", "src.bot.main"]
