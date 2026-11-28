import { CSV_LIMIT_BYTES } from "@data-agent/contracts";

export function validateCsvFile(file: File): string | null {
  if (!file.name.toLowerCase().endsWith(".csv")) {
    return "Chỉ nhận file có phần mở rộng .csv. Hãy chọn lại file CSV.";
  }

  if (file.size === 0) {
    return "File đang trống. Hãy chọn CSV có nội dung.";
  }

  if (file.size > CSV_LIMIT_BYTES) {
    return "File vượt giới hạn 10 MB (10.000.000 bytes). Hãy chọn một CSV nhỏ hơn.";
  }

  return null;
}

export function formatBytes(bytes: number): string {
  if (bytes >= 1_000_000) {
    return `${(bytes / 1_000_000).toLocaleString("vi-VN", { maximumFractionDigits: 2 })} MB`;
  }

  return `${(bytes / 1_000).toLocaleString("vi-VN", { maximumFractionDigits: 1 })} KB`;
}
