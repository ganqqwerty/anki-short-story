<script lang="ts">
  import type { AnnotatedStory, Card, CardMap, Message, StoryConfig, StoryGenerateResult, TtsReadyResult, Tweak } from "$lib/types.js";
  import { startAsyncOp } from "$lib/async-jobs.js";
  import { ttsDownload } from "$lib/bridge.js";
  import { logger } from "$lib/logger.js";
  import { ttsState, loadAudio, setFilePath, play as ttsPlay, stop as ttsStop, invalidate as ttsInvalidate } from "$lib/tts-player.svelte.js";
  import AnnotatedStoryComponent from "./AnnotatedStory.svelte";
  import GenerateButton from "./GenerateButton.svelte";
  import StoryResult from "./StoryResult.svelte";
  import TweakButtons from "./TweakButtons.svelte";
  import TtsControls from "./TtsControls.svelte";

  interface Props {
    cards: Card[];
    tweaks: Tweak[];
    config: StoryConfig;
    getVisibleCardIds: () => number[];
  }

  let { cards, tweaks, config, getVisibleCardIds }: Props = $props();

  let isGenerating = $state(false);
  let isTweaking = $state(false);
  let statusMessage = $state("");
  let storyHtml = $state("");
  let storyData = $state<AnnotatedStory | undefined>();
  let cardMap = $state<CardMap | undefined>();
  let isAnnotated = $state(false);
  let conversation = $state<Message[] | null>(null);
  let ttsStatusMessage = $state("");

  let hasStory = $derived(storyHtml.length > 0 || storyData != null);
  let hasVisibleCards = $derived(getVisibleCardIds().length > 0);

  async function handleGenerate(): Promise<void> {
    const cardIds = getVisibleCardIds();
    if (cardIds.length === 0) return;

    isGenerating = true;
    statusMessage = "Preparing...";
    storyHtml = "";
    storyData = undefined;
    cardMap = undefined;
    isAnnotated = false;
    conversation = null;
    ttsInvalidate();

    try {
      const result = await startAsyncOp(
        "generate_story",
        { card_ids: cardIds },
        (_pct, msg) => { statusMessage = msg; },
      ) as StoryGenerateResult;

      storyHtml = result.story;
      storyData = result.story_data;
      cardMap = result.card_map;
      isAnnotated = result.annotated ?? false;
      conversation = result.conversation;
      statusMessage = "";

      const ttsText = result.story_text ?? result.story;
      if (config.tts_configured && config.tts_auto_generate) {
        await generateTts(ttsText);
      }
    } catch (e) {
      statusMessage = e instanceof Error ? e.message : "Generation failed";
      logger.error("Generate story failed", e);
    } finally {
      isGenerating = false;
    }
  }

  async function handleTweak(index: number): Promise<void> {
    const tweak = tweaks[index];
    if (!tweak || !conversation) return;

    isTweaking = true;
    statusMessage = "Refining...";
    ttsInvalidate();

    try {
      const result = await startAsyncOp(
        "tweak_story",
        { conversation, tweak_prompt: tweak.prompt },
        (_pct, msg) => { statusMessage = msg; },
      ) as StoryGenerateResult;

      storyHtml = result.story;
      storyData = result.story_data;
      cardMap = result.card_map;
      isAnnotated = result.annotated ?? false;
      conversation = result.conversation;
      statusMessage = "";

      const ttsText = result.story_text ?? result.story;
      if (config.tts_configured && config.tts_auto_generate) {
        await generateTts(ttsText);
      }
    } catch (e) {
      statusMessage = e instanceof Error ? e.message : "Tweak failed";
      logger.error("Tweak story failed", e);
    } finally {
      isTweaking = false;
    }
  }

  async function generateTts(text: string): Promise<void> {
    ttsStatusMessage = "Generating audio...";
    try {
      const result = await startAsyncOp(
        "tts_play",
        { text },
        (_pct, msg) => { ttsStatusMessage = msg; },
      ) as TtsReadyResult;

      loadAudio(result.audio_base64, result.mime_type);
      setFilePath(result.file_path);
      ttsStatusMessage = "";
    } catch (e) {
      ttsStatusMessage = e instanceof Error ? e.message : "TTS failed";
      logger.error("TTS generation failed", e);
    }
  }

  function handlePlay(): void {
    ttsPlay();
  }

  function handleStop(): void {
    ttsStop();
  }

  function handleDownload(): void {
    if (ttsState.filePath) {
      ttsDownload(ttsState.filePath);
    }
  }
</script>

<div class="mt-4">
  <GenerateButton
    {isGenerating}
    {statusMessage}
    disabled={isTweaking || !hasVisibleCards}
    ongenerate={handleGenerate}
  />

  {#if isAnnotated && storyData}
    <AnnotatedStoryComponent storyData={storyData} {cardMap} />
  {:else}
    <StoryResult
      {storyHtml}
      {cards}
      clickableWords={config.clickable_words}
    />
  {/if}

  {#if hasStory}
    <TweakButtons
      {tweaks}
      disabled={isGenerating || isTweaking}
      ontweak={handleTweak}
    />

    <TtsControls
      configured={config.tts_configured}
      hasAudio={ttsState.hasAudio}
      isPlaying={ttsState.isPlaying}
      statusMessage={ttsStatusMessage}
      onplay={handlePlay}
      onstop={handleStop}
      ondownload={handleDownload}
    />
  {/if}
</div>
