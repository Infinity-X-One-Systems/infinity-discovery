'use strict';

require('express-async-errors');
require('dotenv').config();

const express = require('express');
const cors = require('cors');
const helmet = require('helmet');
const { v4: uuidv4 } = require('uuid');

const config = require('./config');
const logger = require('./logger');
const { rateLimiter } = require('./middleware/rateLimiter');
const routes = require('./routes');
const browserPool = require('./services/browserPool');

const app = express();

// ---------------------------------------------------------------------------
// Security & parsing middleware
// ---------------------------------------------------------------------------
app.use(helmet());
app.use(cors({ origin: config.cors.origin }));
app.use(express.json({ limit: '1mb' }));
app.use(express.urlencoded({ extended: false, limit: '1mb' }));

// ---------------------------------------------------------------------------
// Request logging — attach a unique ID to every request
// ---------------------------------------------------------------------------
app.use((req, _res, next) => {
  req.id = uuidv4();
  logger.info({
    msg: 'Incoming request',
    requestId: req.id,
    method: req.method,
    path: req.path,
    ip: req.ip,
  });
  next();
});

// ---------------------------------------------------------------------------
// Rate limiting
// ---------------------------------------------------------------------------
app.use(rateLimiter);

// ---------------------------------------------------------------------------
// Health check — bypasses rate limiter
// ---------------------------------------------------------------------------
/**
 * GET /health
 * Returns service health and browser pool statistics.
 */
app.get('/health', (_req, res) => {
  res.json({
    status: 'ok',
    service: 'shadow-headless-api',
    version: require('../package.json').version,
    uptime: process.uptime(),
    timestamp: new Date().toISOString(),
    browserPool: browserPool.stats(),
  });
});

// ---------------------------------------------------------------------------
// API routes
// ---------------------------------------------------------------------------
app.use('/api/v1', routes);

// ---------------------------------------------------------------------------
// 404 handler
// ---------------------------------------------------------------------------
app.use((_req, res) => {
  res.status(404).json({ error: 'Not found' });
});

// ---------------------------------------------------------------------------
// Global error handler
// ---------------------------------------------------------------------------
// eslint-disable-next-line no-unused-vars
app.use((err, req, res, _next) => {
  const status = err.status || err.statusCode || 500;
  const message = status < 500 ? err.message : 'Internal server error';

  logger.error({
    msg: 'Unhandled error',
    requestId: req.id,
    status,
    error: err.message,
    stack: err.stack,
  });

  res.status(status).json({ error: message });
});

// ---------------------------------------------------------------------------
// Startup
// ---------------------------------------------------------------------------
let server;

async function start() {
  if (server) {
    logger.warn('start() called while server is already running — ignoring');
    return;
  }

  await browserPool.init();

  server = app.listen(config.server.port, config.server.host, () => {
    logger.info({
      msg: 'Shadow Headless API listening',
      port: config.server.port,
      env: config.server.env,
    });
  });
}

// ---------------------------------------------------------------------------
// Graceful shutdown
// ---------------------------------------------------------------------------
async function shutdown(signal) {
  logger.info({ msg: 'Graceful shutdown initiated', signal });

  if (server) {
    server.close(() => logger.info('HTTP server closed'));
  }

  await browserPool.close();
  logger.info('Shutdown complete');
  process.exit(0);
}

process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));
process.on('unhandledRejection', (reason) => {
  logger.error({ msg: 'Unhandled promise rejection', reason: String(reason) });
});

if (require.main === module) {
  start().catch((err) => {
    logger.error({ msg: 'Failed to start', error: err.message });
    process.exit(1);
  });
}

module.exports = app; // exported for testing
