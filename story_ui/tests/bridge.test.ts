import { pycmdMock } from "./setup.js";
import {
  openBrowser,
  openSettings,
  registerCallbacks,
  sendAsyncCmd,
  sendBridgeCommand,
  toggleViewMode,
  ttsDownload,
} from "$lib/bridge.js";

describe("sendBridgeCommand", () => {
  it("calls pycmd with the command string", () => {
    sendBridgeCommand("test_command");
    expect(pycmdMock).toHaveBeenCalledWith("test_command");
  });
});

describe("sendAsyncCmd", () => {
  it("sends async_cmd prefix with JSON payload", () => {
    sendAsyncCmd("job_1", "generate_story", { card_ids: [1, 2] });
    expect(pycmdMock).toHaveBeenCalledWith(
      'async_cmd:{"id":"job_1","op":"generate_story","payload":{"card_ids":[1,2]}}',
    );
  });
});

describe("simple commands", () => {
  it("openBrowser sends open_browser:<id>", () => {
    openBrowser(42);
    expect(pycmdMock).toHaveBeenCalledWith("open_browser:42");
  });

  it("openSettings sends open_settings", () => {
    openSettings();
    expect(pycmdMock).toHaveBeenCalledWith("open_settings");
  });

  it("toggleViewMode sends toggle_view_mode", () => {
    toggleViewMode();
    expect(pycmdMock).toHaveBeenCalledWith("toggle_view_mode");
  });

  it("ttsDownload sends tts_download:<path>", () => {
    ttsDownload("/tmp/story.mp3");
    expect(pycmdMock).toHaveBeenCalledWith("tts_download:/tmp/story.mp3");
  });
});

describe("registerCallbacks", () => {
  it("registers onAsyncProgress on window", () => {
    const handler = vi.fn();
    registerCallbacks({ onAsyncProgress: handler });
    expect(window.onAsyncProgress).toBe(handler);
  });

  it("registers onAsyncDone on window", () => {
    const handler = vi.fn();
    registerCallbacks({ onAsyncDone: handler });
    expect(window.onAsyncDone).toBe(handler);
  });
});
