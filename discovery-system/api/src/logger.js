'use strict';

const { createLogger, format, transports } = require('winston');
const config = require('./config');

const { combine, timestamp, errors, json, colorize, simple } = format;

/**
 * Structured JSON logger for production; colorised simple format in development.
 */
const logger = createLogger({
  level: process.env.LOG_LEVEL || 'info',
  format: combine(
    timestamp({ format: 'YYYY-MM-DDTHH:mm:ss.SSSZ' }),
    errors({ stack: true }),
    json()
  ),
  defaultMeta: { service: 'shadow-headless-api' },
  transports: [new transports.Console()],
});

// Prettier output during local development
if (config.server.env === 'development') {
  logger.clear();
  logger.add(
    new transports.Console({
      format: combine(colorize(), simple()),
    })
  );
}

module.exports = logger;
