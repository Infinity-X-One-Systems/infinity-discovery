'use strict';

const axios = require('axios');
const logger = require('../logger');
const config = require('../config');

/**
 * Parses a raw robots.txt string into a map of { userAgent → Set<disallowedPaths> }.
 * @param {string} text
 * @returns {Map<string, Set<string>>}
 */
function parseRobotsTxt(text) {
  const rules = new Map();
  let currentAgents = [];

  for (const rawLine of text.split('\n')) {
    const line = rawLine.split('#')[0].trim();
    if (!line) {continue;}

    const sep = line.indexOf(':');
    if (sep === -1) {continue;}

    const field = line.slice(0, sep).trim().toLowerCase();
    const value = line.slice(sep + 1).trim();

    if (field === 'user-agent') {
      currentAgents = [value.toLowerCase()];
    } else if (field === 'disallow' && value) {
      for (const agent of currentAgents) {
        if (!rules.has(agent)) {rules.set(agent, new Set());}
        rules.get(agent).add(value);
      }
    }
  }

  return rules;
}

/**
 * Checks whether a given path is disallowed for the specified user-agent.
 * @param {Map<string, Set<string>>} rules
 * @param {string} userAgent
 * @param {string} pathname
 * @returns {boolean} true if the path is allowed
 */
function isAllowedByRules(rules, userAgent, pathname) {
  const agents = [userAgent.toLowerCase(), '*'];

  for (const agent of agents) {
    const disallowed = rules.get(agent);
    if (!disallowed) {continue;}

    for (const prefix of disallowed) {
      if (pathname.startsWith(prefix)) {return false;}
    }
  }

  return true;
}

/**
 * Fetches, parses, and caches robots.txt files per domain.
 * Provides compliance checks for URLs before crawling.
 */
class RobotsChecker {
  constructor() {
    /**
     * Cache: domain → { rules: Map, expiresAt: number }
     * @type {Map<string, { rules: Map<string, Set<string>>, expiresAt: number }>}
     */
    this._cache = new Map();
  }

  /**
   * Fetches (or returns cached) robots.txt rules for the given origin.
   * @param {string} origin - e.g. "https://example.com"
   * @returns {Promise<Map<string, Set<string>>>}
   */
  async _getRules(origin) {
    const cached = this._cache.get(origin);
    if (cached && Date.now() < cached.expiresAt) {return cached.rules;}

    const robotsUrl = `${origin}/robots.txt`;
    try {
      const { data } = await axios.get(robotsUrl, { timeout: config.robots.robotsFetchTimeoutMs });
      const rules = parseRobotsTxt(data);
      this._cache.set(origin, {
        rules,
        expiresAt: Date.now() + config.robots.cacheTtlSecs * 1_000,
      });
      return rules;
    } catch (err) {
      // If robots.txt is unreachable, assume all paths are allowed
      logger.debug({ msg: 'robots.txt not reachable', origin, error: err.message });
      const empty = new Map();
      this._cache.set(origin, {
        rules: empty,
        expiresAt: Date.now() + config.robots.cacheTtlSecs * 1_000,
      });
      return empty;
    }
  }

  /**
   * Returns true if the URL may be fetched according to robots.txt rules.
   *
   * @param {string} url - Full URL to check.
   * @param {{ respectRobots?: boolean, userAgent?: string }} [opts]
   * @returns {Promise<boolean>}
   */
  async isAllowed(url, opts = {}) {
    const respectRobots = opts.respectRobots ?? config.robots.respectRobots;
    if (!respectRobots) {return true;}

    let parsed;
    try {
      parsed = new URL(url);
    } catch {
      return false;
    }

    const origin = `${parsed.protocol}//${parsed.host}`;
    const pathname = parsed.pathname || '/';
    const userAgent = opts.userAgent || config.robots.userAgent;

    const rules = await this._getRules(origin);
    return isAllowedByRules(rules, userAgent, pathname);
  }

  /** Clears the in-memory robots.txt cache. */
  clearCache() {
    this._cache.clear();
  }
}

module.exports = new RobotsChecker();
