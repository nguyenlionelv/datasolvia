import type { CSSProperties } from "react";

const paths = {
  dataset: "M4 4h16v16H4zM4 9h16M9 4v16M4 14h16",
  analysis: "M4 19h16M7 15V9m5 6V5m5 10v-4",
  preparation: "M4 7h16M4 17h16M8 4v6m8 4v6",
  version: "M4 8a8 8 0 1 1-1 7M4 3v5h5M12 7v5l3 2",
  upload: "M12 16V4m-5 5 5-5 5 5M4 16v4h16v-4",
  file: "M14 3H5v18h14V8zM14 3v5h5M8 12h8m-8 4h6",
  arrow: "m9 5 7 7-7 7",
  down: "m6 9 6 6 6-6",
  plus: "M12 5v14M5 12h14",
  close: "m6 6 12 12M6 18 18 6",
  menu: "M4 6h16M4 12h16M4 18h16",
  chat: "M20 15a3 3 0 0 1-3 3H9l-5 3V6a3 3 0 0 1 3-3h10a3 3 0 0 1 3 3zM8 8h8m-8 5h5",
  check: "m5 12 4 4L19 6",
  info: "M12 16v-5m0-4h.01M22 12A10 10 0 1 1 2 12a10 10 0 0 1 20 0",
  warning: "m12 3 10 18H2zM12 9v5m0 3h.01",
  send: "M12 19V5m-6 6 6-6 6 6",
  spark: "m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5z",
  link: "m9 15 6-6M8 12l-3 3a3 3 0 0 0 4 4l3-3M12 8l3-3a3 3 0 0 1 4 4l-3 3",
  refresh: "M20 8a8 8 0 1 0 0 8M20 3v5h-5",
} as const;

export type IconName = keyof typeof paths;

export function Icon({ name, size = 20, className, style }: {
  name: IconName;
  size?: number;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24"
      fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"
      strokeLinejoin="round" className={className} style={style}>
      <path d={paths[name]} />
    </svg>
  );
}
