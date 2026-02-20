'use strict';

const logger = require('../logger');
const config = require('../config');

/**
 * Manages proxy rotation with round-robin selection and temporary blacklisting
 * of proxies that return errors.
 */
class ProxyManager {
  constructor() {
    /** @type {string[]} Active proxy pool */
    this._proxies = [...config.proxy.list];
    /** @type {Map<string, number>} Proxy URL → unix timestamp when blacklist expires */
    this._blacklist = new Map();
    this._index = 0;
  }

  /**
   * Returns the next healthy proxy URL, or null if none are configured.
   * @returns {string|null}
   */
  next() {
    if (this._proxies.length === 0) {return null;}

    const now = Date.now();
    const candidates = this._proxies.filter((p) => {
      const until = this._blacklist.get(p);
      return !until || now > until;
    });

    if (candidates.length === 0) {
      logger.warn('All proxies are blacklisted — proceeding without proxy');
      return null;
    }

    const proxy = candidates[this._index % candidates.length];
    this._index = (this._index + 1) % candidates.length;
    return proxy;
  }

  /**
   * Temporarily blacklists a proxy after a failure.
   * @param {string} proxyUrl
   */
  markFailed(proxyUrl) {
    if (!proxyUrl) {return;}
    const until = Date.now() + config.proxy.blacklistTtlSecs * 1_000;
    this._blacklist.set(proxyUrl, until);
    logger.warn({ msg: 'Proxy blacklisted', proxy: proxyUrl, until: new Date(until).toISOString() });
  }

  /**
   * Removes a proxy from the blacklist immediately.
   * @param {string} proxyUrl
   */
  markHealthy(proxyUrl) {
    this._blacklist.delete(proxyUrl);
  }

  /** Returns the number of currently healthy proxies. */
  get healthyCount() {
    const now = Date.now();
    return this._proxies.filter((p) => {
      const until = this._blacklist.get(p);
      return !until || now > until;
    }).length;
  }
}

module.exports = new ProxyManager();
