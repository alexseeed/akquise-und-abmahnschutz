# Video renderer for self-rendered lead videos (render.mjs). Built on the VPS by server/einrichten.sh --render.
# The base image ships Chromium for exactly this Playwright version: keep the tag and package.json in step.
FROM mcr.microsoft.com/playwright:v1.64.1-noble

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 COREPACK_ENABLE_DOWNLOAD_PROMPT=0
COPY package.json ./
RUN (corepack enable pnpm || npm install -g pnpm@10) && pnpm install --prod
COPY render.mjs gif-play.png ./

# Runs as the VPS user "seiten" (--user), which has no home directory in the image.
ENV VIDEO_ENCODER=libx264 HOME=/tmp
ENTRYPOINT ["node", "/app/render.mjs"]
