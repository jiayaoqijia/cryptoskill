FROM node:22-alpine
WORKDIR /app
COPY package.json ./
COPY bin/ ./bin/
USER node
ENTRYPOINT ["node", "/app/bin/unitx-mcp-stdio.mjs"]
