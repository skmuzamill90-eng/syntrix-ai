import React, { useEffect, useState } from "react";
import { Mic, Send, Volume2, Plus } from "lucide-react";
import api from "../api/client";
import EvidenceCard from "../components/EvidenceCard";

export default function AIAssistant() {
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [mineFilter, setMineFilter] = useState("");
  const [yearFilter, setYearFilter] = useState("");
  const [language, setLanguage] = useState("en");
  const [busy, setBusy] = useState(false);

  const loadConversations = () => {
    api.get("/rag/conversations").then((r) => setConversations(r.data.conversations || []));
  };

  useEffect(() => {
    loadConversations();
  }, []);

  const openConversation = async (id) => {
    setActiveConvId(id);
    const res = await api.get(`/rag/conversations/${id}/messages`);
    setMessages(res.data.messages || []);
  };

  const ask = async (e) => {
    e?.preventDefault();
    if (!question.trim() || busy) return;
    const q = question.trim();
    setQuestion("");
    setMessages((prev) => [...prev, { role: "user", content: q }]);
    setBusy(true);
    try {
      const res = await api.post("/rag/ask", {
        question: q,
        conversation_id: activeConvId,
        mine_name: mineFilter || null,
        financial_year: yearFilter || null,
        language,
        mode: "assistant",
      });
      setActiveConvId(res.data.conversation_id);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.data.answer,
          confidence: res.data.confidence,
          evidence_strength: res.data.evidence_strength,
          citations: res.data.citations,
          conflict_warnings: res.data.conflict_warnings,
        },
      ]);
      loadConversations();
    } finally {
      setBusy(false);
    }
  };

  const startVoiceInput = () => {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      alert("Speech Recognition is not supported in this browser.");
      return;
    }
    const rec = new SpeechRec();
    rec.lang = language === "hi" ? "hi-IN" : "en-IN";
    rec.onresult = (ev) => {
      const transcript = ev.results[0][0].transcript;
      setQuestion(transcript);
    };
    rec.start();
  };

  const speakText = (text) => {
    if (!window.speechSynthesis) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = language === "hi" ? "hi-IN" : "en-IN";
    window.speechSynthesis.speak(utter);
  };

  return (
    <div className="flex h-[calc(100vh-8rem)] gap-4">
      {/* History Sidebar */}
      <div className="w-64 bg-white rounded-xl border border-slate-200 p-3 flex flex-col shrink-0">
        <button
          onClick={() => {
            setActiveConvId(null);
            setMessages([]);
          }}
          className="w-full mb-3 py-2 px-3 rounded-lg bg-teal-600 text-white text-xs font-medium flex items-center justify-center gap-1.5"
        >
          <Plus className="w-4 h-4" /> New Intelligence Query
        </button>
        <div className="text-xs font-semibold text-slate-500 mb-2">Recent Conversations</div>
        <div className="flex-1 overflow-y-auto space-y-1">
          {conversations.map((c) => (
            <button
              key={c.id}
              onClick={() => openConversation(c.id)}
              className={`w-full text-left px-2.5 py-2 rounded-lg text-xs truncate ${
                activeConvId === c.id ? "bg-teal-50 text-teal-800 font-medium" : "hover:bg-slate-50 text-slate-700"
              }`}
            >
              {c.title}
            </button>
          ))}
        </div>
      </div>

      {/* Chat Area */}
      <div className="flex-1 bg-white rounded-xl border border-slate-200 flex flex-col overflow-hidden">
        <div className="p-3 border-b bg-slate-50 flex flex-wrap items-center gap-2 text-xs">
          <input
            placeholder="Filter Mine (e.g. Mine A)"
            value={mineFilter}
            onChange={(e) => setMineFilter(e.target.value)}
            className="px-2.5 py-1.5 border rounded bg-white"
          />
          <input
            placeholder="Filter Year (e.g. 2024)"
            value={yearFilter}
            onChange={(e) => setYearFilter(e.target.value)}
            className="px-2.5 py-1.5 border rounded bg-white"
          />
          <select value={language} onChange={(e) => setLanguage(e.target.value)} className="px-2.5 py-1.5 border rounded bg-white">
            <option value="en">English (en-IN)</option>
            <option value="hi">Hindi / Hinglish (hi-IN)</option>
          </select>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {messages.length === 0 && (
            <div className="text-center text-slate-400 mt-16 text-sm space-y-2">
              <p className="font-medium text-slate-600">Ask anything about your uploaded mining & geological documents</p>
              <p>Try: "What was the production of Mine A in 2024?" or "2024 mein Mine A ka production kitna tha?"</p>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-3xl rounded-2xl px-4 py-3 text-sm ${
                  m.role === "user" ? "bg-teal-600 text-white" : "bg-slate-100 text-slate-900"
                }`}
              >
                <div className="whitespace-pre-wrap">{m.content}</div>
                {m.role === "assistant" && (
                  <>
                    <button
                      onClick={() => speakText(m.content)}
                      className="mt-2 inline-flex items-center gap-1 text-xs text-teal-700 hover:underline"
                    >
                      <Volume2 className="w-3.5 h-3.5" /> Listen
                    </button>
                    <EvidenceCard
                      citations={m.citations}
                      confidence={m.confidence}
                      evidenceStrength={m.evidence_strength}
                      conflicts={m.conflict_warnings}
                    />
                  </>
                )}
              </div>
            </div>
          ))}
          {busy && <div className="text-xs text-slate-500">Retrieving FAISS chunks & generating grounded answer...</div>}
        </div>

        <form onSubmit={ask} className="p-3 border-t flex items-center gap-2">
          <button
            type="button"
            onClick={startVoiceInput}
            title="Voice Query"
            className="p-2.5 rounded-lg border hover:bg-slate-100 text-slate-700"
          >
            <Mic className="w-4 h-4" />
          </button>
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a grounded question about production, geology, or safety..."
            className="flex-1 px-3 py-2 border rounded-lg text-sm"
          />
          <button
            type="submit"
            disabled={busy}
            className="px-4 py-2 rounded-lg bg-teal-600 text-white text-sm font-medium flex items-center gap-1.5 hover:bg-teal-700"
          >
            <Send className="w-4 h-4" /> Ask AI
          </button>
        </form>
      </div>
    </div>
  );
}
