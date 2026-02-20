'use strict';

/**
 * Jest test suite for Shadow Headless Browser REST API.
 *
 * The Playwright browser pool is mocked so no real browser is launched.
 * All page interactions return deterministic stub values.
 */

const request = require('supertest');

// ---------------------------------------------------------------------------
// Mock browserPool BEFORE requiring the app so the module cache is populated
// ---------------------------------------------------------------------------
jest.mock('../src/services/browserPool', () => {
  /** Minimal Playwright Page stub */
  const makePage = (overrides = {}) => ({
    goto: jest.fn().mockResolvedValue({
      status: jest.fn().mockReturnValue(200),
      headers: jest.fn().mockReturnValue({ 'content-type': 'text/html' }),
    }),
    content: jest.fn().mockResolvedValue('<html><head><title>Test Page</title></head><body>Hello</body></html>'),
    title: jest.fn().mockResolvedValue('Test Page'),
    evaluate: jest.fn().mockResolvedValue([]),
    screenshot: jest.fn().mockResolvedValue(Buffer.from('fake-screenshot')),
    pdf: jest.fn().mockResolvedValue(Buffer.from('fake-pdf')),
    waitForSelector: jest.fn().mockResolvedValue(null),
    setDefaultTimeout: jest.fn(),
    context: jest.fn().mockReturnValue({ close: jest.fn().mockResolvedValue(null) }),
    on: jest.fn(),
    ...overrides,
  });

  return {
    init: jest.fn().mockResolvedValue(null),
    close: jest.fn().mockResolvedValue(null),
    stats: jest.fn().mockReturnValue([{ index: 0, pages: 0, connected: true }]),
    acquire: jest.fn().mockImplementation(() => Promise.resolve({ page: makePage(), entry: {}, proxyUsed: null })),
    release: jest.fn().mockResolvedValue(null),
    _makePage: makePage,
  };
});

// Mock robotsChecker to allow all URLs by default
jest.mock('../src/services/robotsChecker', () => ({
  isAllowed: jest.fn().mockResolvedValue(true),
  clearCache: jest.fn(),
}));

// Mock Bull queue used by /index route
jest.mock('bull', () =>
  jest.fn().mockImplementation(() => ({
    add: jest.fn().mockResolvedValue({ id: 'job-123' }),
  }))
);

const app = require('../src/index');
const robotsChecker = require('../src/services/robotsChecker');
const browserPool = require('../src/services/browserPool');

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------
const post = (path, body) => request(app).post(path).send(body).set('Content-Type', 'application/json');

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe('GET /health', () => {
  it('returns 200 with status ok', async () => {
    const res = await request(app).get('/health');
    expect(res.status).toBe(200);
    expect(res.body.status).toBe('ok');
    expect(res.body.service).toBe('shadow-headless-api');
    expect(Array.isArray(res.body.browserPool)).toBe(true);
  });
});

describe('404 handler', () => {
  it('returns 404 for unknown routes', async () => {
    const res = await request(app).get('/unknown');
    expect(res.status).toBe(404);
    expect(res.body.error).toBe('Not found');
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/search
// ---------------------------------------------------------------------------
describe('POST /api/v1/search', () => {
  beforeEach(() => {
    browserPool.acquire.mockImplementation(() => {
      const page = browserPool._makePage({
        evaluate: jest.fn().mockResolvedValue([
          { title: 'Result 1', url: 'https://example.com/1', snippet: 'Snippet 1' },
        ]),
      });
      return Promise.resolve({ page, entry: {}, proxyUsed: null });
    });
  });

  it('returns search results', async () => {
    const res = await post('/api/v1/search', { query: 'playwright testing', engine: 'google' });
    expect(res.status).toBe(200);
    expect(res.body).toHaveProperty('results');
    expect(res.body.engine).toBe('google');
  });

  it('defaults engine to google', async () => {
    const res = await post('/api/v1/search', { query: 'test' });
    expect(res.status).toBe(200);
    expect(res.body.engine).toBe('google');
  });

  it('returns 400 for missing query', async () => {
    const res = await post('/api/v1/search', { engine: 'ddg' });
    expect(res.status).toBe(400);
    expect(res.body.error).toBe('Validation error');
  });

  it('returns 400 for invalid engine', async () => {
    const res = await post('/api/v1/search', { query: 'test', engine: 'yahoo' });
    expect(res.status).toBe(400);
  });

  it('returns 403 when robots.txt disallows', async () => {
    robotsChecker.isAllowed.mockResolvedValueOnce(false);
    const res = await post('/api/v1/search', { query: 'test' });
    expect(res.status).toBe(403);
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/crawl
// ---------------------------------------------------------------------------
describe('POST /api/v1/crawl', () => {
  beforeEach(() => {
    browserPool.acquire.mockImplementation(() => {
      const page = browserPool._makePage({
        evaluate: jest.fn()
          .mockResolvedValueOnce('Page text content')
          .mockResolvedValueOnce(['https://example.com/page2']),
      });
      return Promise.resolve({ page, entry: {}, proxyUsed: null });
    });
  });

  it('returns crawl results', async () => {
    const res = await post('/api/v1/crawl', { url: 'https://example.com', depth: 0 });
    expect(res.status).toBe(200);
    expect(res.body).toHaveProperty('results');
    expect(res.body.url).toBe('https://example.com');
  });

  it('returns 400 for invalid URL', async () => {
    const res = await post('/api/v1/crawl', { url: 'not-a-url' });
    expect(res.status).toBe(400);
  });

  it('returns 400 for depth out of range', async () => {
    const res = await post('/api/v1/crawl', { url: 'https://example.com', depth: 10 });
    expect(res.status).toBe(400);
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/snapshot
// ---------------------------------------------------------------------------
describe('POST /api/v1/snapshot', () => {
  it('returns HTML snapshot', async () => {
    const res = await post('/api/v1/snapshot', { url: 'https://example.com' });
    expect(res.status).toBe(200);
    expect(res.body).toHaveProperty('html');
    expect(typeof res.body.html).toBe('string');
  });

  it('returns 400 for missing url', async () => {
    const res = await post('/api/v1/snapshot', {});
    expect(res.status).toBe(400);
  });

  it('returns 403 when robots disallows', async () => {
    robotsChecker.isAllowed.mockResolvedValueOnce(false);
    const res = await post('/api/v1/snapshot', { url: 'https://example.com' });
    expect(res.status).toBe(403);
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/screenshot
// ---------------------------------------------------------------------------
describe('POST /api/v1/screenshot', () => {
  it('returns base64 screenshot', async () => {
    const res = await post('/api/v1/screenshot', { url: 'https://example.com' });
    expect(res.status).toBe(200);
    expect(res.body.encoding).toBe('base64');
    expect(typeof res.body.data).toBe('string');
  });

  it('returns 400 for invalid url', async () => {
    const res = await post('/api/v1/screenshot', { url: 'bad' });
    expect(res.status).toBe(400);
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/pdf
// ---------------------------------------------------------------------------
describe('POST /api/v1/pdf', () => {
  it('returns base64 PDF', async () => {
    const res = await post('/api/v1/pdf', { url: 'https://example.com' });
    expect(res.status).toBe(200);
    expect(res.body.encoding).toBe('base64');
    expect(typeof res.body.data).toBe('string');
  });

  it('returns 403 when robots disallows', async () => {
    robotsChecker.isAllowed.mockResolvedValueOnce(false);
    const res = await post('/api/v1/pdf', { url: 'https://example.com' });
    expect(res.status).toBe(403);
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/extract
// ---------------------------------------------------------------------------
describe('POST /api/v1/extract', () => {
  beforeEach(() => {
    browserPool.acquire.mockImplementation(() => {
      const page = browserPool._makePage({
        evaluate: jest.fn()
          .mockResolvedValueOnce('Page text')                         // text
          .mockResolvedValueOnce([{ text: 'Link', href: 'https://example.com', rel: null }]) // links
          .mockResolvedValueOnce({ title: 'Test Page', description: 'desc' })                // metadata
      });
      return Promise.resolve({ page, entry: {}, proxyUsed: null });
    });
  });

  it('extracts text, links, and metadata by default', async () => {
    const res = await post('/api/v1/extract', { url: 'https://example.com' });
    expect(res.status).toBe(200);
    expect(res.body).toHaveProperty('data');
  });

  it('returns 400 for missing url', async () => {
    const res = await post('/api/v1/extract', {});
    expect(res.status).toBe(400);
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/render
// ---------------------------------------------------------------------------
describe('POST /api/v1/render', () => {
  it('returns rendered HTML', async () => {
    const res = await post('/api/v1/render', { url: 'https://example.com' });
    expect(res.status).toBe(200);
    expect(res.body).toHaveProperty('html');
    expect(res.body).toHaveProperty('scriptResults');
  });

  it('returns 403 when robots disallows', async () => {
    robotsChecker.isAllowed.mockResolvedValueOnce(false);
    const res = await post('/api/v1/render', { url: 'https://example.com' });
    expect(res.status).toBe(403);
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/retrieve
// ---------------------------------------------------------------------------
describe('POST /api/v1/retrieve', () => {
  it('returns html and headers', async () => {
    const res = await post('/api/v1/retrieve', { url: 'https://example.com' });
    expect(res.status).toBe(200);
    expect(res.body).toHaveProperty('html');
    expect(res.body).toHaveProperty('headers');
    expect(res.body.status).toBe(200);
  });

  it('returns 400 for invalid url', async () => {
    const res = await post('/api/v1/retrieve', { url: 'ftp://bad' });
    expect(res.status).toBe(400);
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/validate
// ---------------------------------------------------------------------------
describe('POST /api/v1/validate', () => {
  it('validates an accessible URL', async () => {
    const res = await post('/api/v1/validate', { url: 'https://example.com' });
    expect(res.status).toBe(200);
    expect(res.body).toHaveProperty('accessible');
    expect(res.body).toHaveProperty('valid');
  });

  it('flags robots disallowed URLs', async () => {
    robotsChecker.isAllowed.mockResolvedValueOnce(false);
    const res = await post('/api/v1/validate', { url: 'https://example.com' });
    expect(res.status).toBe(200);
    expect(res.body.robotsAllowed).toBe(false);
    expect(res.body.valid).toBe(false);
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/metadata
// ---------------------------------------------------------------------------
describe('POST /api/v1/metadata', () => {
  beforeEach(() => {
    browserPool.acquire.mockImplementation(() => {
      const page = browserPool._makePage({
        evaluate: jest.fn().mockResolvedValue({
          title: 'Test Page',
          description: 'A test page',
          canonical: 'https://example.com',
          og: { title: 'OG Title', description: 'OG Desc' },
          twitter: { card: 'summary' },
          structured: [],
        }),
      });
      return Promise.resolve({ page, entry: {}, proxyUsed: null });
    });
  });

  it('returns page metadata', async () => {
    const res = await post('/api/v1/metadata', { url: 'https://example.com' });
    expect(res.status).toBe(200);
    expect(res.body).toHaveProperty('metadata');
    expect(res.body.metadata.title).toBe('Test Page');
    expect(res.body.metadata.og).toBeDefined();
  });

  it('returns 400 for missing url', async () => {
    const res = await post('/api/v1/metadata', {});
    expect(res.status).toBe(400);
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/index
// ---------------------------------------------------------------------------
describe('POST /api/v1/index', () => {
  it('queues a URL for indexing', async () => {
    const res = await post('/api/v1/index', { url: 'https://example.com' });
    expect(res.status).toBe(202);
    expect(res.body.status).toBe('queued');
    expect(res.body).toHaveProperty('jobId');
  });

  it('returns 403 when robots disallows', async () => {
    robotsChecker.isAllowed.mockResolvedValueOnce(false);
    const res = await post('/api/v1/index', { url: 'https://example.com' });
    expect(res.status).toBe(403);
  });

  it('returns 400 for invalid url', async () => {
    const res = await post('/api/v1/index', { url: 'not-a-url' });
    expect(res.status).toBe(400);
  });
});
