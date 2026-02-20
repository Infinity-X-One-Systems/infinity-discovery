FROM mcr.microsoft.com/playwright:v1.41.0-jammy
WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production
RUN npx playwright install chromium
COPY src/ ./src/
EXPOSE 3000
USER pwuser
CMD ["node", "src/index.js"]
