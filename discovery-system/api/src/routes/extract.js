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
    /** Which data types to extract */
    extract: Joi.array()
      .items(Joi.string().valid('text', 'links', 'images', 'metadata', 'structured'))
      .default(['text', 'links', 'metadata']),
  }).default(),
});

/**
 * POST /extract
 * Extracts structured data from a rendered page.
 */
router.post('/', validate(schema), async (req, res) => {
  const { url, options } = req.body;
  const requestId = uuidv4();
  logger.info({ msg: 'Extract request', requestId, url, extract: options.extract });

  const allowed = await robotsChecker.isAllowed(url, { respectRobots: options.respectRobots });
  if (!allowed) {
    return res.status(403).json({ error: 'robots.txt disallows this request', url });
  }

  let page;
  try {
    ({ page } = await browserPool.acquire());
    await page.goto(url, { waitUntil: options.waitUntil, timeout: options.timeout });

    const data = {};
    const types = options.extract;

    if (types.includes('text')) {
      data.text = await page.evaluate(() => document.body?.innerText?.trim() || '');
    }

    if (types.includes('links')) {
      data.links = await page.evaluate(() =>
        Array.from(document.querySelectorAll('a[href]')).map((a) => ({
          text: a.innerText.trim(),
          href: a.href,
          rel: a.rel || null,
        }))
      );
    }

    if (types.includes('images')) {
      data.images = await page.evaluate(() =>
        Array.from(document.querySelectorAll('img[src]')).map((img) => ({
          src: img.src,
          alt: img.alt || null,
          width: img.naturalWidth || null,
          height: img.naturalHeight || null,
        }))
      );
    }

    if (types.includes('metadata')) {
      data.metadata = await page.evaluate(() => {
        const meta = {};
        document.querySelectorAll('meta').forEach((m) => {
          const key = m.name || m.property || m.httpEquiv;
          if (key) {meta[key] = m.content;}
        });
        return {
          title: document.title,
          ...meta,
        };
      });
    }

    if (types.includes('structured')) {
      data.structured = await page.evaluate(() =>
        Array.from(document.querySelectorAll('script[type="application/ld+json"]'))
          .map((s) => {
            try { return JSON.parse(s.textContent); } catch { return null; }
          })
          .filter(Boolean)
      );
    }

    logger.info({ msg: 'Extract complete', requestId });
    return res.json({ requestId, url, data });
  } finally {
    if (page) {await browserPool.release(page);}
  }
});

module.exports = router;
