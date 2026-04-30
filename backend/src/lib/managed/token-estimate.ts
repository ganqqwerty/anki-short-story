export interface ChatMessage {
  content: string;
  role: "assistant" | "system" | "user";
}

export function estimateTextTokens(text: string): number {
  return Math.max(1, Math.ceil(text.length / 4));
}

export function estimateMessageTokens(messages: ChatMessage[]): number {
  return messages.reduce((sum, message) => {
    return sum + estimateTextTokens(message.content) + 6;
  }, 0);
}

