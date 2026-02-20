'use strict';

require('dotenv').config();

/**
 * Central configuration for the Shadow Headless Browser API.
 * All values can be overridden via environment variables.
 */
const config = {
  server: {
    port: parseInt(process.env.PORT, 10) || 3000,
    host: process.env.HOST || '0.0.0.0',
    env: process.env.NODE_ENV || 'development',
  },

  redis: {
    url: process.env.REDIS_URL || 'redis://localhost:6379',
    keyPrefix: process.env.REDIS_KEY_PREFIX || 'shadow:',
  },

  rateLimit: {
    /** Window size in milliseconds */
    windowMs: parseInt(process.env.RATE_LIMIT_WINDOW_MS, 10) || 60_000,
    /** Max requests per window per IP */
    max: parseInt(process.env.RATE_LIMIT_MAX, 10) || 60,
  },

  timeouts: {
    /** Default page navigation timeout (ms) */
    navigation: parseInt(process.env.TIMEOUT_NAVIGATION, 10) || 30_000,
    /** Default selector wait timeout (ms) */
    selector: parseInt(process.env.TIMEOUT_SELECTOR, 10) || 10_000,
    /** Idle network wait timeout (ms) */
    networkIdle: parseInt(process.env.TIMEOUT_NETWORK_IDLE, 10) || 5_000,
    /** Timeout for calls to discovery / runbook service (ms) */
    discovery: parseInt(process.env.TIMEOUT_DISCOVERY, 10) || 120_000,
  },

  browser: {
    /** Number of browser instances in the pool */
    poolSize: parseInt(process.env.BROWSER_POOL_SIZE, 10) || 3,
    /** Headless mode — set to false for debugging */
    headless: process.env.BROWSER_HEADLESS !== 'false',
    /** Max pages open per browser instance */
    maxPagesPerBrowser: parseInt(process.env.MAX_PAGES_PER_BROWSER, 10) || 5,
    /** User-agent string */
    userAgent:
      process.env.BROWSER_USER_AGENT ||
      'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 ' +
        '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    /** Extra Chromium launch args */
    args: [
      '--no-sandbox',
      '--disable-setuid-sandbox',
      '--disable-blink-features=AutomationControlled',
      '--disable-dev-shm-usage',
    ],
  },

  proxy: {
    /** Comma-separated list of proxy URLs, e.g. http://user:pass@host:port */
    list: process.env.PROXY_LIST ? process.env.PROXY_LIST.split(',').map((p) => p.trim()) : [],
    /** Rotate proxies on every request */
    rotate: process.env.PROXY_ROTATE !== 'false',
    /** Seconds before a failed proxy is retried */
    blacklistTtlSecs: parseInt(process.env.PROXY_BLACKLIST_TTL_SECS, 10) || 300,
  },

  robots: {
    /** Honour robots.txt by default */
    respectRobots: process.env.RESPECT_ROBOTS !== 'false',
    /** robots.txt fetch timeout (ms) */
    robotsFetchTimeoutMs: parseInt(process.env.ROBOTS_FETCH_TIMEOUT_MS, 10) || 10_000,

    cacheTtlSecs: parseInt(process.env.ROBOTS_CACHE_TTL_SECS, 10) || 3600,
    /** User-agent string presented to robots.txt */
    userAgent: process.env.ROBOTS_USER_AGENT || 'ShadowBot',
  },

  indexQueue: {
    name: process.env.INDEX_QUEUE_NAME || 'discovery:index',
  },

  cors: {
    origin: process.env.CORS_ORIGIN || '*',
  },

  adminToken: process.env.ADMIN_TOKEN || '',

  discoveryUrl: process.env.DISCOVERY_URL || 'http://discovery:8000',

  /** URL for the runbook FastAPI service (port 8001) */
  runbookUrl: process.env.RUNBOOK_URL || 'http://runbook:8001',

  /** Internal base URL for self-dispatch (tools → other local routes) */
  internalBaseUrl: process.env.INTERNAL_BASE_URL || '',

  scheduler: {
    defaultIntervalMinutes: 60,
  },
};

module.exports = config;
