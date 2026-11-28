import { Readable } from "node:stream";
import { CSV_LIMIT_BYTES } from "@data-agent/contracts";
import type { FastifyRequest } from "fastify";
import { GatewayError } from "./errors.js";

export const maxCSVBytes = CSV_LIMIT_BYTES;

export const multipartLimits = {
  fileSize: maxCSVBytes + 1,
  files: 1,
  fields: 1,
  parts: 2,
  fieldSize: 512,
  fieldNameSize: 32,
  headerPairs: 32,
};

export function multipartUpload(request: FastifyRequest) {
  const contentType = request.headers["content-type"] ?? "";
  const match = /boundary=(?:"([^"\r\n]+)"|([^;\s]+))/i.exec(contentType);
  const boundary = match?.[1] ?? match?.[2];

  if (!boundary || boundary.length > 70 || /[^\x20-\x7e]/.test(boundary)) {
    throw new GatewayError(400, "INVALID_MULTIPART", "Yêu cầu upload CSV không hợp lệ.");
  }

  const fields = { sessionId: "" };
  return { body: Readable.from(serializeParts(request, boundary, fields)), fields };
}

async function* serializeParts(
  request: FastifyRequest,
  boundary: string,
  fields: { sessionId: string },
) {
  let hasFile = false;
  let hasSession = false;

  try {
    for await (const part of request.parts()) {
      if (part.type === "field") {
        if (
          part.fieldname !== "session_id" || hasSession || part.valueTruncated
          || typeof part.value !== "string" || part.value.trim().length === 0
          || part.value.length > 128
        ) {
          throw invalidUpload();
        }

        hasSession = true;
        fields.sessionId = part.value;
        yield `--${boundary}\r\nContent-Disposition: form-data; name="session_id"\r\n\r\n`;
        yield part.value;
        yield "\r\n";
        continue;
      }

      if (part.fieldname !== "file" || hasFile) {
        throw invalidUpload();
      }

      if (!/\.csv$/i.test(part.filename)) {
        throw new GatewayError(415, "INVALID_FILE_TYPE", "Chỉ chấp nhận file CSV có phần mở rộng .csv.");
      }

      if (/[\u0000-\u001f\u007f]/.test(part.filename)) {
        throw invalidUpload();
      }

      hasFile = true;
      const filename = part.filename.replace(/\\/g, "\\\\").replace(/"/g, '\\"');
      yield `--${boundary}\r\nContent-Disposition: form-data; name="file"; filename="${filename}"\r\n`;
      yield `Content-Type: ${part.mimetype}\r\n\r\n`;
      let bytes = 0;

      for await (const chunk of part.file) {
        bytes += chunk.length;

        if (bytes > maxCSVBytes) {
          throw new GatewayError(413, "FILE_TOO_LARGE", "File CSV vượt giới hạn 10 MB.");
        }

        yield chunk;
      }

      if (part.file.truncated) {
        throw new GatewayError(413, "FILE_TOO_LARGE", "File CSV vượt giới hạn 10 MB.");
      }

      if (bytes === 0) {
        throw new GatewayError(400, "EMPTY_FILE", "File CSV không được rỗng.");
      }

      yield "\r\n";
    }
  } catch (error) {
    if (error instanceof GatewayError) {
      throw error;
    }

    throw invalidUpload();
  }

  if (!hasFile || !hasSession) {
    throw invalidUpload();
  }

  yield `--${boundary}--\r\n`;
}

function invalidUpload(): GatewayError {
  return new GatewayError(400, "INVALID_MULTIPART", "Upload cần một file CSV và một session_id hợp lệ.");
}
