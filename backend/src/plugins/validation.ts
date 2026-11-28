export const idSchema = {
  type: "string",
  minLength: 1,
  maxLength: 128,
  pattern: "\\S",
} as const;

export const idempotencyHeaders = {
  type: "object",
  required: ["idempotency-key"],
  properties: {
    "idempotency-key": {
      type: "string",
      minLength: 1,
      maxLength: 128,
      pattern: "\\S",
    },
  },
} as const;
