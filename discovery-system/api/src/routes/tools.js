'use strict';

/**
 * Tools Router — Manus-style unified tool-call interface.
 *
 * Exposes a single POST /api/v1/tools endpoint that dispatches to any
 * capability in the system, making the Shadow Headless Browser API
 * command-able by:
 *   - Infinity Orchestrator (infinity-orchestrator GitHub App)
 *   - ChatGPT function calling / Custom GPT actions
 *   - GitHub Copilot Mobile
 *   - Any OpenAI-compatible agent
 *
 * GET  /api/v1/tools           — returns the full OpenAI-compatible tool manifest
 * POST /api/v1/tools           — invoke a tool
 * GET  /api/v1/tools/openapi.json — full OpenAPI 3.1 spec for plugin/GPT registration
 */

const { Router } = require('express');
const Joi = require('joi');
const axios = require('axios');
const { v4: uuidv4 } = require('uuid');

const { validate } = require('../middleware/validate');
const browserPool = require('../services/browserPool');
const robotsChecker = require('../services/robotsChecker');
const seedStore = require('../services/seedStore');
const schedulerService = require('../services/schedulerService');
const config = require('../config');
const logger = require('../logger');

const router = Router();

// ---------------------------------------------------------------------------
// Tool manifest — OpenAI-compatible function definitions
// ---------------------------------------------------------------------------

const TOOL_MANIFEST = [
  {
    name: 'browser_search',
    description: 'Search the web using a headless browser. Returns titles, URLs, and snippets. Supports Google, DuckDuckGo, and Bing.',
    parameters: {
      type: 'object',
      properties: {
        query: { type: 'string', description: 'Search query string', minLength: 1, maxLength: 500 },
        engine: { type: 'string', enum: ['google', 'ddg', 'bing'], default: 'google', description: 'Search engine to use' },
        numResults: { type: 'integer', minimum: 1, maximum: 50, default: 10, description: 'Number of results to return' },
        language: { type: 'string', default: 'en', description: 'Language code for results' },
      },
      required: ['query'],
    },
  },
  {
    name: 'browser_crawl',
    description: 'Deep-crawl a URL to the specified depth, returning all discovered page content and links.',
    parameters: {
      type: 'object',
      properties: {
        url: { type: 'string', format: 'uri', description: 'Starting URL to crawl' },
        depth: { type: 'integer', minimum: 0, maximum: 5, default: 1, description: 'Crawl depth (0 = single page)' },
        maxLinks: { type: 'integer', minimum: 1, maximum: 500, default: 50, description: 'Max links per page' },
      },
      required: ['url'],
    },
  },
  {
    name: 'browser_snapshot',
    description: 'Capture a full HTML snapshot of a URL, including JavaScript-rendered content.',
    parameters: {
      type: 'object',
      properties: {
        url: { type: 'string', format: 'uri' },
        timeout: { type: 'integer', minimum: 1000, maximum: 60000, default: 30000 },
      },
      required: ['url'],
    },
  },
  {
    name: 'browser_screenshot',
    description: 'Take a full-page screenshot of a URL. Returns base64-encoded PNG.',
    parameters: {
      type: 'object',
      properties: {
        url: { type: 'string', format: 'uri' },
        fullPage: { type: 'boolean', default: true },
      },
      required: ['url'],
    },
  },
  {
    name: 'browser_pdf',
    description: 'Generate a PDF of a URL. Returns base64-encoded PDF.',
    parameters: {
      type: 'object',
      properties: {
        url: { type: 'string', format: 'uri' },
      },
      required: ['url'],
    },
  },
  {
    name: 'browser_extract',
    description: 'Extract structured data from a URL (text content, links, metadata).',
    parameters: {
      type: 'object',
      properties: {
        url: { type: 'string', format: 'uri' },
        fields: {
          type: 'array',
          items: { type: 'string', enum: ['text', 'links', 'metadata', 'images'] },
          default: ['text', 'links', 'metadata'],
        },
      },
      required: ['url'],
    },
  },
  {
    name: 'browser_render',
    description: 'Return JavaScript-rendered HTML of a URL (waits for network idle).',
    parameters: {
      type: 'object',
      properties: {
        url: { type: 'string', format: 'uri' },
        waitFor: { type: 'string', description: 'CSS selector to wait for before capturing' },
      },
      required: ['url'],
    },
  },
  {
    name: 'browser_retrieve',
    description: 'Fetch raw page HTML and response headers from a URL.',
    parameters: {
      type: 'object',
      properties: {
        url: { type: 'string', format: 'uri' },
      },
      required: ['url'],
    },
  },
  {
    name: 'browser_validate',
    description: 'Validate a URL: checks accessibility, robots.txt compliance, and response status.',
    parameters: {
      type: 'object',
      properties: {
        url: { type: 'string', format: 'uri' },
      },
      required: ['url'],
    },
  },
  {
    name: 'browser_metadata',
    description: 'Extract Open Graph, Twitter Card, schema.org, and standard meta tags from a URL.',
    parameters: {
      type: 'object',
      properties: {
        url: { type: 'string', format: 'uri' },
      },
      required: ['url'],
    },
  },
  {
    name: 'seed_add',
    description: 'Add a URL or keyword to the universal seed list for continuous crawling.',
    parameters: {
      type: 'object',
      properties: {
        type: { type: 'string', enum: ['url', 'keyword'] },
        value: { type: 'string', minLength: 1, maxLength: 2048 },
        tags: { type: 'array', items: { type: 'string' }, default: [] },
        priority: { type: 'integer', minimum: 1, maximum: 10, default: 5 },
      },
      required: ['type', 'value'],
    },
  },
  {
    name: 'seed_list',
    description: 'List entries in the universal seed list with optional filters.',
    parameters: {
      type: 'object',
      properties: {
        type: { type: 'string', enum: ['url', 'keyword'] },
        enabled: { type: 'boolean' },
        search: { type: 'string', description: 'Substring search on value' },
        limit: { type: 'integer', minimum: 1, maximum: 1000, default: 100 },
      },
    },
  },
  {
    name: 'seed_update',
    description: 'Update a seed list entry by ID.',
    parameters: {
      type: 'object',
      properties: {
        id: { type: 'string', description: 'Seed entry UUID' },
        patch: {
          type: 'object',
          properties: {
            enabled: { type: 'boolean' },
            priority: { type: 'integer', minimum: 1, maximum: 10 },
            tags: { type: 'array', items: { type: 'string' } },
          },
        },
      },
      required: ['id', 'patch'],
    },
  },
  {
    name: 'seed_delete',
    description: 'Delete a seed list entry by ID.',
    parameters: {
      type: 'object',
      properties: {
        id: { type: 'string', description: 'Seed entry UUID to delete' },
      },
      required: ['id'],
    },
  },
  {
    name: 'run_agent',
    description: 'Run a specific discovery agent by name with a task payload.',
    parameters: {
      type: 'object',
      properties: {
        agent: {
          type: 'string',
          enum: [
            'SearchNavigatorAgent', 'CrawlerScoutAgent', 'DataIngestorAgent',
            'SemanticAnalyzerAgent', 'TrendDetectorAgent', 'StrategySynthesizerAgent',
            'SimulationOrchestratorAgent', 'ReportComposerAgent', 'ValidationGatekeeperAgent',
            'AutoRecommendDirectorAgent',
          ],
          description: 'Agent class name',
        },
        task: { type: 'object', description: 'Task payload for the agent' },
      },
      required: ['agent', 'task'],
    },
  },
  {
    name: 'trigger_runbook',
    description: 'Trigger Mission 1 (seed crawler) or Mission 2 (industry discovery) runbook.',
    parameters: {
      type: 'object',
      properties: {
        runbook: { type: 'string', enum: ['mission1', 'mission2'], description: 'Which mission to run' },
        query: { type: 'string', description: 'Optional seed query or focus topic' },
        options: { type: 'object', description: 'Mission-specific options (e.g. top_n_industries, max_depth)' },
      },
      required: ['runbook'],
    },
  },
  {
    name: 'get_system_status',
    description: 'Get full system health: service status, browser pool, queue depths, seed counts, scheduler jobs.',
    parameters: { type: 'object', properties: {} },
  },
  {
    name: 'schedule_job',
    description: 'Create a new scheduled discovery job.',
    parameters: {
      type: 'object',
      properties: {
        name: { type: 'string', minLength: 1, maxLength: 128 },
        type: { type: 'string', enum: ['interval', 'cron'], description: 'Schedule type' },
        intervalMinutes: { type: 'integer', minimum: 1, maximum: 1440, description: 'Minutes between runs (interval type)' },
        cronExpression: { type: 'string', description: '5-field cron expression (cron type)' },
      },
      required: ['name', 'type'],
    },
  },
  {
    name: 'council_analyze',
    description: 'Run the 12-agent multi-mind council analysis on a topic, question, or entity.',
    parameters: {
      type: 'object',
      properties: {
        query: { type: 'string', minLength: 1, maxLength: 2000, description: 'Topic or question for the council to analyze' },
        options: { type: 'object', description: 'Optional council configuration' },
      },
      required: ['query'],
    },
  },
];

// ---------------------------------------------------------------------------
// Joi schema for incoming tool calls
// ---------------------------------------------------------------------------

const toolCallSchema = Joi.object({
  tool: Joi.string().min(1).max(64).required(),
  input: Joi.object().default({}),
});

// ---------------------------------------------------------------------------
// GET /api/v1/tools — return tool manifest
// ---------------------------------------------------------------------------

router.get('/', (_req, res) => {
  res.json({
    tools: TOOL_MANIFEST,
    count: TOOL_MANIFEST.length,
    version: '1.0.0',
    description: 'Infinity Discovery — Universal Tool Interface (Manus-compatible)',
  });
});

// ---------------------------------------------------------------------------
// GET /api/v1/tools/openapi.json — OpenAPI 3.1 spec for ChatGPT / Copilot plugin
// ---------------------------------------------------------------------------

router.get('/openapi.json', (req, res) => {
  const baseUrl = `${req.protocol}://${req.get('host')}`;
  res.json(buildOpenAPISpec(baseUrl));
});

// ---------------------------------------------------------------------------
// POST /api/v1/tools — dispatch a tool call
// ---------------------------------------------------------------------------

router.post('/', validate(toolCallSchema), async (req, res) => {
  const { tool, input } = req.body;
  const startMs = Date.now();
  const requestId = req.id || uuidv4();

  logger.info({ msg: 'tool.called', requestId, tool, inputKeys: Object.keys(input) });

  const known = TOOL_MANIFEST.find((t) => t.name === tool);
  if (!known) {
    return res.status(400).json({
      error: 'Unknown tool',
      available_tools: TOOL_MANIFEST.map((t) => t.name),
    });
  }

  try {
    const output = await dispatch(tool, input, req);
    const duration_ms = Date.now() - startMs;

    logger.info({ msg: 'tool.success', requestId, tool, duration_ms });

    return res.json({
      tool,
      success: true,
      output,
      metadata: {
        duration_ms,
        timestamp: new Date().toISOString(),
        requestId,
      },
    });
  } catch (err) {
    const duration_ms = Date.now() - startMs;
    const status = err.status || err.statusCode || 500;
    const message = status < 500 ? err.message : 'Tool execution failed';

    logger.error({ msg: 'tool.error', requestId, tool, error: err.message, duration_ms });

    return res.status(status).json({
      tool,
      success: false,
      error: message,
      metadata: { duration_ms, timestamp: new Date().toISOString(), requestId },
    });
  }
});

// ---------------------------------------------------------------------------
// Tool dispatcher — routes tool name → internal handler
// ---------------------------------------------------------------------------

async function dispatch(tool, input, req) {
  switch (tool) {
    case 'browser_search':
      return dispatchToRoute(req, '/api/v1/search', { query: input.query, engine: input.engine || 'google', options: { numResults: input.numResults, language: input.language } });

    case 'browser_crawl':
      return dispatchToRoute(req, '/api/v1/crawl', { url: input.url, depth: input.depth ?? 1, options: { maxLinks: input.maxLinks } });

    case 'browser_snapshot':
      return dispatchToRoute(req, '/api/v1/snapshot', { url: input.url, options: { timeout: input.timeout } });

    case 'browser_screenshot':
      return dispatchToRoute(req, '/api/v1/screenshot', { url: input.url, options: { fullPage: input.fullPage !== false } });

    case 'browser_pdf':
      return dispatchToRoute(req, '/api/v1/pdf', { url: input.url });

    case 'browser_extract':
      return dispatchToRoute(req, '/api/v1/extract', { url: input.url, options: { fields: input.fields } });

    case 'browser_render':
      return dispatchToRoute(req, '/api/v1/render', { url: input.url, options: { waitFor: input.waitFor } });

    case 'browser_retrieve':
      return dispatchToRoute(req, '/api/v1/retrieve', { url: input.url });

    case 'browser_validate':
      return dispatchToRoute(req, '/api/v1/validate', { url: input.url });

    case 'browser_metadata':
      return dispatchToRoute(req, '/api/v1/metadata', { url: input.url });

    case 'seed_add': {
      return seedStore.add({
        type: input.type,
        value: input.value,
        tags: input.tags || [],
        priority: input.priority || 5,
        enabled: true,
        meta: {},
      });
    }

    case 'seed_list': {
      return seedStore.list({
        type: input.type,
        enabled: input.enabled,
        search: input.search,
        limit: input.limit || 100,
      });
    }

    case 'seed_update': {
      const updated = await seedStore.update(input.id, input.patch);
      if (!updated) {
        const err = new Error(`Seed ${input.id} not found`);
        err.status = 404;
        throw err;
      }
      return updated;
    }

    case 'seed_delete': {
      const removed = await seedStore.remove(input.id);
      if (!removed) {
        const err = new Error(`Seed ${input.id} not found`);
        err.status = 404;
        throw err;
      }
      return { deleted: true, id: input.id };
    }

    case 'run_agent':
      return proxyToDiscovery('/agent/run', { agent: input.agent, task: input.task });

    case 'trigger_runbook':
      return proxyToDiscovery('/runbook/trigger', {
        runbook: input.runbook,
        query: input.query,
        options: input.options || {},
      });

    case 'council_analyze':
      return proxyToDiscovery('/council/analyze', { query: input.query, options: input.options || {} });

    case 'get_system_status': {
      const stats = {
        service: 'shadow-headless-api',
        uptime: process.uptime(),
        timestamp: new Date().toISOString(),
        browserPool: browserPool.stats(),
        seedStats: await seedStore.stats(),
        schedulerJobs: schedulerService.listJobs().length,
      };
      // Best-effort: also pull discovery service health
      try {
        const discoveryUrl = config.discoveryUrl || 'http://discovery:8000';
        const r = await axios.get(`${discoveryUrl}/health`, { timeout: 3000 });
        stats.discovery = r.data;
      } catch (_) {
        stats.discovery = { status: 'unreachable' };
      }
      return stats;
    }

    case 'schedule_job': {
      const job = schedulerService.createIntervalJob(
        input.name,
        input.intervalMinutes || 60,
        () => logger.info({ msg: 'scheduled_job.fired', name: input.name }),
      );
      return job;
    }

    default: {
      const err = new Error(`No handler for tool: ${tool}`);
      err.status = 501;
      throw err;
    }
  }
}

// ---------------------------------------------------------------------------
// Internal helpers
// ---------------------------------------------------------------------------

/**
 * Route-level dispatch — performs a self-call to another Express route by
 * constructing a fake axios call to the same server (keeps business logic DRY).
 *
 * Uses config.internalBaseUrl when set, otherwise constructs from server config.
 */
async function dispatchToRoute(req, path, body) {
  const base = config.internalBaseUrl || `http://127.0.0.1:${config.server.port}`;
  try {
    const response = await axios.post(`${base}${path}`, body, {
      headers: { 'Content-Type': 'application/json' },
      timeout: config.timeouts.navigation + 5000,
    });
    return response.data;
  } catch (err) {
    if (err.response) {
      const e = new Error(err.response.data?.error || 'Internal route error');
      e.status = err.response.status;
      throw e;
    }
    throw err;
  }
}

/**
 * Proxy a tool call to the Python runbook service (port 8001).
 * The runbook service is the FastAPI app that triggers missions and council analysis.
 */
async function proxyToDiscovery(path, body) {
  const base = (config.runbookUrl || config.discoveryUrl || 'http://runbook:8001').replace(/\/$/, '');
  const timeoutMs = config.timeouts.discovery || 120_000;
  try {
    const response = await axios.post(`${base}/api/v1${path}`, body, {
      headers: { 'Content-Type': 'application/json' },
      timeout: timeoutMs,
    });
    return response.data;
  } catch (err) {
    if (err.response) {
      const e = new Error(err.response.data?.detail || err.response.data?.error || 'Discovery service error');
      e.status = err.response.status;
      throw e;
    }
    const e = new Error('Discovery service unreachable');
    e.status = 502;
    throw e;
  }
}

// ---------------------------------------------------------------------------
// OpenAPI 3.1 spec builder
// ---------------------------------------------------------------------------

function buildOpenAPISpec(baseUrl) {
  return {
    openapi: '3.1.0',
    info: {
      title: 'Infinity Discovery — Universal Tool Interface',
      description:
        'Manus-compatible tool interface for the Infinity Discovery Universal Discovery System. ' +
        'Enables ChatGPT function calling, Copilot Mobile, and Infinity Orchestrator to command ' +
        'every capability: headless browser, seed list, agents, runbooks, and scheduling.',
      version: '1.0.0',
      contact: { name: 'Infinity-X-One-Systems', url: 'https://github.com/Infinity-X-One-Systems' },
    },
    servers: [{ url: baseUrl, description: 'Infinity Discovery API' }],
    paths: {
      '/api/v1/tools': {
        get: {
          operationId: 'listTools',
          summary: 'List all available tools',
          tags: ['Tools'],
          responses: {
            200: {
              description: 'Tool manifest',
              content: { 'application/json': { schema: { type: 'object' } } },
            },
          },
        },
        post: {
          operationId: 'callTool',
          summary: 'Invoke a tool by name',
          tags: ['Tools'],
          requestBody: {
            required: true,
            content: {
              'application/json': {
                schema: {
                  type: 'object',
                  required: ['tool'],
                  properties: {
                    tool: {
                      type: 'string',
                      description: 'Tool name',
                      enum: TOOL_MANIFEST.map((t) => t.name),
                    },
                    input: {
                      type: 'object',
                      description: 'Tool-specific input parameters',
                    },
                  },
                },
              },
            },
          },
          responses: {
            200: {
              description: 'Tool result',
              content: {
                'application/json': {
                  schema: {
                    type: 'object',
                    properties: {
                      tool: { type: 'string' },
                      success: { type: 'boolean' },
                      output: { type: 'object' },
                      metadata: {
                        type: 'object',
                        properties: {
                          duration_ms: { type: 'integer' },
                          timestamp: { type: 'string', format: 'date-time' },
                          requestId: { type: 'string' },
                        },
                      },
                    },
                  },
                },
              },
            },
            400: { description: 'Unknown tool or invalid input' },
            502: { description: 'Downstream service unreachable' },
          },
        },
      },
    },
  };
}

module.exports = router;
