FROM node:latest AS build
WORKDIR /app
COPY . .
RUN npm install
FROM node:20-alpine
COPY --from=build /app /app
CMD ["node", "/app/server.js"]
