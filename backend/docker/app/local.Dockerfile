# Development Stage: Full-featured and volume-friendly
FROM python:3.12.11-slim AS dev

# Environment
ENV PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    PYTHONPATH=/code/src \
    PYTHONHASHSEED=random \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=100 \
    PIP_ROOT_USER_ACTION=ignore

# Workdir
WORKDIR /code

# System deps for building wheels & uv
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl  \
    build-essential  \
    gcc  \
    libffi-dev \
    gettext \
    && rm -rf /var/lib/apt/lists/*

# Copy only dependency files first for better layer caching
COPY pyproject.toml uv.lock README.md ./

# Download the latest installer
ADD https://astral.sh/uv/install.sh /uv-installer.sh

# Run the installer then remove it
RUN sh /uv-installer.sh && rm /uv-installer.sh

# Ensure the installed binary is on the `PATH`
ENV PATH="/root/.local/bin/:$PATH"

# Install deps (project itself runs from the mounted source via PYTHONPATH)
RUN uv export --no-hashes --no-emit-project --format requirements-txt > requirements.txt
RUN uv pip install --system -r requirements.txt

# Now copy the app source
COPY . .

# Expose port
EXPOSE 8000
