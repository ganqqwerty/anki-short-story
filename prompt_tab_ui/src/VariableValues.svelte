<script>
  /**
   * VariableValues — right panel: Excel-like column of value inputs.
   *
   * Props:
   *   values: string[] — current value list
   *   maxCount: number — max allowed values (default 100)
   *   onChange: (newValues: string[]) => void — fires on any change (trailing empty cells trimmed)
   */

  let { values = $bindable([""]), maxCount = 100, onChange = () => {} } = $props();

  let inputs = $state([...values]);
  let error = $state("");

  function trim(arr) {
    const copy = [...arr];
    while (copy.length > 0 && copy[copy.length - 1].trim() === "") {
      copy.pop();
    }
    return copy;
  }

  function commit() {
    const trimmed = trim(inputs);
    if (trimmed.length === 0) {
      error = "At least one non-empty value is required.";
      return;
    }
    error = "";
    onChange(trimmed);
  }

  function onInput(index, value) {
    inputs[index] = value;
  }

  function onBlur(index) {
    commit();
  }

  function onKeydown(index, event) {
    if (event.key === "Enter") {
      event.preventDefault();
      if (index === inputs.length - 1) {
        if (inputs[index].trim() !== "") {
          if (inputs.length < maxCount) {
            inputs = [...inputs, ""];
            // Focus next input after DOM update
            setTimeout(() => {
              const els = document.querySelectorAll(".value-input");
              if (els[index + 1]) els[index + 1].focus();
            }, 0);
          }
          commit();
        }
      } else {
        const els = document.querySelectorAll(".value-input");
        if (els[index + 1]) els[index + 1].focus();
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
