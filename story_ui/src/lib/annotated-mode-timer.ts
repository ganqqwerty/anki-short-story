/** Expected annotated generation duration in milliseconds. Exported for tests. */
export const EXPECTED_TIME_TO_PRODUCE_ANNOTATED_STORY = 60_000;

function formatCountdown(secondsRemaining: number): string {
  const minutes = Math.floor(secondsRemaining / 60);
  const seconds = secondsRemaining % 60;
  return `${minutes}:${seconds.toString().padStart(2, "0")}`;
}

function formatOverdueSeconds(overdueSeconds: number): string {
  return overdueSeconds === 1 ? "1 second" : `${overdueSeconds} seconds`;
}

export function getAnnotatedTimerMessage(elapsedMs: number): string {
  if (elapsedMs < EXPECTED_TIME_TO_PRODUCE_ANNOTATED_STORY) {
    const secondsRemaining = Math.ceil(
      (EXPECTED_TIME_TO_PRODUCE_ANNOTATED_STORY - elapsedMs) / 1_000,
    );
    return `Expected time left: ${formatCountdown(secondsRemaining)}`;
  }

  const overdueSeconds = Math.floor(
    (elapsedMs - EXPECTED_TIME_TO_PRODUCE_ANNOTATED_STORY) / 1_000,
  );
  return `oh, I took longer than expected by ${formatOverdueSeconds(overdueSeconds)}`;
}
