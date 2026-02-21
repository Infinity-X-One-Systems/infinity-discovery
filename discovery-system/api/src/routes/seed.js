'use strict';

/**
 * Seed router — CRUD operations for the persistent seed list.
 *
 * Routes:
 *   GET    /          list seeds (query: type, enabled, tags, search, page, limit)
 *   POST   /          add a seed entry
 *   GET    /stats     seed list statistics
 *   POST   /bulk      bulk add entries
 *   DELETE /bulk      bulk delete entries
 *   GET    /:id       get a specific seed
 *   PUT    /:id       update a seed
 *   DELETE /:id       delete a seed
 */

const { Router } = require('express');
const Joi = require('joi');
const { validate } = require('../middleware/validate');
const seedStore = require('../services/seedStore');
const logger = require('../logger');

const router = Router();

// ---------------------------------------------------------------------------
// Joi schemas
// ---------------------------------------------------------------------------

const seedSchema = Joi.object({
  type: Joi.string().valid('url', 'keyword').required(),
  value: Joi.string().min(1).max(2048).required(),
  tags: Joi.array().items(Joi.string().max(64)).default([]),
  priority: Joi.number().integer().min(1).max(10).default(5),
  enabled: Joi.boolean().default(true),
  meta: Joi.object().default({}),
});

const updateSchema = Joi.object({
  type: Joi.string().valid('url', 'keyword'),
  value: Joi.string().min(1).max(2048),
  tags: Joi.array().items(Joi.string().max(64)),
  priority: Joi.number().integer().min(1).max(10),
  enabled: Joi.boolean(),
  meta: Joi.object(),
}).min(1);

const bulkAddSchema = Joi.object({
  entries: Joi.array().items(seedSchema).min(1).max(500).required(),
});

const bulkDeleteSchema = Joi.object({
  ids: Joi.array().items(Joi.string().uuid()).min(1).max(500).required(),
});

// ---------------------------------------------------------------------------
// GET /stats  (must be before /:id to avoid param capture)
// ---------------------------------------------------------------------------

/**
 * GET /stats
 * Returns aggregate statistics about the seed store.
 */
router.get('/stats', async (_req, res) => {
  const stats = await seedStore.stats();
  return res.json(stats);
});

// ---------------------------------------------------------------------------
// GET /
// ---------------------------------------------------------------------------

/**
 * GET /
 * Lists all seeds with optional query filters.
 */
router.get('/', async (req, res) => {
  const { type, enabled, tags, search, page = 1, limit = 50 } = req.query;
  const filters = {};
  if (type) {filters.type = type;}
  if (enabled !== undefined) {filters.enabled = enabled === 'true';}
  if (tags) {filters.tags = Array.isArray(tags) ? tags : [tags];}
  if (search) {filters.search = search;}

  let entries = await seedStore.list(filters);

  // Pagination
  const pageNum = Math.max(1, parseInt(page, 10) || 1);
  const limitNum = Math.min(200, Math.max(1, parseInt(limit, 10) || 50));
  const total = entries.length;
  const offset = (pageNum - 1) * limitNum;
  entries = entries.slice(offset, offset + limitNum);

  return res.json({ total, page: pageNum, limit: limitNum, entries });
});

// ---------------------------------------------------------------------------
// POST /
// ---------------------------------------------------------------------------

/**
 * POST /
 * Add a new seed entry.
 */
router.post('/', validate(seedSchema), async (req, res) => {
  const entry = await seedStore.add(req.body);
  logger.info({ msg: 'POST /seeds — seed created', id: entry.id });
  return res.status(201).json(entry);
});

// ---------------------------------------------------------------------------
// POST /bulk
// ---------------------------------------------------------------------------

/**
 * POST /bulk
 * Bulk add multiple seed entries.
 */
router.post('/bulk', validate(bulkAddSchema), async (req, res) => {
  const { entries } = req.body;
  const created = await Promise.all(entries.map((e) => seedStore.add(e)));
  logger.info({ msg: 'POST /seeds/bulk — seeds created', count: created.length });
  return res.status(201).json({ created: created.length, entries: created });
});

// ---------------------------------------------------------------------------
// DELETE /bulk
// ---------------------------------------------------------------------------

/**
 * DELETE /bulk
 * Bulk delete seed entries by id.
 */
router.delete('/bulk', validate(bulkDeleteSchema), async (req, res) => {
  const { ids } = req.body;
  const results = await Promise.all(ids.map((id) => seedStore.remove(id)));
  const deleted = results.filter(Boolean).length;
  logger.info({ msg: 'DELETE /seeds/bulk — seeds deleted', deleted });
  return res.json({ deleted, requested: ids.length });
});

// ---------------------------------------------------------------------------
// GET /:id
// ---------------------------------------------------------------------------

/**
 * GET /:id
 * Get a specific seed by id.
 */
router.get('/:id', async (req, res) => {
  const entry = await seedStore.get(req.params.id);
  if (!entry) {return res.status(404).json({ error: 'Seed not found', id: req.params.id });}
  return res.json(entry);
});

// ---------------------------------------------------------------------------
// PUT /:id
// ---------------------------------------------------------------------------

/**
 * PUT /:id
 * Update fields of an existing seed.
 */
router.put('/:id', validate(updateSchema), async (req, res) => {
  const updated = await seedStore.update(req.params.id, req.body);
  if (!updated) {return res.status(404).json({ error: 'Seed not found', id: req.params.id });}
  logger.info({ msg: 'PUT /seeds/:id — seed updated', id: req.params.id });
  return res.json(updated);
});

// ---------------------------------------------------------------------------
// DELETE /:id
// ---------------------------------------------------------------------------

/**
 * DELETE /:id
 * Delete a seed by id.
 */
router.delete('/:id', async (req, res) => {
  const removed = await seedStore.remove(req.params.id);
  if (!removed) {return res.status(404).json({ error: 'Seed not found', id: req.params.id });}
  logger.info({ msg: 'DELETE /seeds/:id — seed removed', id: req.params.id });
  return res.json({ deleted: true, id: req.params.id });
});

module.exports = router;
