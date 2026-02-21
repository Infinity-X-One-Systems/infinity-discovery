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
    format: Joi.string().valid('A4', 'A3', 'Letter').default('A4'),
    landscape: Joi.boolean().default(false),
    printBackground: Joi.boolean().default(true),
  }).default(),
});

/**
 * POST /pdf
 * Renders a URL and returns a base64-encoded PDF.
 */
router.post('/', validate(schema), async (req, res) => {
  const { url, options } = req.body;
  const requestId = uuidv4();
  logger.info({ msg: 'PDF request', requestId, url });

  const allowed = await robotsChecker.isAllowed(url, { respectRobots: options.respectRobots });
  if (!allowed) {
    return res.status(403).json({ error: 'robots.txt disallows this request', url });
  }

  let page;
  try {
    ({ page } = await browserPool.acquire());
    await page.goto(url, { waitUntil: options.waitUntil, timeout: options.timeout });

    const buffer = await page.pdf({
      format: options.format,
      landscape: options.landscape,
      printBackground: options.printBackground,
    });
    const base64 = buffer.toString('base64');

    logger.info({ msg: 'PDF complete', requestId, bytes: buffer.length });
    return res.json({ requestId, url, encoding: 'base64', data: base64 });
  } finally {
    if (page) {await browserPool.release(page);}
  }
});

module.exports = router;
