'use strict';

/**
 * Jest test suite for Shadow Headless Browser REST API.
 *
 * The Playwright browser pool is mocked so no real browser is launched.
 * All page interactions return deterministic stub values.
 */

const request = require('supertest');

// ---------------------------------------------------------------------------
// Mock seedStore BEFORE requiring the app
// ---------------------------------------------------------------------------
jest.mock('../src/services/seedStore', () => {
  const store = new Map();
  let idCounter = 0;
  const makeEntry = (data) => ({
    id: `seed-${++idCounter}`,
    type: data.type || 'url',
    value: data.value || 'https://example.com',
    tags: data.tags || [],
    priority: data.priority != null ? data.priority : 5,
    addedAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
    enabled: data.enabled !== false,
    meta: data.meta || {},
  });

  return {
    init: jest.fn().mockResolvedValue(null),
    close: jest.fn().mockResolvedValue(null),
    add: jest.fn().mockImplementation((entry) => {
      const record = makeEntry(entry);
      store.set(record.id, record);
      return Promise.resolve(record);
    }),
    get: jest.fn().mockImplementation((id) => Promise.resolve(store.get(id) || null)),
    list: jest.fn().mockImplementation(() => Promise.resolve(Array.from(store.values()))),
    update: jest.fn().mockImplementation((id, patch) => {
      const existing = store.get(id);
      if (!existing) return Promise.resolve(null);
      const updated = { ...existing, ...patch, id, updatedAt: new Date().toISOString() };
      store.set(id, updated);
      return Promise.resolve(updated);
    }),
    remove: jest.fn().mockImplementation((id) => {
      const existed = store.has(id);
      store.delete(id);
      return Promise.resolve(existed);
    }),
    stats: jest.fn().mockResolvedValue({ total: 0, urls: 0, keywords: 0, enabled: 0, disabled: 0 }),
    _store: store,
  };
});

// ---------------------------------------------------------------------------
// Mock schedulerService BEFORE requiring the app
// ---------------------------------------------------------------------------
jest.mock('../src/services/schedulerService', () => {
  const jobs = new Map();
  let jCounter = 0;
  const makeJob = (name, type, cfg) => ({
    id: `job-${++jCounter}`,
    name,
    type,
    config: cfg,
    status: 'active',
    lastRun: null,
    nextRun: new Date(Date.now() + 60000).toISOString(),
    runCount: 0,
    createdAt: new Date().toISOString(),
    toJSON() { return { ...this, toJSON: undefined }; },
  });

  return {
    init: jest.fn(),
    close: jest.fn(),
    createIntervalJob: jest.fn().mockImplementation((name, mins) => {
      const job = makeJob(name, 'interval', { intervalMinutes: mins });
      jobs.set(job.id, job);
      return job;
    }),
    createCronJob: jest.fn().mockImplementation((name, expr) => {
      const job = makeJob(name, 'cron', { cronExpression: expr });
      jobs.set(job.id, job);
      return job;
    }),
    pauseJob: jest.fn().mockImplementation((id) => {
      const job = jobs.get(id);
      if (!job) return null;
      job.status = 'paused';
      return job;
    }),
    resumeJob: jest.fn().mockImplementation((id) => {
      const job = jobs.get(id);
      if (!job) return null;
      job.status = 'active';
      return job;
    }),
    removeJob: jest.fn().mockImplementation((id) => {
      const existed = jobs.has(id);
      jobs.delete(id);
      return existed;
    }),
    listJobs: jest.fn().mockImplementation(() => Array.from(jobs.values()).map((j) => j.toJSON())),
    getJob: jest.fn().mockImplementation((id) => {
      const j = jobs.get(id);
      return j ? j.toJSON() : null;
    }),
    googleCalendarSync: jest.fn().mockResolvedValue([]),
    _jobs: jobs,
  };
});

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

// ---------------------------------------------------------------------------
// GET /api/v1/seeds
// ---------------------------------------------------------------------------
describe('GET /api/v1/seeds', () => {
  it('returns empty seed list initially', async () => {
    const seedStore = require('../src/services/seedStore');
    seedStore.list.mockResolvedValueOnce([]);

    const res = await request(app).get('/api/v1/seeds');
    expect(res.status).toBe(200);
    expect(res.body).toHaveProperty('entries');
    expect(Array.isArray(res.body.entries)).toBe(true);
    expect(res.body).toHaveProperty('total');
  });

  it('returns seeds when present', async () => {
    const seedStore = require('../src/services/seedStore');
    seedStore.list.mockResolvedValueOnce([
      { id: 'seed-1', type: 'url', value: 'https://example.com', tags: [], priority: 5,
        addedAt: new Date().toISOString(), updatedAt: new Date().toISOString(), enabled: true, meta: {} },
    ]);

    const res = await request(app).get('/api/v1/seeds');
    expect(res.status).toBe(200);
    expect(res.body.total).toBe(1);
    expect(res.body.entries[0].value).toBe('https://example.com');
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/seeds
// ---------------------------------------------------------------------------
describe('POST /api/v1/seeds', () => {
  it('creates a seed entry', async () => {
    const res = await post('/api/v1/seeds', { type: 'url', value: 'https://example.com' });
    expect(res.status).toBe(201);
    expect(res.body).toHaveProperty('id');
    expect(res.body.type).toBe('url');
    expect(res.body.value).toBe('https://example.com');
  });

  it('creates a keyword seed', async () => {
    const res = await post('/api/v1/seeds', { type: 'keyword', value: 'machine learning' });
    expect(res.status).toBe(201);
    expect(res.body.type).toBe('keyword');
  });

  it('returns 400 when type is missing', async () => {
    const res = await post('/api/v1/seeds', { value: 'https://example.com' });
    expect(res.status).toBe(400);
    expect(res.body.error).toBe('Validation error');
  });

  it('returns 400 when value is missing', async () => {
    const res = await post('/api/v1/seeds', { type: 'url' });
    expect(res.status).toBe(400);
  });

  it('returns 400 for invalid type', async () => {
    const res = await post('/api/v1/seeds', { type: 'rss', value: 'https://example.com' });
    expect(res.status).toBe(400);
  });
});

// ---------------------------------------------------------------------------
// PUT /api/v1/seeds/:id
// ---------------------------------------------------------------------------
describe('PUT /api/v1/seeds/:id', () => {
  it('updates an existing seed', async () => {
    const seedStore = require('../src/services/seedStore');
    const existing = { id: 'seed-42', type: 'url', value: 'https://example.com', tags: [],
      priority: 5, addedAt: new Date().toISOString(), updatedAt: new Date().toISOString(), enabled: true, meta: {} };
    seedStore.update.mockResolvedValueOnce({ ...existing, value: 'https://updated.com', updatedAt: new Date().toISOString() });

    const res = await request(app).put('/api/v1/seeds/seed-42').send({ value: 'https://updated.com' }).set('Content-Type', 'application/json');
    expect(res.status).toBe(200);
    expect(res.body.value).toBe('https://updated.com');
  });

  it('returns 404 for unknown seed', async () => {
    const seedStore = require('../src/services/seedStore');
    seedStore.update.mockResolvedValueOnce(null);

    const res = await request(app).put('/api/v1/seeds/nonexistent').send({ enabled: false }).set('Content-Type', 'application/json');
    expect(res.status).toBe(404);
    expect(res.body.error).toBe('Seed not found');
  });

  it('returns 400 when body is empty', async () => {
    const res = await request(app).put('/api/v1/seeds/seed-42').send({}).set('Content-Type', 'application/json');
    expect(res.status).toBe(400);
  });
});

// ---------------------------------------------------------------------------
// DELETE /api/v1/seeds/:id
// ---------------------------------------------------------------------------
describe('DELETE /api/v1/seeds/:id', () => {
  it('deletes an existing seed', async () => {
    const seedStore = require('../src/services/seedStore');
    seedStore.remove.mockResolvedValueOnce(true);

    const res = await request(app).delete('/api/v1/seeds/seed-1');
    expect(res.status).toBe(200);
    expect(res.body.deleted).toBe(true);
  });

  it('returns 404 for unknown seed', async () => {
    const seedStore = require('../src/services/seedStore');
    seedStore.remove.mockResolvedValueOnce(false);

    const res = await request(app).delete('/api/v1/seeds/nonexistent');
    expect(res.status).toBe(404);
  });
});

// ---------------------------------------------------------------------------
// GET /api/v1/admin/status
// ---------------------------------------------------------------------------
describe('GET /api/v1/admin/status', () => {
  const ORIGINAL_ADMIN_TOKEN = process.env.ADMIN_TOKEN;

  afterEach(() => {
    if (ORIGINAL_ADMIN_TOKEN === undefined) {
      delete process.env.ADMIN_TOKEN;
    } else {
      process.env.ADMIN_TOKEN = ORIGINAL_ADMIN_TOKEN;
    }
  });

  it('returns 503 when ADMIN_TOKEN is not configured', async () => {
    delete process.env.ADMIN_TOKEN;
    const res = await request(app).get('/api/v1/admin/status');
    expect(res.status).toBe(503);
    expect(res.body.error).toBe('Admin not configured');
  });

  it('returns 401 when X-Admin-Token header is missing', async () => {
    process.env.ADMIN_TOKEN = 'secret-token';
    const res = await request(app).get('/api/v1/admin/status');
    expect(res.status).toBe(401);
    expect(res.body.error).toBe('Missing X-Admin-Token header');
  });

  it('returns 403 when X-Admin-Token is wrong', async () => {
    process.env.ADMIN_TOKEN = 'secret-token';
    const res = await request(app).get('/api/v1/admin/status').set('X-Admin-Token', 'wrong');
    expect(res.status).toBe(403);
    expect(res.body.error).toBe('Invalid admin token');
  });

  it('returns 200 with correct token', async () => {
    process.env.ADMIN_TOKEN = 'secret-token';
    const seedStore = require('../src/services/seedStore');
    seedStore.stats.mockResolvedValueOnce({ total: 0, urls: 0, keywords: 0, enabled: 0, disabled: 0 });

    const res = await request(app).get('/api/v1/admin/status').set('X-Admin-Token', 'secret-token');
    expect(res.status).toBe(200);
    expect(res.body).toHaveProperty('uptime');
    expect(res.body).toHaveProperty('memory');
    expect(res.body).toHaveProperty('browserPool');
    expect(res.body).toHaveProperty('seeds');
    expect(res.body).toHaveProperty('scheduler');
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/admin/runbook/trigger
// ---------------------------------------------------------------------------
describe('POST /api/v1/admin/runbook/trigger', () => {
  const ORIGINAL_ADMIN_TOKEN = process.env.ADMIN_TOKEN;

  afterEach(() => {
    if (ORIGINAL_ADMIN_TOKEN === undefined) {
      delete process.env.ADMIN_TOKEN;
    } else {
      process.env.ADMIN_TOKEN = ORIGINAL_ADMIN_TOKEN;
    }
  });

  it('returns 401 without token', async () => {
    process.env.ADMIN_TOKEN = 'secret-token';
    const res = await post('/api/v1/admin/runbook/trigger', { runbook: 'mission1', query: 'test' });
    expect(res.status).toBe(401);
  });

  it('returns 403 with wrong token', async () => {
    process.env.ADMIN_TOKEN = 'secret-token';
    const res = await request(app)
      .post('/api/v1/admin/runbook/trigger')
      .send({ runbook: 'mission1', query: 'test' })
      .set('Content-Type', 'application/json')
      .set('X-Admin-Token', 'wrong');
    expect(res.status).toBe(403);
  });

  it('returns 503 when ADMIN_TOKEN not configured', async () => {
    delete process.env.ADMIN_TOKEN;
    const res = await post('/api/v1/admin/runbook/trigger', { runbook: 'mission1', query: 'test' });
    expect(res.status).toBe(503);
  });
});

// ---------------------------------------------------------------------------
// GET /api/v1/tools — manifest
// ---------------------------------------------------------------------------
describe('GET /api/v1/tools', () => {
  it('returns tool manifest with tools array', async () => {
    const res = await request(app).get('/api/v1/tools');
    expect(res.status).toBe(200);
    expect(Array.isArray(res.body.tools)).toBe(true);
    expect(res.body.tools.length).toBeGreaterThan(0);
    expect(res.body.count).toBe(res.body.tools.length);
  });

  it('includes all expected tools', async () => {
    const res = await request(app).get('/api/v1/tools');
    const names = res.body.tools.map((t) => t.name);
    const expected = [
      'browser_search', 'browser_crawl', 'browser_snapshot',
      'browser_screenshot', 'browser_pdf', 'browser_extract',
      'browser_render', 'browser_retrieve', 'browser_validate',
      'browser_metadata', 'seed_add', 'seed_list', 'seed_update',
      'seed_delete', 'run_agent', 'trigger_runbook', 'get_system_status',
      'schedule_job', 'council_analyze',
    ];
    expected.forEach((name) => expect(names).toContain(name));
  });

  it('each tool has name, description, and parameters', async () => {
    const res = await request(app).get('/api/v1/tools');
    for (const tool of res.body.tools) {
      expect(typeof tool.name).toBe('string');
      expect(typeof tool.description).toBe('string');
      expect(tool.parameters).toBeDefined();
    }
  });
});

// ---------------------------------------------------------------------------
// GET /api/v1/tools/openapi.json
// ---------------------------------------------------------------------------
describe('GET /api/v1/tools/openapi.json', () => {
  it('returns a valid OpenAPI 3.1 spec', async () => {
    const res = await request(app).get('/api/v1/tools/openapi.json');
    expect(res.status).toBe(200);
    expect(res.body.openapi).toBe('3.1.0');
    expect(res.body.info).toBeDefined();
    expect(res.body.paths).toBeDefined();
    expect(res.body.paths['/api/v1/tools']).toBeDefined();
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/tools — unknown tool
// ---------------------------------------------------------------------------
describe('POST /api/v1/tools — unknown tool', () => {
  it('returns 400 for unknown tool name', async () => {
    const res = await post('/api/v1/tools', { tool: 'nonexistent_tool' });
    expect(res.status).toBe(400);
    expect(res.body.error).toMatch(/unknown tool/i);
    expect(Array.isArray(res.body.available_tools)).toBe(true);
  });

  it('returns 400 for missing tool field', async () => {
    const res = await post('/api/v1/tools', { input: {} });
    expect(res.status).toBe(400);
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/tools — seed tools (use mocked seedStore)
// ---------------------------------------------------------------------------
describe('POST /api/v1/tools — seed_add', () => {
  it('adds a seed entry via tools interface', async () => {
    const res = await post('/api/v1/tools', {
      tool: 'seed_add',
      input: { type: 'keyword', value: 'quantum computing', tags: ['tech'], priority: 8 },
    });
    expect(res.status).toBe(200);
    expect(res.body.success).toBe(true);
    expect(res.body.tool).toBe('seed_add');
    expect(res.body.output).toBeDefined();
    expect(res.body.metadata.duration_ms).toBeGreaterThanOrEqual(0);
  });
});

describe('POST /api/v1/tools — seed_list', () => {
  it('lists seeds via tools interface', async () => {
    const res = await post('/api/v1/tools', { tool: 'seed_list', input: {} });
    expect(res.status).toBe(200);
    expect(res.body.success).toBe(true);
    expect(res.body.tool).toBe('seed_list');
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/tools — get_system_status
// ---------------------------------------------------------------------------
describe('POST /api/v1/tools — get_system_status', () => {
  it('returns system status', async () => {
    const res = await post('/api/v1/tools', { tool: 'get_system_status', input: {} });
    expect(res.status).toBe(200);
    expect(res.body.success).toBe(true);
    expect(res.body.output.service).toBe('shadow-headless-api');
    expect(res.body.output.browserPool).toBeDefined();
  });
});

// ---------------------------------------------------------------------------
// POST /api/v1/tools — schedule_job
// ---------------------------------------------------------------------------
describe('POST /api/v1/tools — schedule_job', () => {
  it('creates a scheduled job', async () => {
    const res = await post('/api/v1/tools', {
      tool: 'schedule_job',
      input: { name: 'test-job', type: 'interval', intervalMinutes: 60 },
    });
    expect(res.status).toBe(200);
    expect(res.body.success).toBe(true);
    expect(res.body.output).toBeDefined();
  });
});
