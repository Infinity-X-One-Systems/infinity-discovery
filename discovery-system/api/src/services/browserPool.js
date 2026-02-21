'use strict';

const { chromium } = require('playwright');
const logger = require('../logger');
const config = require('../config');
const proxyManager = require('./proxyManager');

/**
 * @typedef {Object} PoolEntry
 * @property {import('playwright').Browser} browser
 * @property {number} pages - Number of pages currently open on this browser.
 */

/**
 * Manages a pool of Playwright Chromium browser instances.
 * Consumers call `acquire()` to get a new page, and `release()` when done.
 */
class BrowserPool {
  constructor() {
    /** @type {PoolEntry[]} */
    this._pool = [];
    this._initialised = false;
    this._closing = false;
  }

  // ---------------------------------------------------------------------------
  // Lifecycle
  // ---------------------------------------------------------------------------

  /**
   * Launches the configured number of browser instances.
   * Safe to call multiple times — subsequent calls are no-ops.
   */
  async init() {
    if (this._initialised) {return;}
    this._initialised = true;

    logger.info({ msg: 'Initialising browser pool', size: config.browser.poolSize });

    for (let i = 0; i < config.browser.poolSize; i++) {
      await this._launchBrowser();
    }

    logger.info('Browser pool ready');
  }

  /**
   * Closes all browser instances in the pool.
   */
  async close() {
    this._closing = true;
    await Promise.allSettled(this._pool.map(({ browser }) => browser.close()));
    this._pool = [];
    this._initialised = false;
    logger.info('Browser pool closed');
  }

  // ---------------------------------------------------------------------------
  // Page lifecycle
  // ---------------------------------------------------------------------------

  /**
   * Acquires a new Playwright page from the least-loaded browser in the pool.
   * Applies stealth overrides and optional proxy.
   *
   * @param {{ proxy?: string, userAgent?: string }} [opts]
   * @returns {Promise<{ page: import('playwright').Page, entry: PoolEntry, proxyUsed: string|null }>}
   */
  async acquire(opts = {}) {
    if (this._closing) {throw new Error('Browser pool is shutting down');}
    if (!this._initialised) {await this.init();}

    const entry = this._leastLoaded();
    const userAgent = opts.userAgent || config.browser.userAgent;
    const proxyUrl = opts.proxy !== undefined ? opts.proxy : proxyManager.next();

    const contextOptions = {
      userAgent,
      viewport: { width: 1280, height: 800 },
      locale: 'en-US',
      timezoneId: 'America/New_York',
      ignoreHTTPSErrors: true,
    };

    if (proxyUrl) {
      contextOptions.proxy = { server: proxyUrl };
    }

    const context = await entry.browser.newContext(contextOptions);

    // Stealth: mask webdriver flag
    await context.addInitScript(() => {
      Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
    });

    const page = await context.newPage();
    page.setDefaultTimeout(config.timeouts.navigation);
    entry.pages++;

    // Attach cleanup on close so `entry.pages` stays accurate
    page.on('close', () => {
      entry.pages = Math.max(0, entry.pages - 1);
    });

    return { page, entry, proxyUsed: proxyUrl };
  }

  /**
   * Closes a page and its browser context, decrementing the pool counter.
   * @param {import('playwright').Page} page
   */
  async release(page) {
    try {
      const context = page.context();
      await context.close();
    } catch (err) {
      logger.debug({ msg: 'Error releasing page', error: err.message });
    }
  }

  // ---------------------------------------------------------------------------
  // Helpers
  // ---------------------------------------------------------------------------

  /**
   * Launches a new browser instance and pushes it onto the pool.
   * @returns {Promise<PoolEntry>}
   */
  async _launchBrowser() {
    const launchOptions = {
      headless: config.browser.headless,
      args: config.browser.args,
    };

    const browser = await chromium.launch(launchOptions);

    // Replace failed browser automatically
    browser.on('disconnected', () => {
      if (this._closing) {return;}
      logger.warn('Browser disconnected — replacing instance');
      this._pool = this._pool.filter((e) => e.browser !== browser);
      this._launchBrowser().catch((err) =>
        logger.error({ msg: 'Failed to replace browser', error: err.message })
      );
    });

    const entry = { browser, pages: 0 };
    this._pool.push(entry);
    return entry;
  }

  /**
   * Returns the pool entry with the fewest open pages.
   * @returns {PoolEntry}
   */
  _leastLoaded() {
    return this._pool.reduce((min, entry) => (entry.pages < min.pages ? entry : min));
  }

  /** Returns a snapshot of pool statistics. */
  stats() {
    return this._pool.map((e, i) => ({ index: i, pages: e.pages, connected: e.browser.isConnected() }));
  }
}

module.exports = new BrowserPool();
