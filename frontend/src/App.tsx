import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BookOpen, Loader2, Lock, Network } from 'lucide-react';
import { Login } from './components/Login';
import { Topbar } from './components/Topbar';
import { ContentPanel, Workspace } from './components/Workspace';
import { Graph } from './components/Graph';
import { Button } from './components/ui/button';
import { Card } from './components/ui/card';
import { Input } from './components/ui/input';
import { apiMessage } from './api/client';
import { authApi, kbApi, shareApi } from './api/notelink';
import type { KnowledgeBase, User } from './types/api';

function publicShareTokenFromPath() {
  if (typeof window === 'undefined') return null;
  const match = window.location.pathname.match(/^\/share\/([^/?#]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

export default function App() {
  const shareToken = publicShareTokenFromPath();
  const [user, setUser] = useState<User | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [kbId, setKbId] = useState<string | null>(null);
  const [immersive, setImmersive] = useState(false);
  const qc = useQueryClient();

  useEffect(() => {
    if (shareToken) {
      setAuthChecked(true);
      return;
    }
    authApi.me()
      .then((u) => { setUser(u); })
      .catch(() => {})
      .finally(() => setAuthChecked(true));
  }, [shareToken]);

  // When any API call returns 401, clear state and redirect to login
  useEffect(() => {
    const handler = () => {
      setUser(null);
      setKbId(null);
      qc.clear();
    };
    window.addEventListener('notelink:unauthorized', handler);
    return () => window.removeEventListener('notelink:unauthorized', handler);
  }, [qc]);

  // Load initial KB after auth
  const { data: kbs } = useQuery({
    queryKey: ['kbs'],
    queryFn: kbApi.list,
    enabled: !!user,
    staleTime: 30000,
  });

  useEffect(() => {
    if (!kbId && kbs?.length) setKbId(kbs[0].id);
  }, [kbs?.length]);

  if (shareToken) {
    return <PublicSharePage token={shareToken} />;
  }

  if (!authChecked) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background">
        <div className="text-muted-foreground text-sm">加载中…</div>
      </div>
    );
  }

  if (!user) {
    return <Login onLogin={() => authApi.me().then(setUser)} />;
  }

  const handleKbCreated = (kb: KnowledgeBase) => {
    qc.invalidateQueries({ queryKey: ['kbs'] });
    setKbId(kb.id);
  };

  const handleKbUpdated = (kb: KnowledgeBase) => {
    qc.invalidateQueries({ queryKey: ['kbs'] });
  };

  const handleKbDeleted = () => {
    qc.invalidateQueries({ queryKey: ['kbs'] });
    setKbId(null);
  };

  const handleLogout = () => {
    setUser(null);
    setKbId(null);
    qc.clear();
  };

  return (
    <div className="h-screen flex flex-col bg-background overflow-hidden">
      {!immersive && (
        <Topbar
          kbId={kbId}
          user={user}
          onKbChange={setKbId}
          onLogout={handleLogout}
          immersive={immersive}
          onToggleImmersive={() => setImmersive((v) => !v)}
          onKbCreated={handleKbCreated}
          onKbUpdated={handleKbUpdated}
          onKbDeleted={handleKbDeleted}
        />
      )}
      <div className="flex-1 min-h-0">
        {kbId ? (
          <Workspace
            kbId={kbId}
            immersive={immersive}
            onExitImmersive={() => setImmersive(false)}
          />
        ) : (
          <EmptyState onCreateClick={() => {}} />
        )}
      </div>
    </div>
  );
}

function PublicSharePage({ token }: { token: string }) {
  const qc = useQueryClient();
  const [password, setPassword] = useState('');
  const [shareNonce, setShareNonce] = useState<string | null>(null);
  const [selectedPageId, setSelectedPageId] = useState<string | null>(null);
  const [verifiedVersion, setVerifiedVersion] = useState(0);

  const shareQuery = useQuery({
    queryKey: ['public-share', token, verifiedVersion],
    queryFn: () => shareApi.publicGet(token),
    retry: false,
  });

  useEffect(() => {
    const error = shareQuery.error as any;
    const payload = error?.response?.data?.error;
    if (payload?.code === 'PASSWORD_REQUIRED') {
      setShareNonce(payload.details?.share_nonce ?? null);
    }
  }, [shareQuery.error]);

  const pages = shareQuery.data?.wiki_index.pages ?? [];
  useEffect(() => {
    if (!selectedPageId && pages.length > 0) setSelectedPageId(pages[0].id);
    if (selectedPageId && pages.length > 0 && !pages.some((page) => page.id === selectedPageId)) {
      setSelectedPageId(pages[0].id);
    }
  }, [pages, selectedPageId]);

  const pageQuery = useQuery({
    queryKey: ['public-share-page', token, selectedPageId],
    queryFn: () => shareApi.publicWikiPage(token, selectedPageId!),
    enabled: !!shareQuery.data && !!selectedPageId && shareQuery.data.share.share_scope !== 'graph_only',
    staleTime: 5 * 60 * 1000,
  });

  useEffect(() => {
    if (!shareQuery.data || pages.length === 0) return;
    let cancelled = false;
    let cursor = 0;
    const runWorker = async () => {
      while (!cancelled) {
        const page = pages[cursor++];
        if (!page) return;
        await qc.prefetchQuery({
          queryKey: ['public-share-page', token, page.id],
          queryFn: () => shareApi.publicWikiPage(token, page.id),
          staleTime: 5 * 60 * 1000,
        }).catch(() => undefined);
      }
    };
    const workerCount = Math.min(4, pages.length);
    void Promise.all(Array.from({ length: workerCount }, runWorker));
    return () => {
      cancelled = true;
    };
  }, [pages, qc, shareQuery.data, token]);

  const verifyPassword = useMutation({
    mutationFn: () => shareApi.verifyPassword(token, password, shareNonce ?? ''),
    onSuccess: () => {
      setShareNonce(null);
      setPassword('');
      setVerifiedVersion((value) => value + 1);
      qc.invalidateQueries({ queryKey: ['public-share', token] });
    },
  });

  const passwordRequired = !shareQuery.data && shareNonce;

  if (shareQuery.isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background text-muted-foreground">
        <Loader2 className="w-5 h-5 mr-2 animate-spin" />加载分享内容…
      </div>
    );
  }

  if (passwordRequired) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-muted/30 px-4">
        <Card className="w-full max-w-sm p-6">
          <div className="w-10 h-10 rounded-xl bg-indigo-100 text-indigo-600 flex items-center justify-center mb-4">
            <Lock className="w-5 h-5" />
          </div>
          <h1 className="text-xl font-semibold text-foreground mb-1">请输入分享密码</h1>
          <p className="text-sm text-muted-foreground mb-4">这个分享链接受密码保护，验证后可匿名查看。</p>
          <form
            className="space-y-3"
            onSubmit={(event) => {
              event.preventDefault();
              verifyPassword.mutate();
            }}
          >
            <Input type="password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="访问密码" />
            {verifyPassword.isError && <div className="text-xs text-rose-600">{apiMessage(verifyPassword.error)}</div>}
            <Button className="w-full" disabled={!password || verifyPassword.isPending}>
              {verifyPassword.isPending ? '验证中…' : '进入知识库'}
            </Button>
          </form>
        </Card>
      </div>
    );
  }

  if (shareQuery.isError || !shareQuery.data) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background text-center px-6">
        <div>
          <div className="text-lg font-medium text-foreground mb-1">分享链接不可用</div>
          <div className="text-sm text-muted-foreground">{apiMessage(shareQuery.error)}</div>
        </div>
      </div>
    );
  }

  const data = shareQuery.data;
  const showWiki = data.share.share_scope !== 'graph_only';
  const showGraph = data.share.share_scope !== 'kb_overview';

  return (
    <div className="h-screen flex flex-col bg-background overflow-hidden">
      <header className="h-14 shrink-0 border-b border-border bg-card flex items-center justify-between px-4">
        <div className="min-w-0">
          <div className="text-foreground font-semibold truncate">{data.knowledge_base.title}</div>
          <div className="text-xs text-muted-foreground">
            公开分享 · {data.knowledge_base.stats.wiki_page_count} Wiki · {data.knowledge_base.stats.relation_count} 关系
          </div>
        </div>
        <div className="text-xs text-muted-foreground">NoteLink</div>
      </header>
      <main className="flex-1 min-h-0 grid grid-cols-[260px_minmax(0,1fr)_minmax(360px,38vw)]">
        <aside className="border-r border-border bg-card min-h-0 overflow-auto">
          <div className="px-3 py-2 border-b border-border text-xs text-muted-foreground flex items-center gap-1.5">
            <BookOpen className="w-3.5 h-3.5" />Vkey 页面
          </div>
          <div className="p-2 space-y-1">
            {pages.map((page) => (
              <button
                key={page.id}
                onClick={() => setSelectedPageId(page.id)}
                className={`w-full text-left px-3 py-2 rounded-md text-sm ${selectedPageId === page.id ? 'bg-indigo-50 text-indigo-700' : 'hover:bg-accent text-foreground'}`}
              >
                <div className="font-medium line-clamp-2">{page.title}</div>
                <div className="text-xs text-muted-foreground mt-0.5">{page.relative_path}</div>
              </button>
            ))}
            {pages.length === 0 && <div className="text-muted-foreground text-sm p-4 text-center">暂无可分享页面</div>}
          </div>
        </aside>
        <section className="min-h-0 overflow-hidden">
          {showWiki ? (
            <ContentPanel
              pages={pages}
              selectedPage={pageQuery.data ?? null}
              selectedPageId={selectedPageId}
              isPageLoading={pageQuery.isFetching}
              onSelectPage={setSelectedPageId}
              onCompile={() => {}}
              readOnly
            />
          ) : (
            <div className="h-full flex items-center justify-center text-muted-foreground text-sm">这个链接仅分享图谱。</div>
          )}
        </section>
        <section className="min-h-0 border-l border-border">
          {showGraph ? (
            <Graph
              kbId={data.knowledge_base.id}
              shareToken={token}
              centerWikiPageId={selectedPageId}
              onSelectWikiPage={setSelectedPageId}
              compact
            />
          ) : (
            <div className="h-full flex items-center justify-center gap-2 text-muted-foreground text-sm">
              <Network className="w-4 h-4" />这个链接仅分享知识库概览。
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

function EmptyState({ onCreateClick }: { onCreateClick: () => void }) {
  return (
    <div className="h-full flex flex-col items-center justify-center gap-4 text-center px-6">
      <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-500 flex items-center justify-center">
        <svg viewBox="0 0 24 24" className="w-8 h-8 text-white" fill="none" stroke="currentColor" strokeWidth="2">
          <circle cx="6" cy="6" r="2.5" />
          <circle cx="18" cy="6" r="2.5" />
          <circle cx="12" cy="18" r="2.5" />
          <path d="M6 6L12 18M18 6L12 18M6 6L18 6" />
        </svg>
      </div>
      <div>
        <h2 className="text-foreground text-xl font-medium mb-1">欢迎使用 NoteLink</h2>
        <p className="text-muted-foreground text-sm">从顶部「选择知识库」创建你的第一个知识库，开始上传资料</p>
      </div>
    </div>
  );
}
