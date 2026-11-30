# One image for the whole pipeline: Python (via uv) and R (pinned via renv).
FROM rocker/r-ver:4.4.2

RUN apt-get update && apt-get install -y --no-install-recommends make git cmake ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.9.16 /uv /usr/local/bin/uv

# Kept outside /work so that mounting the repo over /work does not hide them.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_PYTHON_INSTALL_DIR=/opt/python \
    RENV_PATHS_LIBRARY=/opt/renv/library TIKTOKEN_CACHE_DIR=/opt/tiktoken
WORKDIR /work

COPY renv.lock ./
RUN Rscript -e "install.packages('renv')" \
    && Rscript -e "renv::restore(lockfile = 'renv.lock', library = .libPaths()[1], prompt = FALSE)" \
    && Rscript -e "for (p in c('lme4', 'emmeans', 'ggplot2', 'yaml')) library(p, character.only = TRUE)"

COPY pyproject.toml uv.lock .python-version README.md ./
COPY src ./src
RUN uv sync --locked \
    && /opt/venv/bin/python -c "import tiktoken; tiktoken.get_encoding('o200k_base')"

COPY . .
CMD ["make", "all", "RSCRIPT=Rscript"]
