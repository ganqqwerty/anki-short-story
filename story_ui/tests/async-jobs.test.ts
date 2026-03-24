import { pycmdMock } from "./setup.js";
import {
  _clearPendingForTest,
  handleAsyncDone,
  handleAsyncProgress,
  startAsyncOp,
} from "$lib/async-jobs.js";

beforeEach(() => {
  _clearPendingForTest();
});

describe("startAsyncOp", () => {
  it("sends async_cmd via pycmd and returns a promise", () => {
    const promise = startAsyncOp("generate_story", { card_ids: [1] });
    expect(promise).toBeInstanceOf(Promise);
    expect(pycmdMock).toHaveBeenCalledTimes(1);
    const call = pycmdMock.mock.calls[0]?.[0] as string;
    expect(call).toMatch(/^async_cmd:/);
    const payload = JSON.parse(call.slice("async_cmd:".length));
    expect(payload.op).toBe("generate_story");
    expect(payload.payload).toEqual({ card_ids: [1] });
  });

  it("resolves when handleAsyncDone is called with ok: true", async () => {
    const promise = startAsyncOp("test_op", {});
    const call = pycmdMock.mock.calls[0]?.[0] as string;
    const { id } = JSON.parse(call.slice("async_cmd:".length));

    handleAsyncDone({ id, ok: true, result: { answer: 42 } });
    const result = await promise;
    expect(result).toEqual({ answer: 42 });
  });

  it("rejects when handleAsyncDone is called with ok: false", async () => {
    const promise = startAsyncOp("test_op", {});
    const call = pycmdMock.mock.calls[0]?.[0] as string;
    const { id } = JSON.parse(call.slice("async_cmd:".length));

    handleAsyncDone({ id, ok: false, error: "Something broke" });
    await expect(promise).rejects.toThrow("Something broke");
  });
});

describe("handleAsyncProgress", () => {
  it("calls onProgress callback when provided", () => {
    const onProgress = vi.fn();
    startAsyncOp("test_op", {}, onProgress);
    const call = pycmdMock.mock.calls[0]?.[0] as string;
    const { id } = JSON.parse(call.slice("async_cmd:".length));

    handleAsyncProgress({ id, progress: 50, message: "Halfway" });
    expect(onProgress).toHaveBeenCalledWith(50, "Halfway");
  });

  it("ignores progress for unknown job IDs", () => {
    // Should not throw
    handleAsyncProgress({ id: "unknown_id", progress: 50, message: "?" });
  });
});
