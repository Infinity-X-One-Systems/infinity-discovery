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
    fullPage: Joi.boolean().default(true),
    type: Joi.string().valid('png', 'jpeg').default('png'),
    quality: Joi.number().integer().min(1).max(100).default(80),
  }).default(),
});

/**
 * POST /screenshot
 * Renders a URL and returns a base64-encoded screenshot.
 */
router.post('/', validate(schema), async (req, res) => {
  const { url, options } = req.body;
  const requestId = uuidv4();
  logger.info({ msg: 'Screenshot request', requestId, url });

  const allowed = await robotsChecker.isAllowed(url, { respectRobots: options.respectRobots });
  if (!allowed) {
    return res.status(403).json({ error: 'robots.txt disallows this request', url });
  }

  let page;
  try {
    ({ page } = await browserPool.acquire());
    await page.goto(url, { waitUntil: options.waitUntil, timeout: options.timeout });

    const screenshotOpts = {
      fullPage: options.fullPage,
      type: options.type,
    };
    if (options.type === 'jpeg') {screenshotOpts.quality = options.quality;}

    const buffer = await page.screenshot(screenshotOpts);
    const base64 = buffer.toString('base64');

    logger.info({ msg: 'Screenshot complete', requestId, bytes: buffer.length });
    return res.json({
      requestId,
      url,
      type: options.type,
      encoding: 'base64',
      data: base64,
    });
  } finally {
    if (page) {await browserPool.release(page);}
  }
});

module.exports = router;
