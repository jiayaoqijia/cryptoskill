# Viper402 MCP server (stdio) - used by Glama and other container-based MCP hosts.
FROM node:22-slim AS build
WORKDIR /app/mcp-server
COPY mcp-server/package.json mcp-server/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY mcp-server/tsconfig.json ./
COPY mcp-server/src ./src
RUN npm run build && npm prune --omit=dev

FROM node:22-slim
WORKDIR /app/mcp-server
ENV NODE_ENV=production
COPY --from=build /app/mcp-server/package.json ./
COPY --from=build /app/mcp-server/node_modules ./node_modules
COPY --from=build /app/mcp-server/dist ./dist
USER node
ENTRYPOINT ["node", "/app/mcp-server/dist/index.js"]
