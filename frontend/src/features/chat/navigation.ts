const resultPrefix = "#analysis/result/";

export function analysisResultHash(turnId: string): string {
  return `${resultPrefix}${encodeURIComponent(turnId)}`;
}

export function analysisResultAnchor(turnId: string): string {
  return `analysis/result/${turnId}`;
}

export function analysisResultFromHash(hash: string): string | null {
  if (!hash.startsWith(resultPrefix)) {
    return null;
  }

  try {
    return decodeURIComponent(hash.slice(resultPrefix.length)) || null;
  } catch {
    return null;
  }
}
