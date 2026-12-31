import { describe, expect, it } from "vitest";

import githubFormatter from "../../eslint-github-formatter.mjs";

// The formatter strips the working directory, so a path that does not start with it is the
// simplest way to assert the message shape without depending on Node's `process` here.
const result = (messages, filePath = "/abs/src/App.tsx") => ({ filePath, messages });

describe("eslint github formatter", () => {
  it("emits one workflow command per message, with file and position", () => {
    const output = githubFormatter([
      result([
        {
          severity: 2,
          ruleId: "@typescript-eslint/no-unused-vars",
          message: "'unused' is assigned a value but never used.",
          line: 2,
          column: 9,
          endLine: 2,
          endColumn: 15,
        },
      ]),
    ]);

    expect(output.split("\n")[0]).toBe(
      "::error title=@typescript-eslint/no-unused-vars,file=/abs/src/App.tsx,line=2,col=9,endLine=2,endColumn=15::"
        + "'unused' is assigned a value but never used.",
    );
  });

  it("reports warnings as warnings", () => {
    const output = githubFormatter([
      result([{ severity: 1, ruleId: "no-console", message: "no console", line: 1, column: 1 }]),
    ]);

    expect(output.split("\n")[0]).toContain("::warning ");
  });

  it("escapes the message so commas and colons cannot break the header", () => {
    const output = githubFormatter([
      result([{ severity: 2, ruleId: null, message: "expected a, got b: see app.py", line: 1 }]),
    ]);

    expect(output).toContain("::expected a, got b: see app.py");
  });

  it("escapes newlines so a message cannot forge a second command", () => {
    const output = githubFormatter([
      result([{ severity: 2, ruleId: "x", message: "first\n::error::forged", line: 1 }]),
    ]);

    expect(output.split("\n")[0]).toContain("first%0A::error::forged");
  });

  it("escapes percent before the codes derived from it", () => {
    const output = githubFormatter([
      result([{ severity: 2, ruleId: "x", message: "100% done", line: 1 }]),
    ]);

    expect(output).toContain("::100%25 done");
  });

  it("summarises and ignores files with no messages", () => {
    const output = githubFormatter([
      result([]),
      result([{ severity: 2, ruleId: "x", message: "bad", line: 1 }]),
      result([{ severity: 1, ruleId: "x", message: "meh", line: 1 }]),
    ]);

    expect(output.split("\n").at(-1)).toBe("eslint: 1 error(s), 1 warning(s)");
  });
});
