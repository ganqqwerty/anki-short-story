<script lang="ts">
  import { onDestroy } from "svelte";
  import { getAnnotatedTimerMessage } from "$lib/annotated-mode-timer.js";
  import type { AnnotatedStory, Card, CardMap, HoboPromptResult, Message, StoryConfig, StoryGenerateResult, TtsReadyResult, Tweak } from "$lib/types.js";
  import { startAsyncOp } from "$lib/async-jobs.js";
  import { ttsDownload } from "$lib/bridge.js";
  import { logger } from "$lib/logger.js";
  import { ttsState, loadAudio, setFilePath, play as ttsPlay, stop as ttsStop, invalidate as ttsInvalidate } from "$lib/tts-player.svelte.js";
  import AnnotatedStoryComponent from "./AnnotatedStory.svelte";
  import GenerateButton from "./GenerateButton.svelte";
  import PromptDisplay from "./PromptDisplay.svelte";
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
  let renderedPrompt = $state("");
  let isRenderingPrompt = $state(false);
  let showPrompt = $state(false);
  let rawLlmAnswer = $state("");
  let showRawAnswer = $state(false);
  let annotatedTimerMessage = $state("");

  let annotatedTimerHandle: ReturnType<typeof setInterval> | null = null;
  let annotatedTimerStartedAt = 0;

  let hasStory = $derived(storyHtml.length > 0 || storyData != null);
  let hasVisibleCards = $derived(getVisibleCardIds().length > 0);
  let debugMode = $derived(config.debug_mode);

  $effect(() => {
    cards;
    renderedPrompt = "";
    isRenderingPrompt = false;
    showPrompt = false;
    rawLlmAnswer = "";
    showRawAnswer = false;
  });

  onDestroy(() => {
    stopAnnotatedTimer();
  });

  function updateAnnotatedTimer(): void {
    annotatedTimerMessage = getAnnotatedTimerMessage(Date.now() - annotatedTimerStartedAt);
  }

  function startAnnotatedTimer(): void {
    stopAnnotatedTimer();
    annotatedTimerStartedAt = Date.now();
    updateAnnotatedTimer();
    annotatedTimerHandle = setInterval(updateAnnotatedTimer, 1_000);
  }

  function stopAnnotatedTimer(): void {
    if (annotatedTimerHandle !== null) {
      clearInterval(annotatedTimerHandle);
      annotatedTimerHandle = null;
    }
    annotatedTimerMessage = "";
  }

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
    rawLlmAnswer = "";
    showRawAnswer = false;
    ttsInvalidate();
    if (config.annotated_mode) {
      startAnnotatedTimer();
    }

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
      rawLlmAnswer = result.raw_llm_answer ?? "";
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
      stopAnnotatedTimer();
    }
  }

  async function handleTweak(index: number): Promise<void> {
    const tweak = tweaks[index];
    if (!tweak || !conversation) return;

    isTweaking = true;
    statusMessage = "Refining...";
    ttsInvalidate();
    if (config.annotated_mode) {
      startAnnotatedTimer();
    }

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
      rawLlmAnswer = result.raw_llm_answer ?? "";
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
      stopAnnotatedTimer();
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

  async function handleRenderPrompt(): Promise<void> {
    const cardIds = getVisibleCardIds();
    if (cardIds.length === 0) return;

    isRenderingPrompt = true;
    showPrompt = true;
    renderedPrompt = "";

    try {
      const result = await startAsyncOp(
        "regenerate_hobo_prompt",
        { card_ids: cardIds },
      ) as HoboPromptResult;

      renderedPrompt = result.prompt;
    } catch (e) {
      renderedPrompt = e instanceof Error ? e.message : "Failed to render prompt.";
      logger.error("Render prompt failed", e);
    } finally {
      isRenderingPrompt = false;
    }
  }

  function toggleRawAnswer(): void {
    showRawAnswer = !showRawAnswer;
  }
</script>

<div class="mt-4">
  <GenerateButton
    {isGenerating}
    {statusMessage}
    timerMessage={config.annotated_mode ? annotatedTimerMessage : ""}
    disabled={isTweaking || !hasVisibleCards}
    ongenerate={handleGenerate}
  />

  {#if debugMode}
    <div class="mt-3 flex flex-wrap gap-3">
      <button
        type="button"
        class="rounded border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 transition-colors hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-200 dark:hover:bg-gray-700"
        disabled={isGenerating || isTweaking || !hasVisibleCards || isRenderingPrompt}
        onclick={handleRenderPrompt}
      >
        {#if isRenderingPrompt}
          Rendering Prompt...
        {:else if showPrompt}
          Refresh Final Prompt
        {:else}
          Render Final Prompt
        {/if}
      </button>

      {#if rawLlmAnswer}
        <button
          type="button"
          class="rounded border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 transition-colors hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-200 dark:hover:bg-gray-700"
          disabled={isGenerating || isTweaking}
          onclick={toggleRawAnswer}
        >
          {#if showRawAnswer}
            Hide Raw LLM Answer
          {:else}
            Show Raw LLM Answer
          {/if}
        </button>
      {/if}
    </div>

    {#if showPrompt}
      <PromptDisplay prompt={renderedPrompt} isLoading={isRenderingPrompt} />
    {/if}

    {#if showRawAnswer}
      <PromptDisplay
        prompt={rawLlmAnswer}
        isLoading={false}
        title="Raw LLM answer:"
        copyLabel="Copy Raw Answer to Clipboard"
      />
    {/if}
  {/if}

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
