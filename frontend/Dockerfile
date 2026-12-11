FROM node:24-bookworm-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS toolchain
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --engine-strict --no-audit --no-fund
COPY frontend/ ./

FROM toolchain AS build
RUN npm run typecheck && npm run build

FROM mcr.microsoft.com/playwright:v1.66.0-noble@sha256:34fd38488e4367bb217f88795119f8f07eb2822ee8684d7f24d3430945319bbe AS test
WORKDIR /app
COPY --from=toolchain /usr/local/bin/node /usr/local/bin/node
COPY --from=toolchain /app/node_modules ./node_modules
COPY frontend/package.json ./
COPY frontend/playwright.config.ts ./
COPY frontend/tests ./tests
CMD ["node", "node_modules/@playwright/test/cli.js", "test"]

FROM nginx:1.28-alpine@sha256:a8b39bd9cf0f83869a2162827a0caf6137ddf759d50a171451b335cecc87d236 AS final
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist/ /usr/share/nginx/html/
