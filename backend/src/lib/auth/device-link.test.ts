import { describe, expect, it } from "vitest";

import { normalizeUserCode } from "@/lib/auth/device-link";

describe("device link codes", () => {
  it("normalizes user-entered codes", () => {
    expect(normalizeUserCode("ab-cd efgh")).toBe("ABCDEFGH");
  });
});

