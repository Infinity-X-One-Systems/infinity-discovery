'use strict';

/**
 * SeedStore — Redis-backed universal seed list.
 *
 * Persists two sorted sets in Redis:
 *   - discovery:seeds:urls     — URL entries
 *   - discovery:seeds:keywords — keyword entries
 *
 * Each entry is a JSON-serialised SeedEntry:
 *   { id, type: 'url'|'keyword', value, tags, priority, addedAt, updatedAt, enabled, meta }
 *
 * Falls back to in-memory Map when Redis is unavailable.
 */

const { v4: uuidv4 } = require('uuid');
const logger = require('../logger');

const REDIS_KEY = 'discovery:seeds';

class SeedStore {
  constructor() {
    /** @type {import('ioredis').Redis|null} */
    this._redis = null;
    /** @type {Map<string, Object>} Fallback in-memory store */
    this._memory = new Map();
    this._useMemory = false;
  }

  /**
   * Connect to Redis. Falls back to in-memory if connection fails.
   * @returns {Promise<void>}
   */
  async init() {
    try {
      const Redis = require('ioredis');
      const url = process.env.REDIS_URL || 'redis://localhost:6379';
      this._redis = new Redis(url, { lazyConnect: true, enableReadyCheck: true, maxRetriesPerRequest: 1 });
      await this._redis.connect();
      logger.info({ msg: 'SeedStore connected to Redis', url });
    } catch (err) {
      logger.warn({ msg: 'SeedStore Redis unavailable — using in-memory fallback', error: err.message });
      this._redis = null;
      this._useMemory = true;
    }
  }

  /**
   * Add a new seed entry.
   * @param {{ type: string, value: string, tags?: string[], priority?: number, enabled?: boolean, meta?: Object }} entry
   * @returns {Promise<Object>} Created entry with generated id.
   */
  async add(entry) {
    const now = new Date().toISOString();
    const record = {
      id: uuidv4(),
      type: entry.type,
      value: entry.value,
      tags: Array.isArray(entry.tags) ? entry.tags : [],
      priority: entry.priority !== null && entry.priority !== undefined ? entry.priority : 5,
      addedAt: now,
      updatedAt: now,
      enabled: entry.enabled !== false,
      meta: entry.meta && typeof entry.meta === 'object' ? entry.meta : {},
    };

    await this._save(record);
    logger.info({ msg: 'Seed added', id: record.id, type: record.type, value: record.value });
    return record;
  }

  /**
   * Get a seed entry by id.
   * @param {string} id
   * @returns {Promise<Object|null>}
   */
  async get(id) {
    if (this._useMemory || !this._redis) {
      return this._memory.get(id) || null;
    }
    const raw = await this._redis.hget(REDIS_KEY, id);
    return raw ? JSON.parse(raw) : null;
  }

  /**
   * List all entries with optional filters.
   * @param {{ type?: string, enabled?: boolean, tags?: string[], search?: string }} [filters]
   * @returns {Promise<Object[]>}
   */
  async list(filters = {}) {
    let entries;

    if (this._useMemory || !this._redis) {
      entries = Array.from(this._memory.values());
    } else {
      const raw = await this._redis.hgetall(REDIS_KEY);
      entries = raw ? Object.values(raw).map((v) => JSON.parse(v)) : [];
    }

    if (filters.type) {
      entries = entries.filter((e) => e.type === filters.type);
    }
    if (filters.enabled !== undefined) {
      const flag = filters.enabled === true || filters.enabled === 'true';
      entries = entries.filter((e) => e.enabled === flag);
    }
    if (filters.tags && filters.tags.length > 0) {
      const tagList = Array.isArray(filters.tags) ? filters.tags : [filters.tags];
      entries = entries.filter((e) => tagList.some((t) => e.tags.includes(t)));
    }
    if (filters.search) {
      const q = filters.search.toLowerCase();
      entries = entries.filter((e) => e.value.toLowerCase().includes(q));
    }

    return entries;
  }

  /**
   * Update fields of an existing entry.
   * @param {string} id
   * @param {Object} patch
   * @returns {Promise<Object|null>} Updated entry, or null if not found.
   */
  async update(id, patch) {
    const existing = await this.get(id);
    if (!existing) {return null;}

    const updated = {
      ...existing,
      ...patch,
      id, // prevent id change
      updatedAt: new Date().toISOString(),
    };

    await this._save(updated);
    logger.info({ msg: 'Seed updated', id });
    return updated;
  }

  /**
   * Delete a seed entry by id.
   * @param {string} id
   * @returns {Promise<boolean>}
   */
  async remove(id) {
    if (this._useMemory || !this._redis) {
      const existed = this._memory.has(id);
      this._memory.delete(id);
      return existed;
    }
    const count = await this._redis.hdel(REDIS_KEY, id);
    return count > 0;
  }

  /**
   * Returns aggregate statistics about the seed store.
   * @returns {Promise<{ total: number, urls: number, keywords: number, enabled: number, disabled: number }>}
   */
  async stats() {
    const entries = await this.list();
    const urls = entries.filter((e) => e.type === 'url').length;
    const keywords = entries.filter((e) => e.type === 'keyword').length;
    const enabled = entries.filter((e) => e.enabled).length;
    return {
      total: entries.length,
      urls,
      keywords,
      enabled,
      disabled: entries.length - enabled,
    };
  }

  /**
   * Close the Redis connection.
   * @returns {Promise<void>}
   */
  async close() {
    if (this._redis) {
      await this._redis.quit().catch(() => {});
      this._redis = null;
    }
  }

  // ---------------------------------------------------------------------------
  // Private helpers
  // ---------------------------------------------------------------------------

  /**
   * Persist a record to Redis or in-memory store.
   * @param {Object} record
   * @returns {Promise<void>}
   */
  async _save(record) {
    if (this._useMemory || !this._redis) {
      this._memory.set(record.id, record);
      return;
    }
    await this._redis.hset(REDIS_KEY, record.id, JSON.stringify(record));
  }
}

module.exports = new SeedStore();
