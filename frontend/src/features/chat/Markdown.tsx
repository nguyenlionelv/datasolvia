import ReactMarkdown from "react-markdown";

export function Markdown({ text }: { text: string }) {
  return <div className="markdown"><ReactMarkdown skipHtml components={{
    a: ({ href, children }) => href && /^https?:\/\//i.test(href)
      ? <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>
      : <span>{children}</span>,
    img: ({ alt }) => <span>{alt}</span>,
  }}>{text}</ReactMarkdown></div>;
}
