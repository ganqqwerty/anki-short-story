<script lang="ts">
  import type { AsyncJobStatus } from "$lib/types.js";

  interface Props {
    status: AsyncJobStatus;
    message?: string;
    progress?: number;
    result?: string;
    error?: string;
  }

  let { status, message = "", progress = 0, result = "", error = "" }: Props = $props();
</script>

{#if status === "pending"}
  <span class="async-status pending">
    {#if progress > 0}<span class="progress">{progress}%</span>{/if}
    {message}
  </span>
{:else if status === "done"}
  <span class="async-status done">✓ {result}</span>
{:else if status === "error"}
  <span class="async-status error">{error}</span>
{/if}

<style>
  .async-status {
    font-size: 13px;
    margin-left: 8px;
  }

  .pending {
    color: #666;
  }

  .done {
    color: #28a745;
  }

  .error {
    color: #dc3545;
  }

  .progress {
    font-weight: 600;
    margin-right: 4px;
  }
</style>
