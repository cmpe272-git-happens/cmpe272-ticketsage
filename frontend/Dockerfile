# Dev image for the Vite dev server, used by infra/docker-compose.yml.
# Dependencies are installed at build time; the source is bind-mounted at run time.
FROM node:22-slim

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

EXPOSE 5173

# --host so the dev server is reachable from outside the container.
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
