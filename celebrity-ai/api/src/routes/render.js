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
    waitUntil: Joi.string().valid('load', 'domcontentloaded', 'networkidle').default('networkidle'),
    waitForSelector: Joi.string().max(500).optional(),
    scripts: Joi.array().items(Joi.string()).default([]),
  }).default(),
});

/**
 * POST /render
 * Executes JavaScript on a page and returns the final rendered HTML.
 */
router.post('/', validate(schema), async (req, res) => {
  const { url, options } = req.body;
  const requestId = uuidv4();
  logger.info({ msg: 'Render request', requestId, url });

  const allowed = await robotsChecker.isAllowed(url, { respectRobots: options.respectRobots });
  if (!allowed) {
    return res.status(403).json({ error: 'robots.txt disallows this request', url });
  }

  let page;
  try {
    ({ page } = await browserPool.acquire());
    await page.goto(url, { waitUntil: options.waitUntil, timeout: options.timeout });

    if (options.waitForSelector) {
      await page.waitForSelector(options.waitForSelector, { timeout: config.timeouts.selector });
    }

    // Execute any caller-supplied evaluation scripts
    const scriptResults = [];
    for (const script of options.scripts) {
      // eslint-disable-next-line no-await-in-loop
      const result = await page.evaluate(script);
      scriptResults.push(result);
    }

    const html = await page.content();

    logger.info({ msg: 'Render complete', requestId, bytes: html.length });
    return res.json({ requestId, url, html, scriptResults });
  } finally {
    if (page) await browserPool.release(page);
  }
});

module.exports = router;
