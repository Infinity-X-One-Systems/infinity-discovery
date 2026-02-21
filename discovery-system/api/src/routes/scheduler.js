'use strict';

/**
 * Scheduler router — public read + create; mutating operations require X-Admin-Token.
 *
 * Routes:
 *   GET    /jobs              list all jobs (public)
 *   GET    /jobs/:id          get job details (public)
 *   POST   /jobs              create a job
 *   DELETE /jobs/:id          remove a job (admin)
 *   PUT    /jobs/:id/pause    pause a job (admin)
 *   PUT    /jobs/:id/resume   resume a job (admin)
 *   GET    /calendar/sync     trigger Google Calendar sync (admin)
 */

const { Router } = require('express');
const Joi = require('joi');
const { validate } = require('../middleware/validate');
const schedulerService = require('../services/schedulerService');
const config = require('../config');
const logger = require('../logger');

const router = Router();

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/**
 * Inline admin-token check for routes that require it.
 * Returns 401/403/503 responses as appropriate.
 *
 * @param {import('express').Request} req
 * @param {import('express').Response} res
 * @returns {boolean} true if authorised, false if a response was sent.
 */
function requireAdmin(req, res) {
  const adminToken = process.env.ADMIN_TOKEN || config.adminToken || '';

  if (!adminToken) {
    res.status(503).json({ error: 'Admin not configured' });
    return false;
  }

  const provided = req.headers['x-admin-token'];
  if (!provided) {
    res.status(401).json({ error: 'Missing X-Admin-Token header' });
    return false;
  }

  if (provided !== adminToken) {
    res.status(403).json({ error: 'Invalid admin token' });
    return false;
  }

  return true;
}

// ---------------------------------------------------------------------------
// Joi schemas
// ---------------------------------------------------------------------------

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

// ---------------------------------------------------------------------------
// GET /jobs
// ---------------------------------------------------------------------------

/**
 * GET /jobs
 * Returns all scheduled jobs (public).
 */
router.get('/jobs', (_req, res) => {
  return res.json({ jobs: schedulerService.listJobs() });
});

// ---------------------------------------------------------------------------
// GET /jobs/:id
// ---------------------------------------------------------------------------

/**
 * GET /jobs/:id
 * Returns a specific scheduled job (public).
 */
router.get('/jobs/:id', (req, res) => {
  const job = schedulerService.getJob(req.params.id);
  if (!job) {return res.status(404).json({ error: 'Job not found', id: req.params.id });}
  return res.json(job);
});

// ---------------------------------------------------------------------------
// POST /jobs
// ---------------------------------------------------------------------------

/**
 * POST /jobs
 * Create a new scheduled job.
 */
router.post('/jobs', validate(jobSchema), (req, res) => {
  const { name, type, intervalMinutes, cronExpression } = req.body;
  let job;

  if (type === 'interval') {
    job = schedulerService.createIntervalJob(name, intervalMinutes, () => {
      logger.info({ msg: 'Scheduler job fired via /scheduler/jobs', name });
    });
  } else {
    job = schedulerService.createCronJob(name, cronExpression, () => {
      logger.info({ msg: 'Scheduler job fired via /scheduler/jobs', name });
    });
  }

  logger.info({ msg: 'POST /scheduler/jobs — job created', id: job.id, type });
  return res.status(201).json(job.toJSON ? job.toJSON() : job);
});

// ---------------------------------------------------------------------------
// DELETE /jobs/:id  (admin)
// ---------------------------------------------------------------------------

/**
 * DELETE /jobs/:id
 * Remove a scheduled job. Requires X-Admin-Token.
 */
router.delete('/jobs/:id', (req, res) => {
  if (!requireAdmin(req, res)) {return;}

  const removed = schedulerService.removeJob(req.params.id);
  if (!removed) {return res.status(404).json({ error: 'Job not found', id: req.params.id });}
  return res.json({ deleted: true, id: req.params.id });
});

// ---------------------------------------------------------------------------
// PUT /jobs/:id/pause  (admin)
// ---------------------------------------------------------------------------

/**
 * PUT /jobs/:id/pause
 * Pause a scheduled job. Requires X-Admin-Token.
 */
router.put('/jobs/:id/pause', (req, res) => {
  if (!requireAdmin(req, res)) {return;}

  const job = schedulerService.pauseJob(req.params.id);
  if (!job) {return res.status(404).json({ error: 'Job not found or already stopped', id: req.params.id });}
  return res.json(job.toJSON ? job.toJSON() : job);
});

// ---------------------------------------------------------------------------
// PUT /jobs/:id/resume  (admin)
// ---------------------------------------------------------------------------

/**
 * PUT /jobs/:id/resume
 * Resume a paused scheduled job. Requires X-Admin-Token.
 */
router.put('/jobs/:id/resume', (req, res) => {
  if (!requireAdmin(req, res)) {return;}

  const job = schedulerService.resumeJob(req.params.id);
  if (!job) {return res.status(404).json({ error: 'Job not found or not paused', id: req.params.id });}
  return res.json(job.toJSON ? job.toJSON() : job);
});

// ---------------------------------------------------------------------------
// GET /calendar/sync  (admin)
// ---------------------------------------------------------------------------

/**
 * GET /calendar/sync
 * Trigger Google Calendar sync. Requires X-Admin-Token.
 * Query params: calendarId (required)
 */
router.get('/calendar/sync', async (req, res) => {
  if (!requireAdmin(req, res)) {return;}

  const { calendarId } = req.query;
  if (!calendarId) {
    return res.status(400).json({ error: 'Validation error', details: ['calendarId query parameter is required'] });
  }

  const jobs = await schedulerService.googleCalendarSync(
    {},
    calendarId,
    (job) => logger.info({ msg: 'Calendar job fired', jobId: job.id })
  );

  return res.json({ synced: jobs.length, jobs });
});

module.exports = router;
