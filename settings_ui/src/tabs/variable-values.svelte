<script lang="ts">
  interface Props {
    values: string[];
    maxCount?: number;
    onChange: (newValues: string[]) => void;
  }

  let { values = [], maxCount = 100, onChange }: Props = $props();

  let inputs = $state<string[]>([]);
  let error = $state("");

  function trim(arr: string[]): string[] {
    const copy = [...arr];
    while (copy.length > 0 && copy[copy.length - 1]!.trim() === "") {
      copy.pop();
    }
    return copy;
  }

  function commit(): void {
    const trimmed = trim(inputs);
    if (trimmed.length === 0) {
      error = "At least one non-empty value is required.";
      return;
    }
    error = "";
    onChange(trimmed);
  }

  function onInput(index: number, value: string): void {
    inputs[index] = value;
  }

  function onBlur(_index: number): void {
    commit();
  }

  function onKeydown(index: number, event: KeyboardEvent): void {
    if (event.key === "Enter") {
      event.preventDefault();
      if (index === inputs.length - 1) {
        if (inputs[index]!.trim() !== "") {
          if (inputs.length < maxCount) {
            inputs = [...inputs, ""];
            setTimeout(() => {
              const els = document.querySelectorAll<HTMLInputElement>(".value-input");
              const next = els[index + 1];
              if (next) next.focus();
            }, 0);
          }
          commit();
        }
      } else {
        const els = document.querySelectorAll<HTMLInputElement>(".value-input");
        const next = els[index + 1];
        if (next) next.focus();
      }
    }
  }

  $effect(() => {
    inputs = [...values, ""];
  });
</script>

<div class="values-panel">
  {#if error}
    <div class="error">{error}</div>
  {/if}
  {#each inputs as val, i}
    <input
      class="value-input"
      type="text"
      value={val}
      oninput={(e) => onInput(i, e.currentTarget.value)}
      onblur={() => onBlur(i)}
      onkeydown={(e) => onKeydown(i, e)}
    />
  {/each}
</div>

<style>
  .values-panel {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 4px;
  }
  .value-input {
    width: 100%;
    padding: 4px 6px;
    border: 1px solid #ccc;
    border-radius: 3px;
    font-size: 13px;
    box-sizing: border-box;
  }
  .error {
    color: red;
    font-size: 12px;
    margin-bottom: 4px;
  }
</style>
