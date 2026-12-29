# Stage 1: build
FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# The build only checks that the settings exist; these are placeholders. The real values come in at run time.
RUN mkdir -p public && \
    NEXT_OUTPUT=standalone NEXT_TELEMETRY_DISABLED=1 \
    RECORDS_URL=http://build RECORDS_SERVICE_TOKEN=build-placeholder \
    AGENT_URL=http://build AGENT_SERVICE_TOKEN=build-placeholder \
    SESSION_SECRET=build-placeholder-build-placeholder \
    npm run build

# Stage 2: run. Only the build output, no build tools
FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production
ENV HOSTNAME=0.0.0.0
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
USER node
EXPOSE 3000
CMD ["node", "server.js"]
