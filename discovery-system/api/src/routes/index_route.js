'use strict';

const { Router } = require('express');
const Joi = require('joi');
const { v4: uuidv4 } = require('uuid');
const { validate } = require('../middleware/validate');
const robotsChecker = require('../services/robotsChecker');
const logger = require('../logger');
const config = require('../config');

const router = Router();

/** Lazily initialise Bull queue only when Redis is available */
let queue;

/** Maximum entries kept in the in-memory stub queue */
const STUB_MAX_SIZE = 10_000;

function getQueue() {
  if (queue) {return queue;}
  try {
    const Bull = require('bull');
    queue = new Bull(config.indexQueue.name, config.redis.url, {
      defaultJobOptions: { removeOnComplete: true, attempts: 3 },
    });
    return queue;
  } catch (err) {
    logger.warn({ msg: 'Bull queue unavailable — using in-memory stub', error: err.message });
    // Stub queue that records submitted URLs without Redis
    const submitted = [];
    queue = {
      add: async (data) => {
        if (submitted.length >= STUB_MAX_SIZE) {submitted.shift();}
        submitted.push(data);
        return { id: uuidv4() };
      },
      _submitted: submitted,
    };
    return queue;
  }
}

const schema = Joi.object({
  url: Joi.string().uri({ scheme: ['http', 'https'] }).required(),
  options: Joi.object({
    priority: Joi.number().integer().min(1).max(10).default(5),
    respectRobots: Joi.boolean().default(config.robots.respectRobots),
    tags: Joi.array().items(Joi.string().max(100)).default([]),
    metadata: Joi.object().default({}),
  }).default(),
});

/**
 * POST /index
 * Submits a URL into the discovery pipeline queue for background indexing.
 */
router.post('/', validate(schema), async (req, res) => {
  const { url, options } = req.body;
  const requestId = uuidv4();
  logger.info({ msg: 'Index request', requestId, url });

  const allowed = await robotsChecker.isAllowed(url, { respectRobots: options.respectRobots });
  if (!allowed) {
    return res.status(403).json({ error: 'robots.txt disallows this request', url });
  }

  const q = getQueue();
  const job = await q.add(
    { requestId, url, submittedAt: new Date().toISOString(), ...options },
    { priority: options.priority }
  );

  logger.info({ msg: 'URL queued for indexing', requestId, jobId: job.id, url });
  return res.status(202).json({ requestId, jobId: job.id, url, status: 'queued' });
});

module.exports = router;
