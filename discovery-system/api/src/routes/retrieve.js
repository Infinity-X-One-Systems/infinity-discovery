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
    includeHeaders: Joi.boolean().default(true),
  }).default(),
});

/**
 * POST /retrieve
 * Retrieves full page content along with response headers.
 */
router.post('/', validate(schema), async (req, res) => {
  const { url, options } = req.body;
  const requestId = uuidv4();
  logger.info({ msg: 'Retrieve request', requestId, url });

  const allowed = await robotsChecker.isAllowed(url, { respectRobots: options.respectRobots });
  if (!allowed) {
    return res.status(403).json({ error: 'robots.txt disallows this request', url });
  }

  let page;
  let responseHeaders = {};
  let status = null;

  try {
    ({ page } = await browserPool.acquire());

    const response = await page.goto(url, { waitUntil: options.waitUntil, timeout: options.timeout });

    if (response) {
      status = response.status();
      if (options.includeHeaders) {
        responseHeaders = response.headers();
      }
    }

    const html = await page.content();

    logger.info({ msg: 'Retrieve complete', requestId, status, bytes: html.length });
    return res.json({ requestId, url, status, headers: responseHeaders, html });
  } finally {
    if (page) {await browserPool.release(page);}
  }
});

module.exports = router;
