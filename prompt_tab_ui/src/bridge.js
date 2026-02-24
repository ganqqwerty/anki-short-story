/**
 * Thin wrappers over pycmd() for Anki WebView bridge communication.
 * Registers window.on* callbacks for Python to call back into JS.
 */

/**
 * Send a command to Python via pycmd.
 * @param {string} command - The full command string (e.g. "prompt_save_state:{json}")
 */
export function sendBridgeCommand(command) {
  // pycmd is provided by Anki's WebView environment
  if (typeof pycmd !== "undefined") {
    pycmd(command);
  }
}

/**
 * Send the current state to Python (fire-and-forget).
 * @param {string} template - The current prompt template text
 * @param {Array} variables - The current variable list
 */
export function saveState(template, variables) {
  sendBridgeCommand(
    `prompt_save_state:${JSON.stringify({ template, variables })}`
  );
}

/**
 * Request template validation from Python.
 * @param {string} template - The template text to validate
 * @param {Array} variables - The current variable list
 */
export function validateTemplate(template, variables) {
  sendBridgeCommand(
    `prompt_validate:${JSON.stringify({ template, variables })}`
  );
}

/**
 * Request a prompt preview from Python.
 * @param {string} template - The template text to preview
 * @param {Array} variables - The current variable list
 */
export function previewTemplate(template, variables) {
  sendBridgeCommand(
    `prompt_preview:${JSON.stringify({ template, variables })}`
  );
}

/**
 * Request default template and variables from Python.
 */
export function resetDefaults() {
  sendBridgeCommand("prompt_reset_defaults");
}
