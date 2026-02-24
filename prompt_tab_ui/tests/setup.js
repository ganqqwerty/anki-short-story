import "@testing-library/jest-dom";

// Mock pycmd (Anki's bridge function) globally
global.pycmd = vi.fn();

// Reset between tests
beforeEach(() => {
  global.pycmd = vi.fn();
  // Clean up window callbacks
  delete window.onValidationResult;
  delete window.onPreviewResult;
  delete window.onDefaultsLoaded;
  delete window.__INITIAL_STATE__;
});
