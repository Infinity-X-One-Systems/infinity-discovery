'use strict';

const rateLimit = require('express-rate-limit');
const config = require('../config');

/**
 * Default API rate limiter.
 * Limits each IP to config.rateLimit.max requests per config.rateLimit.windowMs.
 */
const rateLimiter = rateLimit({
  windowMs: config.rateLimit.windowMs,
  max: config.rateLimit.max,
  standardHeaders: true,
  legacyHeaders: false,
  message: {
    error: 'Too many requests, please try again later.',
    retryAfter: Math.ceil(config.rateLimit.windowMs / 1000),
  },
});

module.exports = { rateLimiter };
