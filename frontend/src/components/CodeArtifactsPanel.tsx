import { useState } from "react";
import { Check, Copy, Download } from "lucide-react";
import type { CodeBundleItem } from "../types";

interface Props {
  bundles: CodeBundleItem[];
}

export function CodeArtifactsPanel({ bundles }: Props) {
  const [copiedFile, setCopiedFile] = useState<string | null>(null);

  if (bundles.length === 0) {
    return (
      <div style={{ color: "var(--text-muted)", fontSize: "0.88rem" }}>
        No code files generated for this run yet. Ask AgentFlow to build, create, or implement a
        script/tool to trigger the Builder Agent.
      </div>
    );
  }

  const handleCopyCode = async (filename: string, code: string) => {
    try {
      await navigator.clipboard.writeText(code);
      setCopiedFile(filename);
      setTimeout(() => setCopiedFile((prev) => (prev === filename ? null : prev)), 1800);
    } catch {
      // clipboard unavailable
    }
  };

  const handleDownloadFile = (filename: string, code: string) => {
    const blob = new Blob([code], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div>
      {bundles.map((bundle) => (
        <div key={bundle.step_index} style={{ marginBottom: 16 }}>
          {bundle.summary && (
            <p style={{ marginTop: 0, fontSize: "0.88rem", color: "var(--text-muted)" }}>
              {bundle.summary}
            </p>
          )}
          {bundle.files.map((file) => (
            <div key={`${bundle.step_index}-${file.filename}`} className="memory-block">
              <div className="subtask-head" style={{ marginBottom: 6 }}>
                <div>
                  <strong>{file.filename}</strong>{" "}
                  <span className="badge badge-queued" style={{ marginLeft: 6 }}>
                    {file.language}
                  </span>
                  <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", marginTop: 3 }}>
                    {file.purpose}
                  </div>
                </div>
                <div style={{ display: "flex", gap: 8 }}>
                  <button
                    type="button"
                    className="btn"
                    style={{ padding: "5px 10px", fontSize: "0.78rem" }}
                    onClick={() => handleCopyCode(file.filename, file.code)}
                  >
                    {copiedFile === file.filename ? <Check size={14} /> : <Copy size={14} />}
                    {copiedFile === file.filename ? "Copied" : "Copy"}
                  </button>
                  <button
                    type="button"
                    className="btn"
                    style={{ padding: "5px 10px", fontSize: "0.78rem" }}
                    onClick={() => handleDownloadFile(file.filename, file.code)}
                  >
                    <Download size={14} />
                    Download
                  </button>
                </div>
              </div>
              <pre className="memory-pre">{file.code}</pre>
              {file.run_instructions && (
                <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", marginTop: 8 }}>
                  Run: <code>{file.run_instructions}</code>
                </div>
              )}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
