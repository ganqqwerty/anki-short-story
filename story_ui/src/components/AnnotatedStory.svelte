<script lang="ts">
  import { onMount } from "svelte";
  import type { AnnotatedStory as AnnotatedStoryType, AnnotatedSentence, AnnotatedToken, CardMap, CardMapEntry } from "$lib/types.js";
  import { openBrowser } from "$lib/bridge.js";
  import WordTooltip from "./WordTooltip.svelte";

  interface Props {
    storyData: AnnotatedStoryType;
    cardMap?: CardMap;
  }

  let { storyData, cardMap }: Props = $props();

  let selectedTokenIndex = $state<string | null>(null);
  let selectedCardEntry = $state<CardMapEntry | undefined>(undefined);
  let openTranslationIndex = $state<string | null>(null);

  function tokenKey(pi: number, si: number, ti: number): string {
    return `${pi}-${si}-${ti}`;
  }

  function sentenceKey(pi: number, si: number): string {
    return `${pi}-${si}`;
  }

  function getSelectedToken(): AnnotatedToken | null {
    if (!selectedTokenIndex) return null;
    const [pi, si, ti] = selectedTokenIndex.split("-").map(Number);
    return storyData.paragraphs[pi]?.sentences[si]?.tokens[ti] ?? null;
  }

  function shouldAddSpace(token: AnnotatedToken, index: number, tokens: AnnotatedToken[]): boolean {
    return token.space_after !== false && index < tokens.length - 1;
  }

  function handleTokenClick(token: AnnotatedToken, key: string): void {
    if (token.pos === "PUNCT") return;

    if (selectedTokenIndex === key) {
      selectedTokenIndex = null;
      selectedCardEntry = undefined;
      return;
    }

    selectedTokenIndex = key;
    selectedCardEntry = token.card_id != null && cardMap
      ? cardMap[token.card_id]
      : undefined;
  }

  function handleCloseTooltip(): void {
    selectedTokenIndex = null;
    selectedCardEntry = undefined;
  }

  function toggleTranslation(key: string): void {
    if (openTranslationIndex === key) {
      openTranslationIndex = null;
    } else {
      openTranslationIndex = key;
    }
  }

  function handleBodyClick(event: MouseEvent): void {
    const target = event.target as HTMLElement;

    // Don't close if clicking inside tooltip or translation popover
    if (target.closest("[data-word-tooltip]") || target.closest("[data-sentence-translation-popover]")) {
      return;
    }
    // Don't close if clicking a token or translate icon
    if (target.closest("[data-pos]") || target.closest("[data-sentence-translate]")) {
      return;
    }

    selectedTokenIndex = null;
    selectedCardEntry = undefined;
    openTranslationIndex = null;
  }

  // Listen for clicks on the document to close tooltip/popover when clicking outside
  onMount(() => {
    function onDocumentClick(e: MouseEvent) {
      handleBodyClick(e);
    }
    document.addEventListener("click", onDocumentClick);
    return () => document.removeEventListener("click", onDocumentClick);
  });
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<!-- svelte-ignore a11y_click_events_have_key_events -->
<div
  class="annotated-story prose prose-sm mt-4 max-w-none rounded-lg bg-gray-50 p-6 dark:prose-invert dark:bg-gray-800/50"
  onclick={handleBodyClick}
>
  {#each storyData.paragraphs as paragraph, pi}
    <div data-paragraph class="mb-4 last:mb-0">
      {#each paragraph.sentences as sentence, si}
        {@const sKey = sentenceKey(pi, si)}
        <span
          data-sentence
          data-reconstruction-mismatch={sentence._reconstruction_ok === false ? "true" : undefined}
          class="inline"
          title={sentence._reconstruction_ok === false
            ? "Some token annotations were salvaged even though token reconstruction no longer exactly matches the sentence text."
            : undefined}
        >
          {#if sentence._interactive !== false}
            {#each sentence.tokens as token, ti}
              {@const tKey = tokenKey(pi, si, ti)}
              {#if token.pos === "PUNCT"}
                <span data-pos="PUNCT" class="token-punct">{token.word}</span>
              {:else}
                <!-- svelte-ignore a11y_no_static_element_interactions -->
                <!-- svelte-ignore a11y_click_events_have_key_events -->
                <span
                  data-pos={token.pos}
                  data-card-id={token.card_id ?? undefined}
                  title={token.translation ?? token.lemma ?? token.word}
                  class="token-clickable"
                  class:token-card={token.card_id != null}
                  class:token-active={selectedTokenIndex === tKey}
                  onclick={(e) => { e.stopPropagation(); handleTokenClick(token, tKey); }}
                >{token.word}</span>
              {/if}{#if shouldAddSpace(token, ti, sentence.tokens)}{" "}{/if}
            {/each}
          {:else}
            <span
              data-degraded
              class="text-gray-400 italic"
              title="Word-level annotations were hidden because token reconstruction did not exactly match this sentence."
            >{sentence.original}</span>
          {/if}

          <!-- Sentence translation trigger -->
          <!-- svelte-ignore a11y_no_static_element_interactions -->
          <!-- svelte-ignore a11y_click_events_have_key_events -->
          <span
            data-sentence-translate
            class="sentence-translate-icon"
            onclick={(e) => { e.stopPropagation(); toggleTranslation(sKey); }}
          >&#x1F310;</span>

          {#if openTranslationIndex === sKey}
            <div data-sentence-translation-popover class="sentence-translation-popover">
              {sentence.translation}
            </div>
          {/if}
        </span>{" "}
      {/each}
    </div>
  {/each}

  {#if getSelectedToken()}
    <WordTooltip
      token={getSelectedToken()!}
      cardEntry={selectedCardEntry}
      onclose={handleCloseTooltip}
    />
  {/if}
</div>

<style>
  .token-clickable {
    cursor: pointer;
    border-radius: 2px;
    transition: background-color 0.1s;
    text-decoration: underline;
    text-decoration-style: dotted;
    text-decoration-color: rgba(107, 114, 128, 0.7);
    text-underline-offset: 3px;
  }

  .token-clickable:hover {
    background-color: rgba(107, 114, 128, 0.08);
  }

  .token-card {
    color: var(--tw-prose-links, #2563eb);
    font-weight: 600;
  }

  .token-active {
    background-color: rgba(37, 99, 235, 0.1);
    border-radius: 2px;
  }

  .token-punct {
    /* No special styling for punctuation */
  }

  .sentence-translate-icon {
    cursor: pointer;
    font-size: 0.75em;
    opacity: 0.5;
    margin-left: 2px;
    vertical-align: super;
  }

  .sentence-translate-icon:hover {
    opacity: 1;
  }

  .sentence-translation-popover {
    display: inline-block;
    background: #fef3c7;
    border: 1px solid #fbbf24;
    border-radius: 4px;
    padding: 4px 8px;
    font-size: 0.85em;
    color: #92400e;
    margin-left: 4px;
  }

  :global(.dark) .sentence-translation-popover {
    background: #78350f;
    border-color: #b45309;
    color: #fef3c7;
  }
</style>
