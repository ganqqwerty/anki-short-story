<script lang="ts">
  import type { HoboPromptResult, HoboState } from "$lib/types.js";
  import { startAsyncOp } from "$lib/async-jobs.js";
  import { logger } from "$lib/logger.js";
  import HoboBanner from "./HoboBanner.svelte";
  import PromptDisplay from "./PromptDisplay.svelte";
  import ProviderLinks from "./ProviderLinks.svelte";

  interface Props {
    hoboState: HoboState;
    getVisibleCardIds: () => number[];
  }

  let { hoboState, getVisibleCardIds }: Props = $props();

  let prompt = $state(hoboState.prompt);
  let providerUrls = $state(hoboState.provider_urls);
  let promptTooLong = $state(hoboState.prompt_too_long);
  let isRegenerating = $state(false);

  /**
   * Regenerate the hobo prompt after card removal or filter change.
   * Called from App.svelte when cards change.
   */
  export async function regeneratePrompt(): Promise<void> {
    const cardIds = getVisibleCardIds();
    if (cardIds.length === 0) {
      prompt = "No cards available. Adjust your filters to include more cards.";
      providerUrls = [];
      promptTooLong = false;
      return;
    }

    isRegenerating = true;
    try {
      const result = await startAsyncOp(
        "regenerate_hobo_prompt",
        { card_ids: cardIds },
      ) as HoboPromptResult;

      prompt = result.prompt;
      providerUrls = result.provider_urls;
      promptTooLong = result.prompt_too_long;
    } catch (e) {
      logger.error("Failed to regenerate hobo prompt", e);
      prompt = "Error regenerating prompt. Please try again.";
    } finally {
      isRegenerating = false;
    }
  }
</script>

<div class="mt-4">
  <HoboBanner reason={hoboState.reason} videoUrl={hoboState.video_url} />
  <PromptDisplay {prompt} isLoading={isRegenerating} />
  <ProviderLinks providers={providerUrls} {promptTooLong} />
</div>
