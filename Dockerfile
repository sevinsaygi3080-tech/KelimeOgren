# Digest sabitlenmistir: ayni imaj her derlemede kullanilir.
# Guncellemek icin: docker buildx imagetools inspect python:3.13-slim
FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        git wget ca-certificates file \
        tk8.6 xvfb xauth \
    && rm -rf /var/lib/apt/lists/*

# Proje dosyalari ve bagimliliklar (tek liste: requirements.txt)
WORKDIR /app
COPY pyproject.toml requirements.txt README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e ".[dev]"

# appimagetool
RUN wget -q -O /usr/local/bin/appimagetool \
    https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage \
    && chmod +x /usr/local/bin/appimagetool
