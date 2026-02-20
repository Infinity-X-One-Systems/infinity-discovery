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
    checkRobots: Joi.boolean().default(true),
    checkStatus: Joi.boolean().default(true),
  }).default(),
});

/**
 * POST /validate
 * Validates a URL for accessibility, HTTP status, and robots.txt compliance.
 */
router.post('/', validate(schema), async (req, res) => {
  const { url, options } = req.body;
  const requestId = uuidv4();
  logger.info({ msg: 'Validate request', requestId, url });

  const result = {
    requestId,
    url,
    accessible: false,
    status: null,
    robotsAllowed: null,
    issues: [],
  };

  // robots.txt check
  if (options.checkRobots) {
    const allowed = await robotsChecker.isAllowed(url, { respectRobots: options.respectRobots });
    result.robotsAllowed = allowed;
    if (!allowed) {result.issues.push('robots.txt disallows this URL');}
  }

  // HTTP reachability check
  if (options.checkStatus) {
    let page;
    try {
      ({ page } = await browserPool.acquire());
      const response = await page.goto(url, {
        waitUntil: 'domcontentloaded',
        timeout: options.timeout,
      });

      result.status = response ? response.status() : null;
      result.accessible = result.status !== null && result.status < 400;

      if (!result.accessible) {
        result.issues.push(`HTTP ${result.status} response`);
      }
    } catch (err) {
      result.accessible = false;
      result.issues.push(`Navigation error: ${err.message}`);
    } finally {
      if (page) {await browserPool.release(page);}
    }
  }

  result.valid = result.accessible && (result.robotsAllowed !== false);

  logger.info({ msg: 'Validate complete', requestId, valid: result.valid });
  return res.json(result);
});

module.exports = router;
