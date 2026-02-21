'use strict';

/**
 * SchedulerService — manages timed discovery runs.
 *
 * Uses setInterval under the hood (no external cron dependency).
 * Supports:
 *  - interval scheduling: every N minutes (1–1440)
 *  - cron expression scheduling (simple HH:MM style, parsed inline)
 *  - pause/resume/status per job
 */

const { v4: uuidv4 } = require('uuid');
const logger = require('../logger');

/**
 * @typedef {'active'|'paused'|'stopped'} JobStatus
 * @typedef {'interval'|'cron'|'calendar'} JobType
 */

class SchedulerJob {
  /**
   * @param {{ id?: string, name: string, type: JobType, config: Object, callback: Function }} opts
   */
  constructor({ id, name, type, config, callback }) {
    this.id = id || uuidv4();
    this.name = name;
    this.type = type;
    this.config = config;
    /** @type {JobStatus} */
    this.status = 'active';
    this.lastRun = null;
    this.nextRun = null;
    this.runCount = 0;
    this.createdAt = new Date().toISOString();
    /** @private */
    this._callback = callback;
    /** @private */
    this._timer = null;
  }

  /** @returns {Object} Public-safe view of job (no callback). */
  toJSON() {
    return {
      id: this.id,
      name: this.name,
      type: this.type,
      config: this.config,
      status: this.status,
      lastRun: this.lastRun,
      nextRun: this.nextRun,
      runCount: this.runCount,
      createdAt: this.createdAt,
    };
  }
}

// ---------------------------------------------------------------------------
// Simple cron parser — supports "minute hour * * *" and "* * * * *" patterns.
// Returns ms until next fire, or null if pattern doesn't match.
// ---------------------------------------------------------------------------

/**
 * Parse a 5-field cron expression and return ms until next tick.
 * Only minute (0) and hour (1) fields are evaluated; others are wildcards.
 * @param {string} expression
 * @returns {number|null} Milliseconds until next execution, or null on error.
 */
function msUntilNextCron(expression) {
  try {
    const parts = expression.trim().split(/\s+/);
    if (parts.length < 5) {return null;}
    const [minField, hourField] = parts;

    const now = new Date();
    const candidate = new Date(now);
    candidate.setSeconds(0);
    candidate.setMilliseconds(0);
    candidate.setMinutes(candidate.getMinutes() + 1); // start searching from next minute

    // Search within 24 h window
    for (let i = 0; i < 1440; i++) {
      const m = candidate.getMinutes();
      const h = candidate.getHours();
      const minOk = minField === '*' || parseInt(minField, 10) === m;
      const hourOk = hourField === '*' || parseInt(hourField, 10) === h;
      if (minOk && hourOk) {return candidate - now;}
      candidate.setMinutes(candidate.getMinutes() + 1);
    }
    return null;
  } catch (_) {
    return null;
  }
}

// ---------------------------------------------------------------------------
// SchedulerService
// ---------------------------------------------------------------------------

class SchedulerService {
  constructor() {
    /** @type {Map<string, SchedulerJob>} */
    this._jobs = new Map();
    this._initialised = false;
  }

  /**
   * Start the scheduler.
   * @returns {void}
   */
  init() {
    if (this._initialised) {return;}
    this._initialised = true;
    logger.info({ msg: 'SchedulerService initialised' });
  }

  // ---------------------------------------------------------------------------
  // Job creation
  // ---------------------------------------------------------------------------

  /**
   * Create a job that fires every N minutes (1–1440).
   * @param {string} name
   * @param {number} intervalMinutes
   * @param {Function} callback
   * @returns {SchedulerJob}
   */
  createIntervalJob(name, intervalMinutes, callback) {
    const mins = Math.max(1, Math.min(1440, Math.round(intervalMinutes)));
    const intervalMs = mins * 60 * 1000;

    const job = new SchedulerJob({
      name,
      type: 'interval',
      config: { intervalMinutes: mins },
      callback,
    });

    job.nextRun = new Date(Date.now() + intervalMs).toISOString();
    job._timer = setInterval(() => this._runJob(job), intervalMs);
    job._timerType = 'interval';

    this._jobs.set(job.id, job);
    logger.info({ msg: 'Interval job created', id: job.id, name, intervalMinutes: mins });
    return job;
  }

  /**
   * Create a job from a cron expression (5-field standard cron).
   * @param {string} name
   * @param {string} cronExpression
   * @param {Function} callback
   * @returns {SchedulerJob}
   */
  createCronJob(name, cronExpression, callback) {
    const job = new SchedulerJob({
      name,
      type: 'cron',
      config: { cronExpression },
      callback,
    });

    this._scheduleCronJob(job);
    this._jobs.set(job.id, job);
    logger.info({ msg: 'Cron job created', id: job.id, name, cronExpression });
    return job;
  }

  // ---------------------------------------------------------------------------
  // Job lifecycle
  // ---------------------------------------------------------------------------

  /**
   * Pause a job — timer is cleared until resumed.
   * @param {string} id
   * @returns {SchedulerJob|null}
   */
  pauseJob(id) {
    const job = this._jobs.get(id);
    if (!job || job.status === 'stopped') {return null;}
    this._clearTimer(job);
    job.status = 'paused';
    job.nextRun = null;
    logger.info({ msg: 'Job paused', id });
    return job;
  }

  /**
   * Resume a paused job.
   * @param {string} id
   * @returns {SchedulerJob|null}
   */
  resumeJob(id) {
    const job = this._jobs.get(id);
    if (!job || job.status !== 'paused') {return null;}
    job.status = 'active';

    if (job.type === 'interval') {
      const intervalMs = job.config.intervalMinutes * 60 * 1000;
      job.nextRun = new Date(Date.now() + intervalMs).toISOString();
      job._timer = setInterval(() => this._runJob(job), intervalMs);
      job._timerType = 'interval';
    } else if (job.type === 'cron') {
      this._scheduleCronJob(job);
    }

    logger.info({ msg: 'Job resumed', id });
    return job;
  }

  /**
   * Remove and stop a job permanently.
   * @param {string} id
   * @returns {boolean}
   */
  removeJob(id) {
    const job = this._jobs.get(id);
    if (!job) {return false;}
    this._clearTimer(job);
    job.status = 'stopped';
    this._jobs.delete(id);
    logger.info({ msg: 'Job removed', id });
    return true;
  }

  /**
   * List all jobs.
   * @returns {Object[]}
   */
  listJobs() {
    return Array.from(this._jobs.values()).map((j) => j.toJSON());
  }

  /**
   * Get a specific job.
   * @param {string} id
   * @returns {Object|null}
   */
  getJob(id) {
    const job = this._jobs.get(id);
    return job ? job.toJSON() : null;
  }

  // ---------------------------------------------------------------------------
  // Google Calendar integration
  // ---------------------------------------------------------------------------

  /**
   * Reads upcoming events from Google Calendar and schedules a job per event.
   * Requires google-auth-library and googleapis packages. Returns stub array
   * if those packages are not available.
   *
   * @param {Object} credentials - Google OAuth2 credentials object.
   * @param {string} calendarId - Calendar ID (e.g. 'primary').
   * @param {Function} callback - Callback invoked at each event's start time.
   * @returns {Promise<Object[]>} Array of created SchedulerJob JSON objects.
   */
  async googleCalendarSync(credentials, calendarId, callback) {
    try {
      const { google } = require('googleapis');
      const { GoogleAuth } = require('google-auth-library');

      const auth = new GoogleAuth({ credentials, scopes: ['https://www.googleapis.com/auth/calendar.readonly'] });
      const calendar = google.calendar({ version: 'v3', auth });

      const now = new Date();
      const res = await calendar.events.list({
        calendarId,
        timeMin: now.toISOString(),
        maxResults: 50,
        singleEvents: true,
        orderBy: 'startTime',
      });

      const events = (res.data.items || []).filter((e) => e.start && e.start.dateTime);
      const scheduledJobs = [];

      for (const event of events) {
        const startMs = new Date(event.start.dateTime) - now;
        if (startMs <= 0) {continue;}

        const job = new SchedulerJob({
          name: event.summary || `calendar-event-${event.id}`,
          type: 'calendar',
          config: { eventId: event.id, calendarId, startTime: event.start.dateTime },
          callback,
        });

        job.nextRun = event.start.dateTime;
        job._timer = setTimeout(() => {
          this._runJob(job);
          this._clearTimer(job);
          job.status = 'stopped';
        }, startMs);
        job._timerType = 'timeout';

        this._jobs.set(job.id, job);
        scheduledJobs.push(job.toJSON());
      }

      logger.info({ msg: 'Google Calendar sync complete', jobsScheduled: scheduledJobs.length });
      return scheduledJobs;
    } catch (err) {
      const isModuleNotFound = err.code === 'MODULE_NOT_FOUND';
      logger.warn({
        msg: isModuleNotFound
          ? 'Google Calendar sync: googleapis/google-auth-library packages not installed — returning stub'
          : 'Google Calendar sync failed',
        error: err.message,
      });
      // Stub response when googleapis packages not available
      return [
        {
          id: uuidv4(),
          name: 'calendar-stub',
          type: 'calendar',
          config: { calendarId, stub: true },
          status: 'stopped',
          lastRun: null,
          nextRun: null,
          runCount: 0,
          createdAt: new Date().toISOString(),
        },
      ];
    }
  }

  /**
   * Stop all active jobs and clean up.
   * @returns {void}
   */
  close() {
    for (const job of this._jobs.values()) {
      this._clearTimer(job);
      job.status = 'stopped';
    }
    this._jobs.clear();
    this._initialised = false;
    logger.info({ msg: 'SchedulerService closed' });
  }

  // ---------------------------------------------------------------------------
  // Private helpers
  // ---------------------------------------------------------------------------

  /**
   * Execute a job's callback and update metadata.
   * @param {SchedulerJob} job
   */
  _runJob(job) {
    if (job.status !== 'active') {return;}
    job.lastRun = new Date().toISOString();
    job.runCount += 1;
    logger.info({ msg: 'Running scheduled job', id: job.id, name: job.name, runCount: job.runCount });
    try {
      job._callback(job.toJSON());
    } catch (err) {
      logger.error({ msg: 'Scheduled job callback error', id: job.id, error: err.message });
    }
  }

  /**
   * Schedule a cron-based job using a one-shot setTimeout that reschedules itself.
   * @param {SchedulerJob} job
   */
  _scheduleCronJob(job) {
    const delay = msUntilNextCron(job.config.cronExpression);
    if (delay === null || delay === undefined) {
      logger.warn({ msg: 'Could not parse cron expression', expression: job.config.cronExpression });
      return;
    }

    job.nextRun = new Date(Date.now() + delay).toISOString();
    job._timerType = 'timeout';
    job._timer = setTimeout(() => {
      this._runJob(job);
      if (job.status === 'active') {
        this._scheduleCronJob(job); // reschedule
      }
    }, delay);
  }

  /**
   * Clear any active timer on a job.
   * @param {SchedulerJob} job
   */
  _clearTimer(job) {
    if (job._timer !== null && job._timer !== undefined) {
      if (job._timerType === 'interval') {
        clearInterval(job._timer);
      } else {
        clearTimeout(job._timer);
      }
      job._timer = null;
      job._timerType = null;
    }
  }
}

module.exports = new SchedulerService();
