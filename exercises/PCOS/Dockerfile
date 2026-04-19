# --- HERCARE+ GATEWAY DOCKERFILE ---
FROM node:20-alpine

WORKDIR /app

# Install dependencies first for caching
COPY package*.json ./
RUN npm install --production

# Copy application files
COPY . .

# Expose Gateway port
EXPOSE 3000

CMD ["node", "server.js"]
