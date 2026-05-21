"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { models as modelsApi, sandbox } from "@/lib/api";
import { useSandboxWS } from "@/hooks/useWebSocket";
import type { ModelConfig, SandboxMessage, WSIncoming } from "@/lib/types";

export default function SandboxPage() {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [modelList, setModelList] = useState<ModelConfig[]>([]);
  const [selectedModel, setSelectedModel] = useState<string>("");
  const [systemPrompt, setSystemPrompt] = useState("");
  const [messages, setMessages] = useState<SandboxMessage[]>([]);
  const [input, setInput] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [showSystemPrompt, setShowSystemPrompt] = useState(false);
  const [sessionStats, setSessionStats] = useState({ tokens: 0, cost: 0 });
  const scrollRef = useRef<HTMLDivElement>(null);

  const { connected, lastMessage, sendMessage, setSystemPrompt: wsSP, switchModel, clearChat } =
    useSandboxWS(sessionId);

  // Load models
  useEffect(() => {
    modelsApi.list().then(setModelList).catch(() => {});
  }, []);

  // Auto-create session on first load
  useEffect(() => {
    sandbox.createSession({}).then((s) => {
      setSessionId(s.id);
    });
  }, []);

  // Handle incoming WS messages
  useEffect(() => {
    if (!lastMessage) return;

    if (lastMessage.type === "message_complete") {
      const assistantMsg: SandboxMessage = {
        role: "assistant",
        content: lastMessage.content || "",
        thinking: lastMessage.thinking || undefined,
        model: lastMessage.model || undefined,
        input_tokens: lastMessage.input_tokens,
        output_tokens: lastMessage.output_tokens,
        cost_usd: lastMessage.cost_usd,
      };
      setMessages((prev) => [...prev, assistantMsg]);
      setWaiting(false);
      setSessionStats((prev) => ({
        tokens: prev.tokens + (lastMessage.input_tokens || 0) + (lastMessage.output_tokens || 0),
        cost: prev.cost + (lastMessage.cost_usd || 0),
      }));
    } else if (lastMessage.type === "session_update") {
      // Session was cleared or model switched
      if (lastMessage.message_count === 0 && messages.length > 0) {
        setMessages([]);
      }
    } else if (lastMessage.type === "error") {
      setMessages((prev) => [
        ...prev,
        { role: "system" as const, content: `Error: ${lastMessage.message}` },
      ]);
      setWaiting(false);
    }
  }, [lastMessage]);

  // Auto-scroll to bottom
  useEffect(() => {
    scrollRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, waiting]);

  function handleSend(e: React.FormEvent) {
    e.preventDefault();
    if (!input.trim() || waiting || !connected) return;
    const userMsg: SandboxMessage = { role: "user", content: input.trim() };
    setMessages((prev) => [...prev, userMsg]);
    sendMessage(input.trim());
    setInput("");
    setWaiting(true);
  }

  function handleModelSwitch(modelId: string) {
    setSelectedModel(modelId);
    const model = modelList.find((m) => m.id === modelId);
    if (model) {
      switchModel(modelId, model.name);
    }
  }

  function handleSystemPromptSave() {
    wsSP(systemPrompt);
    setShowSystemPrompt(false);
  }

  function handleClear() {
    clearChat();
    setMessages([]);
    setSessionStats({ tokens: 0, cost: 0 });
  }

  async function handleSaveAsEval() {
    if (!sessionId) return;
    try {
      const result = await sandbox.saveAsEval(sessionId, `Sandbox ${new Date().toLocaleString()}`);
      alert(`Saved! Eval run ID: ${result.eval_run_id}`);
    } catch {
      alert("Failed to save session");
    }
  }

  const currentModel = modelList.find((m) => m.id === selectedModel);

  return (
    <div className="flex flex-col h-[calc(100vh-3rem)]">
      {/* Header */}
      <div className="flex items-center justify-between pb-4 border-b">
        <div className="flex items-center gap-4">
          <h2 className="text-2xl font-bold">Sandbox</h2>
          <div className={`flex items-center gap-1.5 text-xs ${connected ? "text-green-600" : "text-red-500"}`}>
            <div className={`h-2 w-2 rounded-full ${connected ? "bg-green-500" : "bg-red-500"}`} />
            {connected ? "Connected" : "Disconnected"}
          </div>
        </div>
        <div className="flex items-center gap-2">
          {/* Model Selector */}
          <select
            className="rounded-md border px-3 py-1.5 text-sm"
            value={selectedModel}
            onChange={(e) => handleModelSwitch(e.target.value)}
          >
            <option value="">Select model...</option>
            {modelList.map((m) => (
              <option key={m.id} value={m.id}>
                {m.display_name || m.name}
                {m.supports_thinking ? " [thinking]" : ""}
              </option>
            ))}
          </select>

          <button
            onClick={() => setShowSystemPrompt(!showSystemPrompt)}
            className="rounded-md border px-3 py-1.5 text-sm hover:bg-secondary"
          >
            System Prompt
          </button>
          <button
            onClick={handleClear}
            className="rounded-md border px-3 py-1.5 text-sm hover:bg-secondary text-orange-600"
          >
            Clear
          </button>
          <button
            onClick={handleSaveAsEval}
            disabled={messages.length === 0}
            className="rounded-md bg-primary px-3 py-1.5 text-sm text-primary-foreground disabled:opacity-50"
          >
            Save as Eval
          </button>
        </div>
      </div>

      {/* System Prompt Editor */}
      {showSystemPrompt && (
        <div className="border-b py-3">
          <label className="text-xs font-medium text-muted-foreground mb-1 block">System Prompt</label>
          <textarea
            className="w-full rounded-md border px-3 py-2 text-sm font-mono min-h-[80px] resize-y"
            placeholder="You are a helpful assistant..."
            value={systemPrompt}
            onChange={(e) => setSystemPrompt(e.target.value)}
          />
          <div className="flex justify-end gap-2 mt-2">
            <button
              onClick={() => setShowSystemPrompt(false)}
              className="rounded-md border px-3 py-1 text-xs"
            >
              Cancel
            </button>
            <button
              onClick={handleSystemPromptSave}
              className="rounded-md bg-primary px-3 py-1 text-xs text-primary-foreground"
            >
              Apply
            </button>
          </div>
        </div>
      )}

      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto py-4 space-y-4">
        {messages.length === 0 && !waiting && (
          <div className="flex items-center justify-center h-full text-muted-foreground">
            <div className="text-center">
              <p className="text-lg font-medium mb-2">Interactive Sandbox</p>
              <p className="text-sm">
                Select a model and start chatting. Switch models mid-conversation to compare responses.
              </p>
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <ChatBubble key={i} message={msg} showCapabilities={currentModel} />
        ))}

        {waiting && (
          <div className="flex justify-start">
            <div className="rounded-lg bg-secondary px-4 py-3 max-w-[80%]">
              <div className="flex gap-1">
                <span className="w-2 h-2 rounded-full bg-muted-foreground animate-bounce" style={{ animationDelay: "0ms" }} />
                <span className="w-2 h-2 rounded-full bg-muted-foreground animate-bounce" style={{ animationDelay: "150ms" }} />
                <span className="w-2 h-2 rounded-full bg-muted-foreground animate-bounce" style={{ animationDelay: "300ms" }} />
              </div>
            </div>
          </div>
        )}
        <div ref={scrollRef} />
      </div>

      {/* Stats Bar */}
      {(sessionStats.tokens > 0 || sessionStats.cost > 0) && (
        <div className="flex gap-4 text-xs text-muted-foreground py-1 border-t">
          <span>Tokens: {sessionStats.tokens.toLocaleString()}</span>
          <span>Cost: ${sessionStats.cost.toFixed(4)}</span>
          <span>Messages: {messages.length}</span>
        </div>
      )}

      {/* Input Area */}
      <form onSubmit={handleSend} className="flex gap-2 pt-3 border-t">
        <input
          className="flex-1 rounded-md border px-4 py-2.5 text-sm"
          placeholder={
            !connected ? "Connecting..." :
            !selectedModel ? "Select a model first..." :
            "Type your message..."
          }
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={!connected || !selectedModel || waiting}
          autoFocus
        />
        <button
          type="submit"
          disabled={!connected || !selectedModel || waiting || !input.trim()}
          className="rounded-md bg-primary px-6 py-2.5 text-sm font-medium text-primary-foreground disabled:opacity-50"
        >
          Send
        </button>
      </form>
    </div>
  );
}

function ChatBubble({ message, showCapabilities }: { message: SandboxMessage; showCapabilities?: ModelConfig | null }) {
  const isUser = message.role === "user";
  const isSystem = message.role === "system";
  const [showThinking, setShowThinking] = useState(false);

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`rounded-lg px-4 py-3 max-w-[80%] ${
          isUser
            ? "bg-primary text-primary-foreground"
            : isSystem
            ? "bg-red-50 border border-red-200 text-red-700"
            : "bg-secondary"
        }`}
      >
        {/* Model tag for assistant */}
        {message.role === "assistant" && message.model && (
          <span className="text-[10px] text-muted-foreground block mb-1">{message.model}</span>
        )}

        <p className="text-sm whitespace-pre-wrap">{message.content}</p>

        {/* Thinking tokens (Anthropic extended thinking) */}
        {message.thinking && (
          <div className="mt-2">
            <button
              onClick={() => setShowThinking(!showThinking)}
              className="text-[10px] text-purple-600 hover:underline flex items-center gap-1"
            >
              {showThinking ? "Hide" : "Show"} thinking
              <span className="text-muted-foreground">
                ({message.thinking.length} chars)
              </span>
            </button>
            {showThinking && (
              <div className="mt-1 p-2 rounded bg-purple-50 border border-purple-100 text-xs text-purple-800 max-h-60 overflow-y-auto whitespace-pre-wrap font-mono">
                {message.thinking}
              </div>
            )}
          </div>
        )}

        {/* Token usage for assistant messages */}
        {message.role === "assistant" && (message.input_tokens || message.output_tokens) && (
          <div className="mt-1 flex gap-3 text-[10px] text-muted-foreground">
            {message.input_tokens ? <span>in: {message.input_tokens}</span> : null}
            {message.output_tokens ? <span>out: {message.output_tokens}</span> : null}
            {message.cost_usd ? <span>${message.cost_usd.toFixed(4)}</span> : null}
          </div>
        )}
      </div>
    </div>
  );
}
