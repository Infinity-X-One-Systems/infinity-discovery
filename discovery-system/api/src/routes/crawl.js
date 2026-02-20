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
  depth: Joi.number().integer().min(0).max(5).default(1),
  options: Joi.object({
    timeout: Joi.number().integer().min(1000).max(60000).default(config.timeouts.navigation),
    respectRobots: Joi.boolean().default(config.robots.respectRobots),
    maxLinks: Joi.number().integer().min(1).max(500).default(50),
    sameDomain: Joi.boolean().default(true),
    waitUntil: Joi.string().valid('load', 'domcontentloaded', 'networkidle').default('domcontentloaded'),
  }).default(),
});

/**
 * Recursively crawls a URL up to the specified depth.
 *
 * @param {string} startUrl
 * @param {number} maxDepth
 * @param {object} options
 * @returns {Promise<Array<{url:string, depth:number, title:string, content:string, links:string[], error?:string}>>}
 */
async function crawl(startUrl, maxDepth, options) {
  const visited = new Set();
  const results = [];
  const startOrigin = new URL(startUrl).origin;

  /**
   * @param {string} url
   * @param {number} currentDepth
   */
  async function crawlPage(url, currentDepth) {
    if (visited.has(url) || results.length >= options.maxLinks) {return;}
    visited.add(url);

    const allowed = await robotsChecker.isAllowed(url, { respectRobots: options.respectRobots });
    if (!allowed) {
      results.push({ url, depth: currentDepth, blocked: true, reason: 'robots.txt' });
      return;
    }

    let page;
    try {
      ({ page } = await browserPool.acquire());
      await page.goto(url, { waitUntil: options.waitUntil, timeout: options.timeout });

      const title = await page.title();
      const content = await page.evaluate(() => document.body?.innerText?.trim() || '');
      const links = await page.evaluate((origin, sameOnly) => {
        return Array.from(document.querySelectorAll('a[href]'))
          .map((a) => {
            try { return new URL(a.href, location.href).href; } catch { return null; }
          })
          .filter((href) => href && (!sameOnly || new URL(href).origin === origin));
      }, startOrigin, options.sameDomain);

      results.push({ url, depth: currentDepth, title, content: content.slice(0, 5000), links });

      if (currentDepth < maxDepth) {
        for (const link of links.slice(0, options.maxLinks)) {
          await crawlPage(link, currentDepth + 1);
        }
      }
    } catch (err) {
      results.push({ url, depth: currentDepth, error: err.message });
    } finally {
      if (page) {await browserPool.release(page);}
    }
  }

  await crawlPage(startUrl, 0);
  return results;
}

/**
 * POST /crawl
 * Crawls a URL to a given depth, respecting robots.txt.
 */
router.post('/', validate(schema), async (req, res) => {
  const { url, depth, options } = req.body;
  const requestId = uuidv4();
  logger.info({ msg: 'Crawl request', requestId, url, depth });

  const results = await crawl(url, depth, options);

  logger.info({ msg: 'Crawl complete', requestId, pages: results.length });
  return res.json({ requestId, url, depth, pages: results.length, results });
});

module.exports = router;
