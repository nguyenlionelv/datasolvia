import type { FastifyInstance } from "fastify";

export class GatewayError extends Error {
  constructor(
    readonly statusCode: number,
    readonly code: string,
    message: string,
    readonly retryable = false,
  ) {
    super(message);
  }
}

export function registerErrors(app: FastifyInstance): void {
  app.setErrorHandler((error, request, reply) => {
    if (error instanceof GatewayError) {
      return reply.code(error.statusCode).send({
        request_id: request.id,
        error: {
          code: error.code,
          message: error.message,
          retryable: error.retryable,
        },
      });
    }

    const statusCode = error instanceof Error && "statusCode" in error
      && typeof error.statusCode === "number" && error.statusCode < 500
      ? error.statusCode
      : 500;
    const tooLarge = statusCode === 413;

    return reply.code(statusCode).send({
      request_id: request.id,
      error: {
        code: tooLarge ? "FILE_TOO_LARGE" : statusCode < 500 ? "INVALID_REQUEST" : "INTERNAL_ERROR",
        message: tooLarge
          ? "File CSV vượt giới hạn 10 MB."
          : statusCode < 500 ? "Yêu cầu không hợp lệ." : "Không thể xử lý yêu cầu.",
        retryable: false,
      },
    });
  });
}
