'use strict';

const { Router } = require('express');
const Joi = require('joi');
const { v4: uuidv4 } = require('uuid');
const { validate } = require('../middleware/validate');
const browserPool = require('../services/browserPool');
const robotsChecker = require('../services/robotsChecker');
const logger = require('../logger');
const config = require('../config');

const router = Router();

const schema = Joi.object({
  url: Joi.string().uri({ scheme: ['http', 'https'] }).required(),
  options: Joi.object({
    timeout: Joi.number().integer().min(1000).max(60000).default(config.timeouts.navigation),
    respectRobots: Joi.boolean().default(config.robots.respectRobots),
    waitUntil: Joi.string().valid('load', 'domcontentloaded', 'networkidle').default('load'),
  }).default(),
});

/**
 * POST /snapshot
 * Returns the full outer HTML of a page after JavaScript execution.
 */
router.post('/', validate(schema), async (req, res) => {
  const { url, options } = req.body;
  const requestId = uuidv4();
  logger.info({ msg: 'Snapshot request', requestId, url });

  const allowed = await robotsChecker.isAllowed(url, { respectRobots: options.respectRobots });
  if (!allowed) {
    return res.status(403).json({ error: 'robots.txt disallows this request', url });
  }

  let page;
  try {
    ({ page } = await browserPool.acquire());
    await page.goto(url, { waitUntil: options.waitUntil, timeout: options.timeout });
    const html = await page.content();

    logger.info({ msg: 'Snapshot complete', requestId, bytes: html.length });
    return res.json({ requestId, url, html });
  } finally {
    if (page) {await browserPool.release(page);}
  }
});

module.exports = router;
