# syntax=docker/dockerfile:1

# ---- Estágio 1: constrói os wheels (app + dependências fixadas) ----------------
FROM python:3.15-slim AS build
WORKDIR /src
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip wheel --no-cache-dir --wheel-dir /wheels ".[prod]"

# ---- Estágio 2: imagem final, mínima e sem root --------------------------------
FROM python:3.15-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin app
COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir --no-index --find-links=/wheels "cli-banking-web[prod]" \
    && rm -rf /wheels
USER app
WORKDIR /home/app
EXPOSE 8000

# SECRET_KEY é obrigatória e deve ser passada em tempo de execução (nunca na imagem).
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/saude', timeout=2)"]

# UM worker: contas e limitador de tentativas vivem em memória, então vários processos
# teriam "bancos" diferentes. Concorrência vem das threads (a conta é thread-safe).
CMD ["gunicorn", "cli_banking.web:create_app()", \
     "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", \
     "--worker-tmp-dir", "/dev/shm", "--access-logfile", "-"]
