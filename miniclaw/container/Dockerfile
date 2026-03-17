FROM python:3.11-slim

WORKDIR /app

# Install dependencies
RUN pip install --no-cache-dir anthropic openai

# Copy runner
COPY runner.py /app/runner.py

# Create workspace
RUN mkdir -p /workspace

# Run as non-root user
RUN useradd -m -u 1000 agent && chown -R agent:agent /workspace
USER agent

WORKDIR /workspace

# Entry point
ENTRYPOINT ["python", "/app/runner.py"]
