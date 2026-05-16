import { useState, useEffect, useMemo, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Send, FileText, Sparkles, User, AlertTriangle, ChevronDown, History, Loader2 } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeSanitize from 'rehype-sanitize';
import { Card } from './ui/card';
import { Button } from './ui/button';
import { Textarea } from './ui/textarea';
import { Badge } from './ui/badge';
import { qaApi } from '../api/notelink';
import { apiMessage } from '../api/client';
import type { QaResult, Citation, QaRun } from '../types/api';

type UiMsg = {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  citations?: Citation[];
  wikiReferences?: QaResult['wiki_references'];
  toolTrace?: QaResult['tool_trace'];
  insufficient?: boolean;
  status?: QaRun['status'];
  progress?: number;
  errorMessage?: string;
};

const PRESETS = [
  '这个知识库里有哪些核心概念？',
  '请总结一下主要研究方法',
  '各概念之间有什么关联？',
];

function preprocessQaMarkdown(text: string) {
  return text.replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (_, target: string, label?: string) => {
    return `**${(label || target).trim()}**`;
  });
}

function compactChunkId(chunkId: string) {
  if (!chunkId) return '';
  if (chunkId.length <= 14) return chunkId;
  return `${chunkId.slice(0, 7)}…${chunkId.slice(-5)}`;
}

function sourceLabel(citation: Citation, index: number) {
  const file = citation.filename || citation.document_id || `来源 ${index + 1}`;
  const page = citation.page_start != null ? ` · p.${citation.page_start}` : '';
  return `${file}${page}`;
}

function MarkdownAnswer({ text }: { text: string }) {
  return (
    <div className="notelink-qa-markdown">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeSanitize]}
        components={{
          a({ href, children }) {
            return (
              <a href={href} target="_blank" rel="noreferrer">
                {children}
              </a>
            );
          },
          table({ children }) {
            return (
              <div className="notelink-table-wrap">
                <table>{children}</table>
              </div>
            );
          },
        }}
      >
        {preprocessQaMarkdown(text)}
      </ReactMarkdown>
    </div>
  );
}

export function QA({ kbId }: { kbId: string }) {
  const [input, setInput] = useState('');
  const [showHistory, setShowHistory] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const qc = useQueryClient();

  const { data: history } = useQuery({
    queryKey: ['qa-history', kbId],
    queryFn: () => qaApi.history(kbId),
    staleTime: 60000,
  });

  const { data: runs = [] } = useQuery({
    queryKey: ['qa-runs', kbId],
    queryFn: () => qaApi.runs(kbId),
    refetchInterval: (query) => {
      const data = Array.isArray(query.state.data) ? query.state.data : [];
      return data.some((run) => ['queued', 'running'].includes(run.status)) ? 1500 : false;
    },
  });

  const messages = useMemo(() => {
    const runLogIds = new Set(runs.map((run) => run.qa_log_id).filter(Boolean));
    const syntheticRuns: QaRun[] = (history ?? [])
      .filter((item) => !runLogIds.has(item.id))
      .map((item) => ({
        id: `history-${item.id}`,
        task_id: `history-${item.id}`,
        status: 'succeeded',
        progress: 100,
        question: item.question,
        qa_log_id: item.id,
        result: item,
        created_at: item.created_at,
      }));
    return [...syntheticRuns, ...runs]
      .sort((a, b) => new Date(a.created_at ?? 0).getTime() - new Date(b.created_at ?? 0).getTime())
      .flatMap((run): UiMsg[] => {
        const result = run.result ?? undefined;
        const answerText =
          run.status === 'failed'
            ? `请求失败：${run.error_message || '资料问答任务失败'}`
            : run.status === 'succeeded'
              ? (result?.answer || '问答已完成，但没有返回答案内容。')
              : (run.message || '后台正在检索 Vkey、raw chunks 并生成答案…');
        return [
          { id: `${run.task_id}-q`, role: 'user', text: run.question || result?.question || input },
          {
            id: `${run.task_id}-a`,
            role: 'assistant',
            text: answerText,
            citations: result?.citations,
            wikiReferences: result?.wiki_references,
            toolTrace: result?.tool_trace,
            insufficient: result?.insufficient || run.status === 'failed',
            status: run.status,
            progress: run.progress,
            errorMessage: run.error_message,
          },
        ];
      });
  }, [history, input, runs]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const ask = useMutation({
    mutationFn: (q: string) => qaApi.ask(kbId, q),
    onSuccess: () => {
      setSubmitError(null);
      qc.invalidateQueries({ queryKey: ['qa-runs', kbId] });
      qc.invalidateQueries({ queryKey: ['qa-history', kbId] });
    },
    onError: (err) => {
      setSubmitError(apiMessage(err));
    },
  });

  const send = (text?: string) => {
    const q = (text ?? input).trim();
    if (!q || ask.isPending) return;
    if (q.length > 500) return;
    setInput('');
    ask.mutate(q);
  };

  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const hasRunning = runs.some((run) => ['queued', 'running'].includes(run.status));

  return (
    <div className="flex flex-col h-full w-full">
      <div className="px-3 py-2 border-b border-border flex items-center justify-between">
        <div className="text-xs text-muted-foreground">回答仅基于本知识库资料 · 附带引用溯源</div>
        <button
          onClick={() => setShowHistory((v) => !v)}
          className={`text-xs flex items-center gap-1 px-2 py-1 rounded ${showHistory ? 'bg-accent text-foreground' : 'text-muted-foreground hover:bg-accent/50'}`}
        >
          <History className="w-3 h-3" />历史
        </button>
      </div>

      <div className="flex-1 flex min-h-0">
        <div className="flex-1 overflow-auto px-5 py-5 space-y-5 min-w-0">
          {messages.length === 0 && !ask.isPending && (
            <div className="text-center py-10 text-muted-foreground text-sm">
              <div className="mb-4">问问关于本知识库资料的任何问题</div>
              <div className="flex flex-wrap gap-2 justify-center">
                {PRESETS.map((p) => (
                  <button key={p} onClick={() => send(p)} className="text-xs px-3 py-1.5 rounded-full border border-indigo-200 text-indigo-600 hover:bg-indigo-50">
                    {p}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m) =>
            m.role === 'user' ? (
              <div key={m.id} className="flex items-start gap-3 justify-end">
                <Card className="px-4 py-3 bg-indigo-50 border-indigo-100 max-w-[80%]">
                  <p className="text-foreground">{m.text}</p>
                </Card>
                <div className="w-8 h-8 rounded-full bg-accent flex items-center justify-center shrink-0">
                  <User className="w-4 h-4 text-muted-foreground" />
                </div>
              </div>
            ) : (
              <div key={m.id} className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-full bg-gradient-to-br from-indigo-500 to-purple-500 flex items-center justify-center shrink-0">
                  <Sparkles className="w-4 h-4 text-white" />
                </div>
                <div className="flex-1 min-w-0 space-y-3">
                  {m.insufficient && (
                    <div className="flex items-center gap-2 px-3 py-2 rounded-md bg-amber-50 border border-amber-200 text-amber-800 text-sm">
                      <AlertTriangle className="w-4 h-4 shrink-0" />
                      资料不足 · 答案保留空判断而非编造
                    </div>
                  )}
                  <Card className="px-4 py-3">
                    {m.status && ['queued', 'running'].includes(m.status) && (
                      <div className="mb-2 flex items-center gap-2 text-xs text-muted-foreground">
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        <span>{m.progress ?? 0}%</span>
                      </div>
                    )}
                    <MarkdownAnswer text={m.text} />
                    <div className="mt-2 flex items-center gap-3 text-xs text-muted-foreground">
                      <span>{m.wikiReferences?.length ?? 0} 个 Vkey</span>
                      <span>{m.citations?.length ?? 0} 条引用</span>
                    </div>
                  </Card>
                  {m.wikiReferences && m.wikiReferences.length > 0 && (
                    <details className="group rounded-lg border border-border bg-card px-3 py-2" open={m.wikiReferences.length <= 3}>
                      <summary className="cursor-pointer list-none text-xs text-muted-foreground flex items-center justify-between gap-2">
                        <span>相关 Vkey · {m.wikiReferences.length}</span>
                        <ChevronDown className="w-3 h-3 transition-transform group-open:rotate-180" />
                      </summary>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {m.wikiReferences.map((page) => (
                          <span key={page.page_id} title={page.excerpt || page.slug} className="inline-flex max-w-full items-center gap-1.5 rounded-md border border-border bg-background px-2 py-1 text-xs">
                            <Badge variant="outline" className="px-1 py-0 text-[10px]">Vkey</Badge>
                            <span className="truncate max-w-40 text-foreground">{page.title}</span>
                          </span>
                        ))}
                      </div>
                    </details>
                  )}
                  {m.citations && m.citations.length > 0 && (
                    <details className="group rounded-lg border border-border bg-card px-3 py-2" open>
                      <summary className="cursor-pointer list-none text-xs text-muted-foreground flex items-center justify-between gap-2">
                        <span>引用来源 · {m.citations.length}</span>
                        <ChevronDown className="w-3 h-3 transition-transform group-open:rotate-180" />
                      </summary>
                      <div className="mt-2 space-y-1.5">
                      {m.citations.map((c, i) => {
                        const key = `${m.id}-${i}`;
                        const open = expanded[key];
                        return (
                          <div key={i} className="rounded-md border border-border bg-background px-2.5 py-2">
                            <div className="flex items-center gap-2 flex-wrap">
                              <Badge variant="outline" className="text-xs">[{i + 1}]</Badge>
                              <FileText className="w-3.5 h-3.5 text-muted-foreground" />
                              <span className="text-foreground text-sm truncate max-w-[22rem]">{sourceLabel(c, i)}</span>
                              <code className="ml-auto text-xs bg-accent px-1.5 py-0.5 rounded" title={c.chunk_id}>{compactChunkId(c.chunk_id)}</code>
                              {c.score != null && <Badge variant="outline" className="text-xs">score {c.score.toFixed(2)}</Badge>}
                            </div>
                            <button
                              onClick={() => setExpanded((s) => ({ ...s, [key]: !s[key] }))}
                              className="mt-2 ml-1 flex items-center gap-1 text-xs text-indigo-600 hover:underline"
                            >
                              <ChevronDown className={`w-3 h-3 transition-transform ${open ? 'rotate-180' : ''}`} />
                              {open ? '收起上下文' : '查看上下文'}
                            </button>
                            {open && (
                              <div className="mt-2 pl-4 ml-1 text-xs text-muted-foreground border-l border-indigo-200 leading-relaxed">
                                {c.section_path && <div className="mb-1">章节：{c.section_path}</div>}
                                <div>{c.snippet}</div>
                              </div>
                            )}
                          </div>
                        );
                      })}
                      </div>
                    </details>
                  )}
                  {m.toolTrace && m.toolTrace.length > 0 && (
                    <div className="space-y-2">
                      <div className="text-muted-foreground text-xs">工具轨迹</div>
                      <Card className="px-3 py-2">
                        <div className="flex flex-wrap gap-1.5">
                          {m.toolTrace.map((item, i) => (
                            <Badge key={`${item.tool}-${i}`} variant="outline" className="text-xs">
                              {item.tool} · {item.status}{typeof item.count === 'number' ? ` · ${item.count}` : ''}
                            </Badge>
                          ))}
                        </div>
                      </Card>
                    </div>
                  )}
                </div>
              </div>
            )
          )}

          {ask.isPending && !hasRunning && (
            <div className="flex items-start gap-3">
              <div className="w-8 h-8 rounded-full bg-gradient-to-br from-indigo-500 to-purple-500 flex items-center justify-center">
                <Sparkles className="w-4 h-4 text-white animate-pulse" />
              </div>
              <Card className="px-4 py-3">
                <span className="text-muted-foreground text-sm flex items-center gap-2">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />检索 → 重排 → 基于片段生成中…
                </span>
              </Card>
            </div>
          )}
          {submitError && (
            <div className="flex items-start gap-3">
              <div className="w-8 h-8 rounded-full bg-rose-100 flex items-center justify-center shrink-0">
                <AlertTriangle className="w-4 h-4 text-rose-600" />
              </div>
              <Card className="px-4 py-3 border-rose-200 bg-rose-50 text-rose-700 text-sm">
                请求失败：{submitError}
              </Card>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {showHistory && (
          <div className="w-52 shrink-0 border-l border-border bg-card overflow-auto p-2">
            <div className="text-muted-foreground text-xs px-2 py-1.5">常见问题</div>
            {PRESETS.map((q, i) => (
              <button key={i} onClick={() => send(q)} className="w-full text-left px-2 py-2 rounded-md hover:bg-accent text-xs text-foreground line-clamp-3">
                {q}
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="border-t border-border p-3">
        <Card className="p-2 flex items-end gap-2">
          <Textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }}
            placeholder="基于本知识库的资料提问 (1-500 字)…"
            className="border-0 resize-none min-h-[40px] max-h-32 focus-visible:ring-0 shadow-none"
            rows={1}
            maxLength={500}
          />
          <Button size="icon" onClick={() => send()} disabled={!input.trim() || ask.isPending}>
            <Send className="w-4 h-4" />
          </Button>
        </Card>
        <div className="text-muted-foreground text-xs mt-1.5 text-right">
          {input.length}/500 · 空回答优于编造
        </div>
      </div>
    </div>
  );
}
