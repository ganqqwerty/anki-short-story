import { describe, expect, it } from "vitest";

import {
  ManagedApiError,
  ManagedProviderError,
  toManagedApiError,
} from "@/lib/managed/errors";

describe("managed errors", () => {
  it("passes through API errors unchanged", () => {
    const error = new ManagedApiError("forbidden_plan", "No plan.", 403, false);
    expect(toManagedApiError(error)).toBe(error);
  });

  it("maps provider rate limits to HTTP 429", () => {
    const error = new ManagedProviderError("rate_limited", "Slow down.", true);
    const normalized = toManagedApiError(error);
    expect(normalized.code).toBe("rate_limited");
    expect(normalized.status).toBe(429);
    expect(normalized.retryable).toBe(true);
  });

  it("wraps generic errors as provider failures", () => {
    const normalized = toManagedApiError(new Error("boom"));
    expect(normalized.code).toBe("provider_error");
    expect(normalized.status).toBe(500);
  });
});

