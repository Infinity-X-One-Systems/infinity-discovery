'use strict';

/**
 * Admin router — protected by X-Admin-Token header.
 *
 * Middleware enforces:
 *   - 503 if ADMIN_TOKEN env var is not set
 *   - 401 if X-Admin-Token header is missing
 *   - 403 if X-Admin-Token value is incorrect
 *
 * Routes:
 *   GET    /status                   system status
 *   GET    /seeds                    list seeds (admin view)
 *   POST   /seeds                    create seed
 *   PUT    /seeds/:id                update seed
 *   DELETE /seeds/:id                delete seed
 *   GET    /scheduler/jobs           list scheduler jobs
 *   POST   /scheduler/jobs           create scheduler job
 *   PUT    /scheduler/jobs/:id/pause  pause a job
 *   PUT    /scheduler/jobs/:id/resume resume a job
 *   DELETE /scheduler/jobs/:id       remove a job
 *   POST   /runbook/trigger          proxy to discovery service runbook
 *   POST   /control                  control plane commands
 */

const { Router } = require('express');
const Joi = require('joi');
const axios = require('axios');
const { validate } = require('../middleware/validate');
const seedStore = require('../services/seedStore');
const schedulerService = require('../services/schedulerService');
const browserPool = require('../services/browserPool');
const config = require('../config');
const logger = require('../logger');

const router = Router();

// ---------------------------------------------------------------------------
// Auth middleware
// ---------------------------------------------------------------------------

/**
 * Require a valid X-Admin-Token header. Must be registered before any routes.
 */
router.use((req, res, next) => {
  const adminToken = process.env.ADMIN_TOKEN || config.adminToken || '';

  if (!adminToken) {
    return res.status(503).json({ error: 'Admin not configured' });
  }

  const provided = req.headers['x-admin-token'];
  if (!provided) {
    return res.status(401).json({ error: 'Missing X-Admin-Token header' });
  }

  if (provided !== adminToken) {
    return res.status(403).json({ error: 'Invalid admin token' });
  }

  return next();
});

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

const seedUpdateSchema = Joi.object({
  type: Joi.string().valid('url', 'keyword'),
  value: Joi.string().min(1).max(2048),
  tags: Joi.array().items(Joi.string().max(64)),
  priority: Joi.number().integer().min(1).max(10),
  enabled: Joi.boolean(),
  meta: Joi.object(),
}).min(1);

const jobSchema = Joi.object({
  name: Joi.string().min(1).max(255).required(),
  type: Joi.string().valid('interval', 'cron').required(),
  intervalMinutes: Joi.when('type', {
    is: 'interval',
    then: Joi.number().integer().min(1).max(1440).required(),
    otherwise: Joi.forbidden(),
  }),
  cronExpression: Joi.when('type', {
    is: 'cron',
    then: Joi.string().min(1).max(100).required(),
    otherwise: Joi.forbidden(),
  }),
});

const runbookSchema = Joi.object({
  runbook: Joi.string().valid('mission1', 'mission2').required(),
  query: Joi.string().min(1).max(500).required(),
  options: Joi.object().default({}),
});

const controlSchema = Joi.object({
  command: Joi.string().valid('pause_all', 'resume_all', 'stop_all', 'kill_switch', 'status').required(),
});

// ---------------------------------------------------------------------------
// GET /status
// ---------------------------------------------------------------------------

/**
 * GET /status
 * Returns system status including uptime, memory, browser pool, seeds, and scheduler.
 */
router.get('/status', async (_req, res) => {
  const [seedStats, schedulerJobs] = await Promise.all([
    seedStore.stats(),
    Promise.resolve(schedulerService.listJobs()),
  ]);

  return res.json({
    uptime: process.uptime(),
    memory: process.memoryUsage(),
    browserPool: browserPool.stats(),
    seeds: seedStats,
    scheduler: {
      jobs: schedulerJobs.length,
      active: schedulerJobs.filter((j) => j.status === 'active').length,
      paused: schedulerJobs.filter((j) => j.status === 'paused').length,
    },
    timestamp: new Date().toISOString(),
  });
});

// ---------------------------------------------------------------------------
// Seed management
// ---------------------------------------------------------------------------

/**
 * GET /seeds
 * List all seeds (admin view — all fields).
 */
router.get('/seeds', async (req, res) => {
  const { type, enabled, tags, search } = req.query;
  const filters = {};
  if (type) filters.type = type;
  if (enabled !== undefined) filters.enabled = enabled === 'true';
  if (tags) filters.tags = Array.isArray(tags) ? tags : [tags];
  if (search) filters.search = search;

  const entries = await seedStore.list(filters);
  return res.json({ total: entries.length, entries });
});

/**
 * POST /seeds
 * Create a new seed (admin allows full field control).
 */
router.post('/seeds', validate(seedSchema), async (req, res) => {
  const entry = await seedStore.add(req.body);
  logger.info({ msg: 'Admin POST /seeds — seed created', id: entry.id });
  return res.status(201).json(entry);
});

/**
 * PUT /seeds/:id
 * Update an existing seed.
 */
router.put('/seeds/:id', validate(seedUpdateSchema), async (req, res) => {
  const updated = await seedStore.update(req.params.id, req.body);
  if (!updated) return res.status(404).json({ error: 'Seed not found', id: req.params.id });
  return res.json(updated);
});

/**
 * DELETE /seeds/:id
 * Delete a seed.
 */
router.delete('/seeds/:id', async (req, res) => {
  const removed = await seedStore.remove(req.params.id);
  if (!removed) return res.status(404).json({ error: 'Seed not found', id: req.params.id });
  return res.json({ deleted: true, id: req.params.id });
});

// ---------------------------------------------------------------------------
// Scheduler management
// ---------------------------------------------------------------------------

/**
 * GET /scheduler/jobs
 * List all scheduled jobs.
 */
router.get('/scheduler/jobs', (_req, res) => {
  return res.json({ jobs: schedulerService.listJobs() });
});

/**
 * POST /scheduler/jobs
 * Create a new scheduled job.
 */
router.post('/scheduler/jobs', validate(jobSchema), (req, res) => {
  const { name, type, intervalMinutes, cronExpression } = req.body;
  let job;

  if (type === 'interval') {
    job = schedulerService.createIntervalJob(name, intervalMinutes, () => {
      logger.info({ msg: 'Scheduler job fired', name });
    });
  } else {
    job = schedulerService.createCronJob(name, cronExpression, () => {
      logger.info({ msg: 'Scheduler job fired', name });
    });
  }

  return res.status(201).json(job.toJSON ? job.toJSON() : job);
});

/**
 * PUT /scheduler/jobs/:id/pause
 * Pause a scheduled job.
 */
router.put('/scheduler/jobs/:id/pause', (req, res) => {
  const job = schedulerService.pauseJob(req.params.id);
  if (!job) return res.status(404).json({ error: 'Job not found or already stopped', id: req.params.id });
  return res.json(job.toJSON ? job.toJSON() : job);
});

/**
 * PUT /scheduler/jobs/:id/resume
 * Resume a paused job.
 */
router.put('/scheduler/jobs/:id/resume', (req, res) => {
  const job = schedulerService.resumeJob(req.params.id);
  if (!job) return res.status(404).json({ error: 'Job not found or not paused', id: req.params.id });
  return res.json(job.toJSON ? job.toJSON() : job);
});

/**
 * DELETE /scheduler/jobs/:id
 * Remove a scheduled job.
 */
router.delete('/scheduler/jobs/:id', (req, res) => {
  const removed = schedulerService.removeJob(req.params.id);
  if (!removed) return res.status(404).json({ error: 'Job not found', id: req.params.id });
  return res.json({ deleted: true, id: req.params.id });
});

// ---------------------------------------------------------------------------
// Runbook trigger
// ---------------------------------------------------------------------------

/**
 * POST /runbook/trigger
 * Proxy a runbook trigger to the discovery service.
 */
router.post('/runbook/trigger', validate(runbookSchema), async (req, res) => {
  const discoveryUrl = process.env.DISCOVERY_URL || config.discoveryUrl || 'http://discovery:8000';
  const endpoint = `${discoveryUrl}/api/v1/runbook/trigger`;

  try {
    logger.info({ msg: 'Triggering runbook', runbook: req.body.runbook, endpoint });
    const response = await axios.post(endpoint, req.body, { timeout: 30000 });
    return res.status(response.status).json(response.data);
  } catch (err) {
    const status = err.response ? err.response.status : null;
    if (status) {
      return res.status(status).json(err.response.data || { error: 'Discovery service error' });
    }
    logger.warn({ msg: 'Discovery service unavailable', error: err.message });
    return res.status(502).json({ error: 'Discovery service unavailable', details: err.message });
  }
});

// ---------------------------------------------------------------------------
// Control plane
// ---------------------------------------------------------------------------

/**
 * POST /control
 * Execute control plane commands against the scheduler.
 */
router.post('/control', validate(controlSchema), (req, res) => {
  const { command } = req.body;
  const jobs = schedulerService.listJobs();

  switch (command) {
    case 'pause_all': {
      const paused = jobs.filter((j) => j.status === 'active').map((j) => {
        schedulerService.pauseJob(j.id);
        return j.id;
      });
      return res.json({ command, paused: paused.length });
    }

    case 'resume_all': {
      const resumed = jobs.filter((j) => j.status === 'paused').map((j) => {
        schedulerService.resumeJob(j.id);
        return j.id;
      });
      return res.json({ command, resumed: resumed.length });
    }

    case 'stop_all':
    case 'kill_switch': {
      const stopped = jobs.map((j) => {
        schedulerService.removeJob(j.id);
        return j.id;
      });
      return res.json({ command, stopped: stopped.length });
    }

    case 'status':
    default: {
      const current = schedulerService.listJobs();
      return res.json({
        command,
        jobs: current.length,
        active: current.filter((j) => j.status === 'active').length,
        paused: current.filter((j) => j.status === 'paused').length,
      });
    }
  }
});

module.exports = router;
