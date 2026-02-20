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
  query: Joi.string().min(1).max(500).required(),
  engine: Joi.string().valid('google', 'ddg', 'bing').default('google'),
  options: Joi.object({
    numResults: Joi.number().integer().min(1).max(50).default(10),
    safeSearch: Joi.boolean().default(true),
    language: Joi.string().max(10).default('en'),
    timeout: Joi.number().integer().min(1000).max(60000).default(config.timeouts.navigation),
    respectRobots: Joi.boolean().default(config.robots.respectRobots),
  }).default(),
});

/** @type {Object.<string, string>} Search engine URL templates */
const ENGINE_URLS = {
  google: (q) => `https://www.google.com/search?q=${encodeURIComponent(q)}&hl=en`,
  ddg: (q) => `https://duckduckgo.com/?q=${encodeURIComponent(q)}&kl=us-en`,
  bing: (q) => `https://www.bing.com/search?q=${encodeURIComponent(q)}&setlang=en`,
};

/**
 * Extracts search results from the current page according to engine.
 * @param {import('playwright').Page} page
 * @param {string} engine
 * @returns {Promise<Array<{title:string,url:string,snippet:string}>>}
 */
async function extractResults(page, engine) {
  if (engine === 'google') {
    return page.evaluate(() =>
      Array.from(document.querySelectorAll('div.g')).map((el) => ({
        title: el.querySelector('h3')?.innerText || '',
        url: el.querySelector('a')?.href || '',
        snippet: el.querySelector('div[data-sncf]')?.innerText || el.querySelector('.VwiC3b')?.innerText || '',
      })).filter((r) => r.url && r.title)
    );
  }

  if (engine === 'ddg') {
    return page.evaluate(() =>
      Array.from(document.querySelectorAll('[data-testid="result"]')).map((el) => ({
        title: el.querySelector('h2')?.innerText || '',
        url: el.querySelector('a[data-testid="result-title-a"]')?.href || '',
        snippet: el.querySelector('[data-result="snippet"]')?.innerText || '',
      })).filter((r) => r.url && r.title)
    );
  }

  // bing
  return page.evaluate(() =>
    Array.from(document.querySelectorAll('li.b_algo')).map((el) => ({
      title: el.querySelector('h2')?.innerText || '',
      url: el.querySelector('h2 a')?.href || '',
      snippet: el.querySelector('.b_caption p')?.innerText || '',
    })).filter((r) => r.url && r.title)
  );
}

/**
 * POST /search
 * Performs a web search using a headless browser and returns structured results.
 */
router.post('/', validate(schema), async (req, res) => {
  const { query, engine, options } = req.body;
  const requestId = uuidv4();
  logger.info({ msg: 'Search request', requestId, engine, query });

  const searchUrl = ENGINE_URLS[engine](query);
  const allowed = await robotsChecker.isAllowed(searchUrl, { respectRobots: options.respectRobots });
  if (!allowed) {
    return res.status(403).json({ error: 'robots.txt disallows this request', url: searchUrl });
  }

  let page;
  try {
    ({ page } = await browserPool.acquire());
    await page.goto(searchUrl, { waitUntil: 'domcontentloaded', timeout: options.timeout });
    const results = await extractResults(page, engine);

    logger.info({ msg: 'Search complete', requestId, engine, resultCount: results.length });
    return res.json({ requestId, engine, query, results: results.slice(0, options.numResults) });
  } finally {
    if (page) {await browserPool.release(page);}
  }
});

module.exports = router;
