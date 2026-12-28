FROM node:24-bookworm-slim
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1 API_URL=http://api:8000
COPY apps/web/package*.json ./
RUN npm ci
COPY apps/web .
RUN npm run build
CMD ["node_modules/.bin/next","start","--hostname","0.0.0.0"]
