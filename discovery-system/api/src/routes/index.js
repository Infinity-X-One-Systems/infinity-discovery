'use strict';

const { Router } = require('express');
const searchRouter = require('./search');
const crawlRouter = require('./crawl');
const snapshotRouter = require('./snapshot');
const screenshotRouter = require('./screenshot');
const pdfRouter = require('./pdf');
const extractRouter = require('./extract');
const renderRouter = require('./render');
const retrieveRouter = require('./retrieve');
const validateRouter = require('./validate');
const metadataRouter = require('./metadata');
const indexRouter = require('./index_route');
const seedRouter = require('./seed');
const adminRouter = require('./admin');
const schedulerRouter = require('./scheduler');
const toolsRouter = require('./tools');

const router = Router();

router.use('/search', searchRouter);
router.use('/crawl', crawlRouter);
router.use('/snapshot', snapshotRouter);
router.use('/screenshot', screenshotRouter);
router.use('/pdf', pdfRouter);
router.use('/extract', extractRouter);
router.use('/render', renderRouter);
router.use('/retrieve', retrieveRouter);
router.use('/validate', validateRouter);
router.use('/metadata', metadataRouter);
router.use('/index', indexRouter);
router.use('/seeds', seedRouter);
router.use('/admin', adminRouter);
router.use('/scheduler', schedulerRouter);
router.use('/tools', toolsRouter);

module.exports = router;
