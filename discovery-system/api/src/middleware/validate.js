'use strict';

/**
 * Factory that returns an Express middleware which validates req.body
 * against the provided Joi schema.
 *
 * @param {import('joi').Schema} schema - Joi schema to validate against.
 * @returns {import('express').RequestHandler}
 */
const validate = (schema) => (req, res, next) => {
  const { error, value } = schema.validate(req.body, {
    abortEarly: false,
    stripUnknown: true,
    convert: true,
  });

  if (error) {
    const details = error.details.map((d) => d.message);
    return res.status(400).json({ error: 'Validation error', details });
  }

  req.body = value;
  return next();
};

module.exports = { validate };
