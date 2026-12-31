// ESLint formatter that emits GitHub workflow commands; see docs/reference/annotations.md.

const escape = (value) => String(value)
  .replaceAll("%", "%25")
  .replaceAll("\r", "%0D")
  .replaceAll("\n", "%0A");

const escapeProperty = (value) => escape(value)
  .replaceAll(":", "%3A")
  .replaceAll(",", "%2C");

export default function githubFormatter(results) {
  let errors = 0;
  let warnings = 0;
  const lines = [];

  for (const result of results) {
    // Skip files that only matched ignore patterns; ESLint reports them with no messages.
    if (result.messages.length === 0) {
      continue;
    }
    // CI runs from the project root, which is what GitHub resolves relative paths against.
    const file = result.filePath.replace(`${process.cwd()}/`, "");

    for (const message of result.messages) {
      const kind = message.severity === 2 ? "error" : "warning";
      if (kind === "error") {
        errors += 1;
      } else {
        warnings += 1;
      }

      const properties = [
        `title=${escapeProperty(message.ruleId || "eslint")}`,
        `file=${escapeProperty(file)}`,
      ];
      if (message.line) {
        properties.push(`line=${message.line}`);
      }
      if (message.column) {
        properties.push(`col=${message.column}`);
      }
      if (message.endLine) {
        properties.push(`endLine=${message.endLine}`);
      }
      if (message.endColumn) {
        properties.push(`endColumn=${message.endColumn}`);
      }

      lines.push(`::${kind} ${properties.join(",")}::${escape(message.message)}`);
    }
  }

  lines.push(`eslint: ${errors} error(s), ${warnings} warning(s)`);
  return lines.join("\n");
}
