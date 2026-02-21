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
 * POST /metadata
 * Returns comprehensive page metadata: title, description, Open Graph tags,
 * Twitter Card tags, canonical URL, and schema.org structured data.
 */
router.post('/', validate(schema), async (req, res) => {
  const { url, options } = req.body;
  const requestId = uuidv4();
  logger.info({ msg: 'Metadata request', requestId, url });

  const allowed = await robotsChecker.isAllowed(url, { respectRobots: options.respectRobots });
  if (!allowed) {
    return res.status(403).json({ error: 'robots.txt disallows this request', url });
  }

  let page;
  try {
    ({ page } = await browserPool.acquire());
    await page.goto(url, { waitUntil: options.waitUntil, timeout: options.timeout });

    const metadata = await page.evaluate(() => {
      /** Helper to get a single meta tag value by attribute selector */
      const getMeta = (selector) =>
        document.querySelector(`meta[${selector}]`)?.content || null;

      const og = {};
      document.querySelectorAll('meta[property^="og:"]').forEach((m) => {
        og[m.getAttribute('property').replace('og:', '')] = m.content;
      });

      const twitter = {};
      document.querySelectorAll('meta[name^="twitter:"]').forEach((m) => {
        twitter[m.name.replace('twitter:', '')] = m.content;
      });

      const structured = Array.from(
        document.querySelectorAll('script[type="application/ld+json"]')
      )
        .map((s) => { try { return JSON.parse(s.textContent); } catch { return null; } })
        .filter(Boolean);

      return {
        title: document.title || null,
        description: getMeta('name="description"'),
        canonical: document.querySelector('link[rel="canonical"]')?.href || null,
        robots: getMeta('name="robots"'),
        author: getMeta('name="author"'),
        keywords: getMeta('name="keywords"'),
        viewport: getMeta('name="viewport"'),
        charset: document.characterSet || null,
        lang: document.documentElement.lang || null,
        og,
        twitter,
        structured,
      };
    });

    logger.info({ msg: 'Metadata complete', requestId });
    return res.json({ requestId, url, metadata });
  } finally {
    if (page) {await browserPool.release(page);}
  }
});

module.exports = router;
