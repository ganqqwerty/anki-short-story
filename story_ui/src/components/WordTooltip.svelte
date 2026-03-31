<script lang="ts">
  import type { AnnotatedToken, CardMapEntry } from "$lib/types.js";
  import { openBrowser } from "$lib/bridge.js";

  interface Props {
    token: AnnotatedToken;
    cardEntry?: CardMapEntry;
    onclose: () => void;
  }

  let { token, cardEntry, onclose }: Props = $props();

  const POS_LABELS: Record<string, string> = {
    NOUN: "Noun",
    VERB: "Verb",
    ADJ: "Adjective",
    ADV: "Adverb",
    DET: "Determiner",
    PRON: "Pronoun",
    ADP: "Preposition",
    AUX: "Auxiliary",
    CCONJ: "Conjunction",
    SCONJ: "Subordinator",
    PART: "Particle",
    INTJ: "Interjection",
    NUM: "Number",
    PUNCT: "Punctuation",
    SYM: "Symbol",
    X: "Other",
  };

  function humanPos(pos: string): string {
    return POS_LABELS[pos] ?? pos;
  }

  function handleGoToCard(): void {
    if (token.card_id != null) {
      openBrowser(token.card_id);
    }
  }
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<!-- svelte-ignore a11y_click_events_have_key_events -->
<div data-word-tooltip class="word-tooltip" onclick={(e) => e.stopPropagation()}>
  <div class="tooltip-header">
    <span class="tooltip-word">{token.word}</span>
    {#if token.ipa}
      <span data-tooltip-ipa class="tooltip-ipa">{token.ipa}</span>
    {/if}
    <button data-tooltip-close class="tooltip-close" onclick={onclose}>&times;</button>
  </div>

  <div class="tooltip-body">
    {#if token.translation}
      <div data-tooltip-translation class="tooltip-row">
        <span class="tooltip-label">Translation</span>
        <span>{token.translation}</span>
      </div>
    {/if}

    <div class="tooltip-row">
      <span class="tooltip-label">Part of speech</span>
      <span>{humanPos(token.pos)}</span>
    </div>

    {#if token.lemma}
      <div data-tooltip-lemma class="tooltip-row">
        <span class="tooltip-label">Dictionary form</span>
        <span>{token.lemma}</span>
      </div>
    {/if}
  </div>

  {#if cardEntry && token.card_id != null}
    <div data-tooltip-card-tab class="tooltip-card-tab">
      <div class="tooltip-divider"></div>
      <div class="tooltip-row">
        <span class="tooltip-label">Definition</span>
        <span>{cardEntry.definition}</span>
      </div>
      {#if cardEntry.sentence}
        <div class="tooltip-row">
          <span class="tooltip-label">Example</span>
          <span class="tooltip-example">{cardEntry.sentence}</span>
        </div>
      {/if}
      <button data-go-to-card class="go-to-card-btn" onclick={handleGoToCard}>
        Go to card
      </button>
    </div>
  {/if}
</div>

<style>
  .word-tooltip {
    position: fixed;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    background: white;
    border: 1px solid #ddd;
    border-radius: 8px;
    padding: 12px;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
    z-index: 1000;
    min-width: 220px;
    max-width: 320px;
    font-size: 13px;
  }

  :global(.dark) .word-tooltip {
    background: #1f2937;
    border-color: #374151;
    color: #f9fafb;
  }

  .tooltip-header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;
  }

  .tooltip-word {
    font-weight: 700;
    font-size: 16px;
  }

  .tooltip-ipa {
    color: #6b7280;
    font-size: 13px;
  }

  .tooltip-close {
    margin-left: auto;
    border: none;
    background: none;
    cursor: pointer;
    font-size: 18px;
    color: #9ca3af;
    padding: 0 4px;
  }

  .tooltip-close:hover {
    color: #374151;
  }

  .tooltip-body {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .tooltip-row {
    display: flex;
    flex-direction: column;
    gap: 1px;
  }

  .tooltip-label {
    font-size: 10px;
    text-transform: uppercase;
    color: #9ca3af;
    letter-spacing: 0.5px;
  }

  .tooltip-divider {
    border-top: 1px solid #e5e7eb;
    margin: 8px 0;
  }

  :global(.dark) .tooltip-divider {
    border-color: #374151;
  }

  .tooltip-card-tab {
    margin-top: 4px;
  }

  .tooltip-example {
    font-style: italic;
    color: #6b7280;
  }

  .go-to-card-btn {
    margin-top: 8px;
    padding: 4px 12px;
    border: 1px solid #2563eb;
    border-radius: 4px;
    background: #2563eb;
    color: white;
    cursor: pointer;
    font-size: 12px;
    width: 100%;
  }

  .go-to-card-btn:hover {
    background: #1d4ed8;
  }
</style>
