export type ManagedErrorCode =
  | "forbidden_plan"
  | "insufficient_credits"
  | "invalid_request"
  | "network_error"
  | "provider_error"
  | "rate_limited"
  | "request_in_progress"
  | "unauthenticated";

export class ManagedApiError extends Error {
  readonly code: ManagedErrorCode;
  readonly retryable: boolean;
  readonly status: number;

  constructor(
    code: ManagedErrorCode,
    message: string,
    status: number,
    retryable = false,
  ) {
    super(message);
    this.code = code;
    this.retryable = retryable;
    this.status = status;
  }
}

export class ManagedProviderError extends Error {
  readonly code: Exclude<
    ManagedErrorCode,
    "forbidden_plan" | "insufficient_credits" | "request_in_progress" | "unauthenticated"
  >;
  readonly retryable: boolean;

  constructor(
    code: Exclude<
      ManagedErrorCode,
      "forbidden_plan" | "insufficient_credits" | "request_in_progress" | "unauthenticated"
    >,
    message: string,
    retryable = false,
  ) {
    super(message);
    this.code = code;
    this.retryable = retryable;
  }
}

export function toManagedApiError(error: unknown): ManagedApiError {
  if (error instanceof ManagedApiError) {
    return error;
  }

  if (error instanceof ManagedProviderError) {
    const status =
      error.code === "rate_limited"
        ? 429
        : error.code === "network_error"
          ? 503
          : error.code === "invalid_request"
            ? 400
            : 502;
    return new ManagedApiError(error.code, error.message, status, error.retryable);
  }

  if (error instanceof Error) {
    return new ManagedApiError("provider_error", error.message, 500, false);
  }

  return new ManagedApiError(
    "provider_error",
    "Unknown managed generation error.",
    500,
    false,
  );
}

