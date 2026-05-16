import { useEffect, useMemo, useRef, useState, type DragEvent as RDragEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import ReactMarkdown, { defaultUrlTransform } from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { ResizablePanelGroup, ResizablePanel, ResizableHandle } from './ui/resizable';
import {
  FileText, FileType2, Image as ImageIcon, Music, Upload, Search,
  Network, MessageSquareText, Hash, Link2, ShieldCheck,
  CheckCircle2, AlertCircle, Loader2, MoreVertical, Trash2, RotateCw, Eye,
  Activity, GripVertical, PanelLeftClose, PanelRightClose,
  PanelLeftOpen, PanelRightOpen, BookOpen, FolderClosed, ChevronUp, TrendingUp,
  Layers3, ChevronRight, ChevronDown,
} from 'lucide-react';
import { DropdownMenu, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem } from './ui/dropdown-menu';
import { Card } from './ui/card';
import { Badge } from './ui/badge';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Progress } from './ui/progress';
import { Graph } from './Graph';
import { QA } from './QA';
import { ConceptList } from './ConceptList';
import { UploadDialog } from './dialogs/UploadDialog';
import { AgentRunDialog } from './dialogs/AgentRunDialog';
import { documentsApi, wikiApi, kbApi } from '../api/notelink';
import type { DocumentItem, DocumentPreview, DocumentStatus, WikiPageDetail, WikiPageSummary, WikiTreeNode, KnowledgeBaseStats } from '../types/api';

function useIsMobile() {
  const [m, setM] = useState(() => typeof window !== 'undefined' && window.innerWidth < 768);
  useEffect(() => {
    const onR = () => setM(window.innerWidth < 768);
    window.addEventListener('resize', onR);
    return () => window.removeEventListener('resize', onR);
  }, []);
  return m;
}

const EXT_ICON: Record<string, any> = {
  pdf: FileText, docx: FileType2, doc: FileType2, md: FileText, txt: FileText,
  png: ImageIcon, jpg: ImageIcon, jpeg: ImageIcon, webp: ImageIcon,
  mp3: Music, m4a: Music, wav: Music, aac: Music,
};

const STATUS_LABEL: Record<DocumentStatus, string> = {
  uploaded: '已上传', parsing: '解析中', parsed: '已解析', ocr_processing: 'OCR 中',
  transcribing: 'ASR 中', embedding: '向量化', embedded: '已向量化',
  extracting: '概念抽取', wiki_compiling: 'Wiki 编译', link_building: '建链',
  graph_building: '建图', ready: '就绪', failed: '失败', deleted: '已删除',
};

type ModId = 'files' | 'vkeys' | 'stats' | 'content' | 'graph' | 'qa' | 'concepts';
type ColId = 'left' | 'middle' | 'right';

const MODULE_META: Record<ModId, { title: string; icon: any }> = {
  files: { title: '资料文件', icon: FolderClosed },
  vkeys: { title: 'Vkey 列表', icon: Layers3 },
  stats: { title: '知识资产', icon: TrendingUp },
  content: { title: 'Vkey 页面', icon: BookOpen },
  graph: { title: '知识图谱', icon: Network },
  qa: { title: '资料问答', icon: MessageSquareText },
  concepts: { title: '概念列表', icon: Hash },
};

type Slot = { modules: ModId[]; active: number; defaultSize?: number };
type ContentMode = 'wiki' | 'document';

const WIKI_PAGE_STALE_MS = 5 * 60 * 1000;
const WIKI_PAGE_PREFETCH_CONCURRENCY = 6;

const INITIAL_LAYOUT: Record<ColId, Slot[]> = {
  left: [{ modules: ['files', 'vkeys'], active: 1, defaultSize: 82 }, { modules: ['stats'], active: 0, defaultSize: 18 }],
  middle: [{ modules: ['content'], active: 0 }],
  right: [{ modules: ['graph', 'qa', 'concepts'], active: 0 }],
};

type DropTarget =
  | { col: ColId; slot: number; kind: 'before' | 'after' | 'tab' }
  | { col: ColId; slot: -1; kind: 'empty' };

function sameTarget(a: DropTarget, b: DropTarget) {
  return a.col === b.col && a.slot === b.slot && a.kind === b.kind;
}

function escapeMarkdownLabel(value: string) {
  return value.replace(/([\\\]])/g, '\\$1');
}

function preprocessWikiMarkdown(text: string) {
  return text.replace(/(^|[^!])\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (_, prefix: string, target: string, label?: string) => {
    const cleanTarget = target.trim();
    const cleanLabel = (label ?? cleanTarget).trim();
    return `${prefix}[${escapeMarkdownLabel(cleanLabel)}](notelink-wiki://${encodeURIComponent(cleanTarget)})`;
  });
}

function safeDecodeURIComponent(value: string) {
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
}

function normalizeWikiTarget(value: string) {
  return safeDecodeURIComponent(value)
    .trim()
    .split('#')[0]
    .replace(/^\.\//, '')
    .replace(/^concepts\//i, '')
    .replace(/\.md$/i, '')
    .toLowerCase();
}

const TYPE_LABEL: Record<string, string> = {
  concepts: '概念',
  concept: '概念',
  topics: '主题',
  topic: '主题',
  methods: '方法',
  method: '方法',
  playbooks: 'SOP',
  playbook: 'SOP',
  templates: '模板',
  template: '模板',
  overview: '总览',
  overviews: '总览',
  entities: '实体',
  comparison: '对比',
  entity: '实体',
  term: '术语',
  tool: '工具',
  metric: '指标',
  query: '查询',
  source: '来源',
};

const FOLDER_LABEL: Record<string, string> = {
  concepts: '概念',
  topics: '主题',
  methods: '方法',
  playbooks: 'SOP',
  templates: '模板',
  overview: '总览',
  overviews: '总览',
  comparisons: '对比',
  entities: '实体',
  terms: '术语',
  tools: '工具',
  metrics: '指标',
  queries: '查询',
};

function typeLabel(page?: Pick<WikiPageSummary, 'page_type' | 'display_type'> | Pick<WikiPageDetail, 'page_type' | 'display_type'> | null) {
  if (!page) return '知识页';
  return page.display_type || TYPE_LABEL[page.page_type] || page.page_type;
}

function folderLabel(node: WikiTreeNode) {
  return node.display_name || FOLDER_LABEL[node.name] || node.name;
}

export function Workspace({
  kbId,
  immersive,
  onExitImmersive,
}: {
  kbId: string;
  immersive?: boolean;
  onExitImmersive?: () => void;
}) {
  const qc = useQueryClient();
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [selectedWikiId, setSelectedWikiId] = useState<string | null>(null);
  const [contentMode, setContentMode] = useState<ContentMode>('wiki');
  const [uploadOpen, setUploadOpen] = useState(false);
  const [agentDocId, setAgentDocId] = useState<string | null>(null);
  const [mobileView, setMobileView] = useState<ColId>('middle');
  const [graphFull, setGraphFull] = useState(false);
  const [layout, setLayout] = useState<Record<ColId, Slot[]>>(INITIAL_LAYOUT);
  const [leftVisible, setLeftVisible] = useState(true);
  const [rightVisible, setRightVisible] = useState(true);
  const [dropAt, setDropAt] = useState<DropTarget | null>(null);
  const docSwitchSeq = useRef(0);
  const isMobile = useIsMobile();

  const { data: docs = [] } = useQuery({
    queryKey: ['docs', kbId],
    queryFn: () => documentsApi.list(kbId),
    refetchInterval: (data) => {
      const docs = Array.isArray(data.state.data) ? data.state.data : [];
      const processing = docs.some((d) => !['ready', 'failed', 'deleted'].includes(d.status));
      return processing ? 5000 : false;
    },
  });
  const hasProcessingDocs = docs.some((d) => !['ready', 'failed', 'deleted'].includes(d.status));

  const { data: wikiIndex } = useQuery({
    queryKey: ['wiki', kbId],
    queryFn: () => wikiApi.index(kbId),
    staleTime: 30000,
    refetchInterval: hasProcessingDocs ? 5000 : false,
  });

  const { data: kbStats } = useQuery({
    queryKey: ['kb-metrics', kbId],
    queryFn: () => kbApi.metrics(kbId),
    staleTime: 30000,
    refetchInterval: hasProcessingDocs ? 5000 : false,
  });
  const wikiPages = wikiIndex?.pages ?? [];
  const vkeyPages = useMemo(
    () => wikiPages.filter((page) => page.page_role !== 'query' && page.page_type !== 'query'),
    [wikiPages],
  );
  const selectedWikiIsCurrent = contentMode === 'wiki' && !!selectedWikiId && wikiPages.some((page) => page.id === selectedWikiId);
  const currentWikiId = selectedWikiIsCurrent ? selectedWikiId : null;

  const { data: wikiPage, isFetching: wikiPageFetching } = useQuery({
    queryKey: ['wiki-page', kbId, currentWikiId],
    queryFn: () => wikiApi.page(currentWikiId!),
    enabled: !!currentWikiId,
    staleTime: WIKI_PAGE_STALE_MS,
    gcTime: WIKI_PAGE_STALE_MS * 3,
  });
  const currentWikiPage = wikiPage?.id === currentWikiId ? wikiPage : null;
  const wikiPageSignature = useMemo(() => wikiPages.map((page) => page.id).join('|'), [wikiPages]);

  const { data: documentPreview, isFetching: documentPreviewFetching } = useQuery({
    queryKey: ['document-preview', selectedDocId],
    queryFn: () => documentsApi.preview(selectedDocId!),
    enabled: contentMode === 'document' && !!selectedDocId,
    staleTime: 30000,
  });

  useEffect(() => {
    docSwitchSeq.current += 1;
    setSelectedDocId(null);
    setSelectedWikiId(null);
    setContentMode('wiki');
    setAgentDocId(null);
    setGraphFull(false);
  }, [kbId]);

  useEffect(() => {
    if (docs.length === 0) {
      if (selectedDocId) setSelectedDocId(null);
      return;
    }
    if (!selectedDocId || !docs.some((doc) => doc.id === selectedDocId)) {
      setSelectedDocId(docs[0].id);
    }
  }, [docs, selectedDocId]);

  useEffect(() => {
    if (contentMode !== 'wiki') return;
    if (wikiPages.length === 0) {
      if (selectedWikiId) setSelectedWikiId(null);
      return;
    }
    if (!selectedWikiId || !wikiPages.some((page) => page.id === selectedWikiId)) {
      setSelectedWikiId(vkeyPages[0]?.id ?? wikiPages[0].id);
    }
  }, [contentMode, selectedWikiId, vkeyPages, wikiPages]);

  useEffect(() => {
    if (!kbId || wikiPages.length === 0) return;
    let cancelled = false;
    let cursor = 0;
    const pages = [...wikiPages];
    const runWorker = async () => {
      while (!cancelled) {
        const page = pages[cursor++];
        if (!page) return;
        const queryKey = ['wiki-page', kbId, page.id] as const;
        if (qc.getQueryData(queryKey)) continue;
        try {
          await qc.prefetchQuery({
            queryKey,
            queryFn: () => wikiApi.page(page.id),
            staleTime: WIKI_PAGE_STALE_MS,
            gcTime: WIKI_PAGE_STALE_MS * 3,
          });
        } catch {
          // 单个页面预加载失败不影响当前阅读；用户打开时仍会走正常请求。
        }
      }
    };
    const timer = window.setTimeout(() => {
      const workerCount = Math.min(WIKI_PAGE_PREFETCH_CONCURRENCY, pages.length);
      void Promise.all(Array.from({ length: workerCount }, runWorker));
    }, 120);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [kbId, qc, wikiPageSignature]);

  useEffect(() => {
    const refreshGeneratedAssets = () => {
      qc.invalidateQueries({ queryKey: ['wiki', kbId] });
      qc.invalidateQueries({ queryKey: ['wiki-page', kbId] });
      qc.invalidateQueries({ queryKey: ['graph', kbId] });
      qc.invalidateQueries({ queryKey: ['kb-metrics', kbId] });
    };
    if (!hasProcessingDocs) {
      refreshGeneratedAssets();
      return;
    }
    const id = window.setInterval(refreshGeneratedAssets, 5000);
    return () => window.clearInterval(id);
  }, [hasProcessingDocs, kbId, qc]);

  const agentDoc = docs.find((d) => d.id === agentDocId);

  const selectWikiPage = (id: string) => {
    setContentMode('wiki');
    setSelectedWikiId(id);
  };

  const selectDocument = (docId: string) => {
    ++docSwitchSeq.current;
    setSelectedDocId(docId);
    setSelectedWikiId(null);
    setContentMode('document');
    if (isMobile) setMobileView('middle');
  };

  const wikiEmptyMessage =
    contentMode === 'document'
      ? '正在加载文件预览…'
      : undefined;

  const moveModule = (id: ModId, target: DropTarget) => {
    setLayout((prev) => {
      const next: Record<ColId, Slot[]> = {
        left: prev.left.map((s): Slot => ({ modules: [...s.modules], active: s.active, defaultSize: s.defaultSize })),
        middle: prev.middle.map((s): Slot => ({ modules: [...s.modules], active: s.active, defaultSize: s.defaultSize })),
        right: prev.right.map((s): Slot => ({ modules: [...s.modules], active: s.active, defaultSize: s.defaultSize })),
      };
      let srcCol: ColId | null = null, srcSlot = -1;
      (Object.keys(next) as ColId[]).forEach((c) => {
        next[c].forEach((s, si) => { if (s.modules.includes(id)) { srcCol = c; srcSlot = si; } });
      });
      if (srcCol === null) return prev;
      const srcColId: ColId = srcCol;
      const src: Slot = next[srcColId][srcSlot];
      src.modules = src.modules.filter((m: ModId) => m !== id);
      if (src.active >= src.modules.length) src.active = Math.max(0, src.modules.length - 1);
      if (target.kind === 'tab' && target.slot >= 0) {
        const dest = next[target.col][target.slot];
        if (dest) { dest.modules.push(id); dest.active = dest.modules.length - 1; }
      } else if (target.kind === 'before' || target.kind === 'after') {
        next[target.col].splice(target.kind === 'before' ? target.slot : target.slot + 1, 0, { modules: [id], active: 0 });
      } else if (target.kind === 'empty') {
        next[target.col].push({ modules: [id], active: 0 });
      }
      (Object.keys(next) as ColId[]).forEach((c) => { next[c] = next[c].filter((s) => s.modules.length > 0); });
      return next;
    });
  };

  const setActive = (col: ColId, slot: number, idx: number) => {
    setLayout((prev) => {
      const next: Record<ColId, Slot[]> = { left: prev.left.map((s): Slot => ({ ...s })), middle: prev.middle.map((s): Slot => ({ ...s })), right: prev.right.map((s): Slot => ({ ...s })) };
      next[col][slot].active = idx;
      return next;
    });
  };

  const renderModule = (id: ModId) => {
    switch (id) {
      case 'files':
        return (
          <FilesPanel
            docs={docs}
            selectedId={selectedDocId}
            onSelect={selectDocument}
            onUpload={() => setUploadOpen(true)}
            onInspect={(d) => setAgentDocId(d)}
            onRetry={(docId) => {
              documentsApi.retry(docId).then(() => qc.invalidateQueries({ queryKey: ['docs', kbId] }));
            }}
          />
        );
      case 'vkeys':
        return (
          <VkeyListPanel
            pages={vkeyPages}
            tree={wikiIndex?.tree ?? []}
            selectedPageId={currentWikiId}
            onSelectPage={selectWikiPage}
          />
        );
      case 'stats':
        return <StatsPanel stats={kbStats ?? null} />;
      case 'content':
        return (
          <ContentPanel
            pages={wikiPages}
            selectedPage={currentWikiPage}
            selectedPageId={currentWikiId}
            mode={contentMode}
            documentPreview={documentPreview ?? null}
            isDocumentLoading={!!selectedDocId && documentPreviewFetching}
            isPageLoading={!!currentWikiId && wikiPageFetching}
            emptyMessage={wikiEmptyMessage}
            onSelectPage={selectWikiPage}
            onCompile={() => wikiApi.compile(kbId).then(() => {
              qc.invalidateQueries({ queryKey: ['wiki', kbId] });
              qc.invalidateQueries({ queryKey: ['wiki-page', kbId] });
            })}
          />
        );
      case 'graph':
        return (
          <Graph
            kbId={kbId}
            centerWikiPageId={contentMode === 'wiki' ? currentWikiId : null}
            compact
            onExpand={() => setGraphFull(true)}
            onSelectWikiPage={selectWikiPage}
          />
        );
      case 'qa':
        return <QA kbId={kbId} />;
      case 'concepts':
        return <ConceptList kbId={kbId} />;
    }
  };

  const dropHandlers = (target: DropTarget) => ({
    onDragOver: (e: RDragEvent) => { e.preventDefault(); setDropAt(target); },
    onDragLeave: () => setDropAt((prev) => (prev && sameTarget(prev, target) ? null : prev)),
    onDrop: (e: RDragEvent) => {
      e.preventDefault();
      const mod = e.dataTransfer.getData('text/module') as ModId;
      if (mod) moveModule(mod, target);
      setDropAt(null);
    },
  });

  const renderColumn = (col: ColId) => {
    const slots = layout[col];
    if (slots.length === 0) {
      return (
        <div
          className="h-full m-1 border-2 border-dashed border-border rounded-md flex items-center justify-center text-muted-foreground text-xs"
          {...dropHandlers({ col, slot: -1, kind: 'empty' })}
        >
          拖入模块到此栏
        </div>
      );
    }
    return (
      <ResizablePanelGroup direction="vertical" className="gap-px h-full">
        {slots.map((slot, sIdx) => (
          <SlotPanel
            key={sIdx}
            col={col} slotIdx={sIdx} slot={slot} total={slots.length} isFirst={sIdx === 0}
            dropAt={dropAt} dropHandlers={dropHandlers}
            onSelectTab={(i: number) => setActive(col, sIdx, i)}
            renderModule={renderModule}
          />
        ))}
      </ResizablePanelGroup>
    );
  };

  const fullscreen = graphFull && (
    <div className="absolute inset-0 z-50 bg-[#0b0f14]">
      <Graph
        kbId={kbId}
        centerWikiPageId={contentMode === 'wiki' ? currentWikiId : null}
        onClose={() => setGraphFull(false)}
        onSelectWikiPage={selectWikiPage}
      />
    </div>
  );

  if (immersive) {
    return (
      <div className="relative h-full bg-background">
        <button
          onClick={onExitImmersive}
          title="退出沉浸式"
          className="group absolute top-0 left-1/2 -translate-x-1/2 z-10 w-10 h-6 flex items-center justify-center text-muted-foreground/40 hover:text-foreground hover:bg-accent/60 rounded-b-md transition-colors"
        >
          <ChevronUp className="w-4 h-4 transition-transform group-hover:-translate-y-0.5" />
        </button>
        <div className="h-full overflow-auto">
          <ContentPanel
            pages={wikiPages}
            selectedPage={currentWikiPage}
            selectedPageId={currentWikiId}
            mode={contentMode}
            documentPreview={documentPreview ?? null}
            isDocumentLoading={!!selectedDocId && documentPreviewFetching}
            isPageLoading={!!currentWikiId && wikiPageFetching}
            emptyMessage={wikiEmptyMessage}
            onSelectPage={selectWikiPage}
            onCompile={() => wikiApi.compile(kbId).then(() => {
              qc.invalidateQueries({ queryKey: ['wiki', kbId] });
              qc.invalidateQueries({ queryKey: ['wiki-page', kbId] });
            })}
          />
        </div>
      </div>
    );
  }

  if (isMobile) {
    return (
      <div className="relative h-full flex flex-col bg-muted/30">
        {fullscreen}
        <div className="flex-1 min-h-0">{renderColumn(mobileView)}</div>
        <nav className="shrink-0 border-t border-border bg-card grid grid-cols-3">
          {([['left', FolderClosed, '文件'], ['middle', BookOpen, 'Wiki'], ['right', Network, '图谱/问答']] as const).map(([col, Icon, label]) => (
            <button key={col} onClick={() => setMobileView(col)} className={`flex flex-col items-center gap-0.5 py-2 text-xs transition-colors ${mobileView === col ? 'text-indigo-600' : 'text-muted-foreground'}`}>
              <Icon className="w-4 h-4" />{label}
            </button>
          ))}
        </nav>
        <UploadDialog open={uploadOpen} onOpenChange={setUploadOpen} kbId={kbId} onUploaded={() => qc.invalidateQueries({ queryKey: ['docs', kbId] })} />
        <AgentRunDialog open={!!agentDocId} onOpenChange={(o) => !o && setAgentDocId(null)} documentId={agentDocId} documentName={agentDoc?.original_filename} />
      </div>
    );
  }

  return (
    <div className="relative h-full p-1 bg-muted/30">
      {fullscreen}

      {!leftVisible && (
        <button onClick={() => setLeftVisible(true)} title="显示左栏" className="absolute left-1 top-1/2 -translate-y-1/2 z-10 w-5 h-12 rounded-r-md bg-card border border-l-0 border-border hover:bg-accent flex items-center justify-center">
          <PanelLeftOpen className="w-3.5 h-3.5 text-muted-foreground" />
        </button>
      )}
      {!rightVisible && (
        <button onClick={() => setRightVisible(true)} title="显示右栏" className="absolute right-1 top-1/2 -translate-y-1/2 z-10 w-5 h-12 rounded-l-md bg-card border border-r-0 border-border hover:bg-accent flex items-center justify-center">
          <PanelRightOpen className="w-3.5 h-3.5 text-muted-foreground" />
        </button>
      )}

      <ResizablePanelGroup direction="horizontal" className="gap-px">
        {leftVisible && (
          <>
            <ResizablePanel defaultSize={22} minSize={14} maxSize={35} id="left" order={1}>
              <div className="h-full relative">
                <button onClick={() => setLeftVisible(false)} title="隐藏左栏" className="absolute top-1 right-1 z-10 p-1 rounded hover:bg-accent">
                  <PanelLeftClose className="w-3.5 h-3.5 text-muted-foreground" />
                </button>
                {renderColumn('left')}
              </div>
            </ResizablePanel>
            <ResizableHandle className="!bg-transparent !w-px hover:!bg-indigo-300/60 transition-colors" />
          </>
        )}
        <ResizablePanel defaultSize={45} minSize={30} id="middle" order={2}>
          {renderColumn('middle')}
        </ResizablePanel>
        {rightVisible && (
          <>
            <ResizableHandle className="!bg-transparent !w-px hover:!bg-indigo-300/60 transition-colors" />
            <ResizablePanel defaultSize={33} minSize={20} maxSize={55} id="right" order={3}>
              <div className="h-full relative">
                <button onClick={() => setRightVisible(false)} title="隐藏右栏" className="absolute top-1 right-1 z-10 p-1 rounded hover:bg-accent">
                  <PanelRightClose className="w-3.5 h-3.5 text-muted-foreground" />
                </button>
                {renderColumn('right')}
              </div>
            </ResizablePanel>
          </>
        )}
      </ResizablePanelGroup>

      <UploadDialog open={uploadOpen} onOpenChange={setUploadOpen} kbId={kbId} onUploaded={() => qc.invalidateQueries({ queryKey: ['docs', kbId] })} />
      <AgentRunDialog open={!!agentDocId} onOpenChange={(o) => !o && setAgentDocId(null)} documentId={agentDocId} documentName={agentDoc?.original_filename} />
    </div>
  );
}

function SlotPanel({ col, slotIdx, slot, total, isFirst, dropAt, dropHandlers, onSelectTab, renderModule }: any) {
  const activeMod = slot.modules[slot.active] as ModId;
  const beforeHot = dropAt?.col === col && dropAt.slot === slotIdx && dropAt.kind === 'before';
  const afterHot = dropAt?.col === col && dropAt.slot === slotIdx && dropAt.kind === 'after';
  const tabHot = dropAt?.col === col && dropAt.slot === slotIdx && dropAt.kind === 'tab';
  return (
    <>
      {!isFirst && <ResizableHandle className="!bg-transparent !h-px hover:!bg-indigo-300/60 transition-colors" />}
      <ResizablePanel defaultSize={slot.defaultSize ?? 100 / total} minSize={8}>
        <div className="relative h-full">
          <Card className={`h-full flex flex-col overflow-hidden p-0 gap-0 rounded-none ${tabHot ? 'bg-indigo-50' : ''}`}>
            <div className="flex items-center border-b border-border bg-muted/40" {...dropHandlers({ col, slot: slotIdx, kind: 'tab' })}>
              {slot.modules.map((m: ModId, i: number) => {
                const meta = MODULE_META[m];
                const isActive = i === slot.active;
                return (
                  <div
                    key={m}
                    draggable
                    onDragStart={(e: RDragEvent) => { e.dataTransfer.setData('text/module', m); e.dataTransfer.effectAllowed = 'move'; }}
                    onClick={() => onSelectTab(i)}
                    className={`px-2 py-1.5 flex items-center gap-1.5 text-xs cursor-grab active:cursor-grabbing border-r border-border ${isActive ? 'bg-card text-foreground' : 'text-muted-foreground hover:text-foreground'}`}
                  >
                    <GripVertical className="w-3 h-3" />
                    <meta.icon className="w-3.5 h-3.5" />
                    <span>{meta.title}</span>
                  </div>
                );
              })}
              <div className="flex-1" />
            </div>
            <div className="flex-1 min-h-0 overflow-hidden">
              {activeMod && renderModule(activeMod)}
            </div>
          </Card>
          <div className={`absolute left-0 right-0 top-0 h-3 z-10 ${beforeHot ? 'bg-indigo-500/30' : ''}`} {...dropHandlers({ col, slot: slotIdx, kind: 'before' })} />
          <div className={`absolute left-0 right-0 bottom-0 h-3 z-10 ${afterHot ? 'bg-indigo-500/30' : ''}`} {...dropHandlers({ col, slot: slotIdx, kind: 'after' })} />
          {beforeHot && <div className="absolute left-0 right-0 top-0 h-0.5 bg-indigo-500 z-20" />}
          {afterHot && <div className="absolute left-0 right-0 bottom-0 h-0.5 bg-indigo-500 z-20" />}
        </div>
      </ResizablePanel>
    </>
  );
}

function FilesPanel({ docs, selectedId, onSelect, onUpload, onInspect, onRetry }: {
  docs: DocumentItem[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onUpload: () => void;
  onInspect: (id: string) => void;
  onRetry: (id: string) => void;
}) {
  const [q, setQ] = useState('');
  const filtered = docs.filter((d) => d.original_filename.toLowerCase().includes(q.toLowerCase()));
  return (
    <div className="h-full flex flex-col bg-card">
      <div className="px-2 py-1.5 border-b border-border flex items-center gap-1">
        <div className="relative flex-1">
          <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-muted-foreground" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="搜索文件…" className="pl-7 h-7 text-xs" />
        </div>
        <Button size="icon" variant="ghost" className="h-7 w-7" onClick={onUpload}>
          <Upload className="w-3.5 h-3.5" />
        </Button>
      </div>
      <div className="flex-1 overflow-auto p-1 space-y-0.5">
        {filtered.map((d) => (
          <FileItem key={d.id} doc={d} active={d.id === selectedId} onClick={() => onSelect(d.id)} onInspect={() => onInspect(d.id)} onRetry={() => onRetry(d.id)} />
        ))}
        {filtered.length === 0 && <div className="text-muted-foreground text-sm text-center py-8">无文件</div>}
      </div>
    </div>
  );
}

function FileItem({ doc, active, onClick, onInspect, onRetry }: { doc: DocumentItem; active: boolean; onClick: () => void; onInspect: () => void; onRetry: () => void }) {
  const ext = doc.file_ext?.replace('.', '') ?? 'txt';
  const Icon = EXT_ICON[ext] ?? FileText;
  const isReady = doc.status === 'ready';
  const isFailed = doc.status === 'failed';
  const isProcessing = !isReady && !isFailed && doc.status !== 'deleted';
  const sizeMB = (doc.size_bytes / 1024 / 1024).toFixed(1);
  return (
    <div
      onClick={onClick}
      className={`w-full text-left rounded-md px-2 py-1.5 flex items-center gap-2 cursor-pointer transition-colors ${active ? 'bg-accent' : 'hover:bg-accent/50'}`}
    >
      <Icon className="w-3.5 h-3.5 text-muted-foreground shrink-0" />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1">
          <div className="text-foreground text-sm truncate flex-1">{doc.original_filename}</div>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button onClick={(e) => e.stopPropagation()} className="p-0.5 rounded hover:bg-background -mr-1">
                <MoreVertical className="w-3.5 h-3.5 text-muted-foreground" />
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onClick={(e) => { e.stopPropagation(); onInspect(); }}>
                <Activity className="w-3.5 h-3.5 mr-2" />查看处理流水线
              </DropdownMenuItem>
              <DropdownMenuItem><Eye className="w-3.5 h-3.5 mr-2" />查看片段</DropdownMenuItem>
              {isFailed && (
                <DropdownMenuItem onClick={(e) => { e.stopPropagation(); onRetry(); }}>
                  <RotateCw className="w-3.5 h-3.5 mr-2" />重试处理
                </DropdownMenuItem>
              )}
              <DropdownMenuItem className="text-rose-600"><Trash2 className="w-3.5 h-3.5 mr-2" />删除文件</DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
        <div className="text-muted-foreground text-[11px] flex items-center gap-1 truncate">
          {isReady && <CheckCircle2 className="w-3 h-3 text-emerald-600 shrink-0" />}
          {isFailed && <AlertCircle className="w-3 h-3 text-rose-600 shrink-0" />}
          {isProcessing && <Loader2 className="w-3 h-3 text-amber-600 animate-spin shrink-0" />}
          <span className="uppercase">{ext}</span>
          <span>·</span>
          <span>{sizeMB} MB</span>
          {isReady && doc.chunk_count > 0 && <><span>·</span><span>{doc.chunk_count}c</span></>}
          {isProcessing && <span>· {STATUS_LABEL[doc.status] ?? doc.status}</span>}
          {isFailed && doc.error_message && <span className="text-rose-500 truncate">· {doc.error_message}</span>}
        </div>
      </div>
    </div>
  );
}

function StatsPanel({ stats }: { stats: KnowledgeBaseStats | null }) {
  if (!stats) return <div className="h-full flex items-center justify-center"><Loader2 className="w-5 h-5 animate-spin text-muted-foreground" /></div>;
  return (
    <div className="h-full overflow-auto p-3 bg-card">
      <div className="grid grid-cols-3 gap-1.5">
        <Stat label="文档" value={stats.document_count} />
        <Stat label="chunks" value={stats.chunk_count} />
        <Stat label="概念" value={stats.concept_count} />
        <Stat label="Wiki" value={stats.wiki_page_count} />
        <Stat label="链接" value={stats.wiki_link_count} />
        <Stat label="关系" value={stats.relation_count} />
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg border border-border bg-muted/40 px-3 py-2.5">
      <div className="text-foreground text-xl font-semibold leading-none mb-1">{value}</div>
      <div className="text-muted-foreground text-xs">{label}</div>
    </div>
  );
}

function VkeyListPanel({ pages, tree, selectedPageId, onSelectPage }: {
  pages: WikiPageSummary[];
  tree: WikiTreeNode[];
  selectedPageId: string | null;
  onSelectPage: (id: string) => void;
}) {
  const [query, setQuery] = useState('');
  const [type, setType] = useState('all');
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const types = useMemo(() => Array.from(new Set(pages.map((page) => page.page_type))).sort(), [pages]);
  const filteredTree = useMemo(
    () => filterVkeyTree(tree, query, type),
    [tree, query, type],
  );
  useEffect(() => {
    setExpanded((prev) => {
      const next = { ...prev };
      for (const node of tree) {
        if (node.type === 'folder') next[node.path] = true;
      }
      return next;
    });
  }, [tree]);
  return (
    <div className="h-full flex flex-col bg-card">
      <div className="p-2 border-b border-border space-y-2">
        <div className="relative">
          <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-muted-foreground" />
          <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="搜索 Vkey..." className="pl-7 h-8 text-xs" />
        </div>
        <div className="flex gap-1 overflow-x-auto">
          <button onClick={() => setType('all')} className={`px-2 py-0.5 rounded text-xs whitespace-nowrap ${type === 'all' ? 'bg-accent text-foreground' : 'text-muted-foreground'}`}>全部</button>
          {types.map((item) => (
            <button key={item} onClick={() => setType(item)} className={`px-2 py-0.5 rounded text-xs whitespace-nowrap ${type === item ? 'bg-accent text-foreground' : 'text-muted-foreground'}`}>{TYPE_LABEL[item] ?? item}</button>
          ))}
        </div>
      </div>
      <div className="flex-1 overflow-auto p-2 space-y-0.5">
        {filteredTree.map((node) => (
          <VkeyTreeItem
            key={`${node.type}-${node.path}-${node.id ?? ''}`}
            node={node}
            depth={0}
            expanded={expanded}
            query={query}
            selectedPageId={selectedPageId}
            onToggle={(path) => setExpanded((state) => ({ ...state, [path]: !state[path] }))}
            onSelectPage={onSelectPage}
          />
        ))}
        {filteredTree.length === 0 && <div className="text-muted-foreground text-xs p-3 text-center">暂无匹配的 Vkey</div>}
      </div>
    </div>
  );
}

function filterVkeyTree(nodes: WikiTreeNode[], query: string, type: string): WikiTreeNode[] {
  const q = query.trim().toLowerCase();
  const walk = (node: WikiTreeNode): WikiTreeNode | null => {
    if (node.type === 'page') {
      const page = node.page;
      if (!page || page.page_role === 'query' || page.page_type === 'query') return null;
      const matchesType = type === 'all' || page.page_type === type;
      const haystack = `${page.title} ${page.slug} ${page.relative_path}`.toLowerCase();
      const matchesQuery = !q || haystack.includes(q);
      return matchesType && matchesQuery ? node : null;
    }
    const children = (node.children ?? []).map(walk).filter(Boolean) as WikiTreeNode[];
    if (children.length === 0) return null;
    return { ...node, children };
  };
  return nodes.map(walk).filter(Boolean) as WikiTreeNode[];
}

function VkeyTreeItem({
  node,
  depth,
  expanded,
  query,
  selectedPageId,
  onToggle,
  onSelectPage,
}: {
  node: WikiTreeNode;
  depth: number;
  expanded: Record<string, boolean>;
  query: string;
  selectedPageId: string | null;
  onToggle: (path: string) => void;
  onSelectPage: (id: string) => void;
}) {
  if (node.type === 'folder') {
    const open = query.trim() ? true : expanded[node.path] !== false;
    return (
      <div>
        <button
          onClick={() => onToggle(node.path)}
          className="w-full flex items-center gap-1 rounded-md px-1.5 py-1.5 text-xs text-muted-foreground hover:bg-accent hover:text-foreground"
          style={{ paddingLeft: 6 + depth * 12 }}
        >
          {open ? <ChevronDown className="w-3.5 h-3.5 shrink-0" /> : <ChevronRight className="w-3.5 h-3.5 shrink-0" />}
          <FolderClosed className="w-3.5 h-3.5 shrink-0" />
          <span className="truncate">{folderLabel(node)}</span>
          <span className="ml-auto text-[10px]">{node.children?.length ?? 0}</span>
        </button>
        {open && (
          <div className="space-y-0.5">
            {(node.children ?? []).map((child) => (
              <VkeyTreeItem
                key={`${child.type}-${child.path}-${child.id ?? ''}`}
                node={child}
                depth={depth + 1}
                expanded={expanded}
                query={query}
                selectedPageId={selectedPageId}
                onToggle={onToggle}
                onSelectPage={onSelectPage}
              />
            ))}
          </div>
        )}
      </div>
    );
  }
  const page = node.page;
  if (!page) return null;
  return (
    <button
      onClick={() => onSelectPage(page.id)}
      className={`w-full text-left px-2 py-2 rounded-md border text-xs ${selectedPageId === page.id ? 'border-indigo-300 bg-indigo-50 text-indigo-700' : 'border-transparent hover:bg-accent text-foreground'}`}
      style={{ paddingLeft: 18 + depth * 12 }}
    >
      <div className="font-medium line-clamp-2">{page.title}</div>
      <div className="mt-1 flex items-center gap-1 text-muted-foreground">
        <Badge variant="outline" className="text-[10px] px-1 py-0">{typeLabel(page)}</Badge>
        <span>{page.source_chunk_ids?.length ?? 0} chunks</span>
        <span>·</span>
        <span>{page.out_link_count} 出链</span>
      </div>
    </button>
  );
}

function DocumentPreviewPanel({ preview, loading, onSelectPage, onCompile }: {
  preview: DocumentPreview | null;
  loading: boolean;
  onSelectPage: (id: string) => void;
  onCompile: () => void;
}) {
  if (loading) {
    return (
      <div className="h-full flex items-center justify-center bg-card text-muted-foreground text-sm">
        <Loader2 className="w-4 h-4 mr-2 animate-spin" />加载文件预览…
      </div>
    );
  }

  if (!preview) {
    return (
      <div className="h-full flex items-center justify-center bg-card text-muted-foreground text-sm">
        选择左侧资料文件查看 raw 预览、chunks 和关联 Vkey
      </div>
    );
  }

  const doc = preview.document;
  const ext = doc.file_ext?.replace('.', '').toUpperCase() || 'FILE';

  return (
    <div className="h-full overflow-auto bg-card">
      <div className="max-w-4xl mx-auto px-6 py-5 space-y-5">
        <div>
          <div className="text-muted-foreground text-xs mb-1">raw source preview · {preview.raw_extract_path}</div>
          <h1 className="text-foreground text-2xl font-medium mb-3">{doc.original_filename}</h1>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline">{ext}</Badge>
            <Badge variant="outline">{STATUS_LABEL[doc.status] ?? doc.status}</Badge>
            <Badge variant="outline">{preview.chunk_total} chunks</Badge>
            <Badge variant="outline">{(doc.size_bytes / 1024 / 1024).toFixed(1)} MB</Badge>
          </div>
        </div>

        <Card className="p-4">
          <div className="flex items-center justify-between gap-3 mb-3">
            <div className="text-foreground font-medium">关联 Vkey</div>
            <div className="text-muted-foreground text-xs">{preview.related_vkeys.length} 个综合页面引用了这个文件</div>
          </div>
          {preview.related_vkeys.length > 0 ? (
            <div className="grid sm:grid-cols-2 gap-2">
              {preview.related_vkeys.map((page) => (
                <button
                  key={page.id}
                  onClick={() => onSelectPage(page.id)}
                  className="text-left rounded-md border border-border px-3 py-2 hover:bg-accent transition-colors"
                >
                  <div className="text-foreground text-sm font-medium line-clamp-2">{page.title}</div>
                  <div className="mt-1 flex flex-wrap items-center gap-1 text-muted-foreground text-xs">
                    <Badge variant="outline" className="text-[10px] px-1 py-0">{typeLabel(page)}</Badge>
                    <span>{page.overlap_chunk_count ?? 0} 个相关 chunk</span>
                  </div>
                </button>
              ))}
            </div>
          ) : (
            <div className="flex items-center justify-between gap-3">
              <div className="text-muted-foreground text-sm">这个文件还没有被任何 Vkey 页面引用。</div>
              <Button variant="outline" size="sm" onClick={onCompile}>
                <RotateCw className="w-3.5 h-3.5 mr-1.5" />编译 Vkey
              </Button>
            </div>
          )}
        </Card>

        <Card className="p-4">
          <div className="text-foreground font-medium mb-3">Raw Extract</div>
          {preview.raw_excerpt ? (
            <pre className="text-xs leading-relaxed text-muted-foreground whitespace-pre-wrap bg-muted/40 rounded-md p-3 max-h-72 overflow-auto">
              {preview.raw_excerpt}
            </pre>
          ) : (
            <div className="text-muted-foreground text-sm">还没有可读的 raw extract。</div>
          )}
        </Card>

        <Card className="p-4">
          <div className="text-foreground font-medium mb-3">Chunk 预览</div>
          <div className="space-y-3">
            {preview.chunks.map((chunk) => (
              <div key={chunk.id} className="rounded-md border border-border p-3">
                <div className="flex flex-wrap items-center gap-2 mb-2 text-xs text-muted-foreground">
                  <code className="bg-accent px-1.5 py-0.5 rounded">{chunk.id}</code>
                  <span>#{chunk.chunk_index}</span>
                  {chunk.page_start != null && <span>第 {chunk.page_start} 页</span>}
                  {chunk.section_path && <span className="truncate">{chunk.section_path}</span>}
                </div>
                <div className="text-sm text-foreground/90 leading-relaxed whitespace-pre-wrap">{chunk.text}</div>
              </div>
            ))}
            {preview.chunks.length === 0 && <div className="text-muted-foreground text-sm">这个文件还没有解析出 chunk。</div>}
          </div>
        </Card>
      </div>
    </div>
  );
}

export function ContentPanel({ pages, selectedPage, selectedPageId, mode, documentPreview, isDocumentLoading, isPageLoading, emptyMessage, onSelectPage, onCompile, readOnly = false }: {
  pages: WikiPageSummary[];
  selectedPage: WikiPageDetail | null;
  selectedPageId: string | null;
  mode?: ContentMode;
  documentPreview?: DocumentPreview | null;
  isDocumentLoading?: boolean;
  isPageLoading?: boolean;
  emptyMessage?: string;
  onSelectPage: (id: string) => void;
  onCompile: () => void;
  readOnly?: boolean;
}) {
  const stripFrontmatter = (text: string) => {
    if (!text.startsWith('---')) return text;
    const end = text.indexOf('\n---', 3);
    return end === -1 ? text : text.slice(end + 4).replace(/^\n/, '');
  };

  const findPage = (target: string) => {
    const normalized = normalizeWikiTarget(target);
    return pages.find((page) => {
      const candidates = [
        page.slug,
        page.title,
        page.relative_path,
        page.relative_path.replace(/\.md$/i, ''),
        page.relative_path.replace(/^concepts\//, '').replace(/\.md$/i, ''),
      ].map(normalizeWikiTarget);
      return candidates.includes(normalized);
    });
  };

  const renderMarkdown = (text: string) => (
    <div className="notelink-markdown">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        urlTransform={(url) => (url.startsWith('notelink-wiki://') ? url : defaultUrlTransform(url))}
        components={{
          a({ href, children }) {
            if (href?.startsWith('notelink-wiki://')) {
              const target = decodeURIComponent(href.replace('notelink-wiki://', ''));
              const page = findPage(target);
              return (
                <button
                  type="button"
                  className="notelink-wikilink"
                  onClick={() => page && onSelectPage(page.id)}
                >
                  {children}
                </button>
              );
            }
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
        {preprocessWikiMarkdown(stripFrontmatter(text))}
      </ReactMarkdown>
    </div>
  );

  if (mode === 'document') {
    return (
      <DocumentPreviewPanel
        preview={documentPreview ?? null}
        loading={!!isDocumentLoading}
        onSelectPage={onSelectPage}
        onCompile={onCompile}
      />
    );
  }

  if (pages.length === 0) {
    return (
      <div className="h-full flex flex-col items-center justify-center gap-4 p-6 bg-card text-center">
        <div className="text-muted-foreground text-sm">还没有 Wiki 页面</div>
        {!readOnly && (
          <Button variant="outline" size="sm" onClick={onCompile}>
            <Activity className="w-3.5 h-3.5 mr-1.5" />编译 Wiki
          </Button>
        )}
      </div>
    );
  }

  const selectedSummary = selectedPageId ? pages.find((p) => p.id === selectedPageId) : null;
  const lintStatus = selectedSummary?.lint_status ?? 'unknown';

  return (
    <div className="h-full flex flex-col bg-card">
      <div className="flex-1 overflow-auto">
        {selectedPage ? (
          <div className="max-w-3xl mx-auto px-6 py-5">
            <div className="text-muted-foreground text-xs mb-1">{selectedPage.relative_path ?? `${selectedPage.page_type}/${selectedPage.slug}.md`}</div>
            <h1 className="text-foreground text-2xl font-medium mb-3">{selectedPage.title}</h1>
            <div className="flex flex-wrap items-center gap-2 mb-5">
              <Badge variant="outline">{typeLabel(selectedPage)}</Badge>
              <Badge
                className={
                  lintStatus === 'ok'
                    ? 'bg-emerald-100 text-emerald-700 hover:bg-emerald-100'
                    : 'bg-amber-100 text-amber-700 hover:bg-amber-100'
                }
              >
                <ShieldCheck className="w-3 h-3 mr-0.5" />lint: {lintStatus}
              </Badge>
            </div>
            <div className="mb-6">{renderMarkdown(selectedPage.markdown)}</div>
            {selectedPage.outgoing_links?.length > 0 && (
              <Card className="p-4 mb-3">
                <div className="flex items-center gap-1.5 mb-2 text-foreground"><Link2 className="w-4 h-4" /><span>出链 ({selectedPage.outgoing_links.length})</span></div>
                <div className="flex flex-wrap gap-1.5">
                  {selectedPage.outgoing_links.map((l) => {
                    const t = pages.find((p) => p.id === l.target_page_id || p.slug === l.target_slug);
                    return (
                      <Badge
                        key={l.id}
                        variant="outline"
                        className={`cursor-pointer ${l.is_broken ? 'text-rose-500' : 'text-indigo-600'}`}
                        onClick={() => t && onSelectPage(t.id)}
                      >
                        {l.anchor_text || l.target_slug}
                      </Badge>
                    );
                  })}
                </div>
              </Card>
            )}
            {selectedPage.sources?.length > 0 && (
              <Card className="p-4">
                <div className="text-foreground mb-2">来源 sources</div>
                <div className="space-y-1.5">
                  {selectedPage.sources.map((s, i) => (
                    <div key={i} className="text-muted-foreground text-sm flex items-center gap-2 flex-wrap">
                      <FileText className="w-3.5 h-3.5 shrink-0" />
                      <span>{s.filename ?? s.document_id}</span>
                      {s.page_start != null && <><span>·</span><span>第 {s.page_start} 页</span></>}
                      <span>·</span>
                      <code className="text-xs bg-accent px-1.5 py-0.5 rounded">{s.chunk_id}</code>
                    </div>
                  ))}
                </div>
              </Card>
            )}
          </div>
        ) : (
          <div className="flex items-center justify-center h-full text-muted-foreground text-sm px-6 text-center">
            {isPageLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : (emptyMessage ?? '选择左侧 Wiki 页面')}
          </div>
        )}
      </div>
      <div className="px-3 py-1.5 border-t border-border bg-muted/30 flex items-center gap-2 text-xs overflow-x-auto shrink-0">
        <div className="flex items-center gap-1 text-foreground shrink-0"><Activity className="w-3 h-3" />Vkey 页面</div>
        <div className="flex gap-1 overflow-x-auto">
          {pages.map((p) => (
            <button
              key={p.id}
              onClick={() => onSelectPage(p.id)}
              className={`px-2 py-0.5 rounded whitespace-nowrap ${selectedPageId === p.id ? 'bg-accent text-foreground' : 'text-muted-foreground hover:text-foreground'}`}
            >
              {p.title}
            </button>
          ))}
        </div>
        {!readOnly && (
          <Button variant="ghost" size="sm" className="h-5 px-2 ml-auto shrink-0" onClick={onCompile}>
            <RotateCw className="w-3 h-3 mr-1" />编译
          </Button>
        )}
      </div>
    </div>
  );
}
