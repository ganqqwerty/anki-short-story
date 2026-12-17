<script lang="ts">
  import type { ProviderMetadata } from "$lib/types.js";

  interface Props {
    providers: ProviderMetadata[];
    value: string;
    onchange: (key: string) => void;
  }

  let { providers, value, onchange }: Props = $props();
</script>

<select id="provider-select" {value} onchange={(e) => onchange((e.currentTarget as HTMLSelectElement).value)}>
  {#each providers as provider (provider.key)}
    <option value={provider.key}>{provider.label}</option>
  {/each}
</select>
