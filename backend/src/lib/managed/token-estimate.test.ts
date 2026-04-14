import { describe, expect, it } from "vitest";

import {
  estimateMessageTokens,
  estimateTextTokens,
} from "@/lib/managed/token-estimate";

describe("token estimation", () => {
  it("estimates text tokens conservatively", () => {
    expect(estimateTextTokens("12345678")).toBe(2);
  });

  it("includes role overhead for message sequences", () => {
    expect(
      estimateMessageTokens([
        { role: "system", content: "rules" },
        { role: "user", content: "hello world" },
      ]),
    ).toBeGreaterThan(estimateTextTokens("ruleshello world"));
  });
});

