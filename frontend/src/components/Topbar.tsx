import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ChevronDown, Share2, LogOut, Plus, Check, Search, Settings, Focus, Loader2 } from 'lucide-react';
import { Button } from './ui/button';
import { Popover, PopoverContent, PopoverTrigger } from './ui/popover';
import { Input } from './ui/input';
import { ShareDialog } from './dialogs/ShareDialog';
import { CreateKBDialog } from './dialogs/CreateKBDialog';
import { KBSettingsDialog } from './dialogs/KBSettingsDialog';
import { kbApi, authApi } from '../api/notelink';
import type { KnowledgeBase, User } from '../types/api';

export function Topbar({
  kbId,
  user,
  onKbChange,
  onLogout,
  immersive,
  onToggleImmersive,
  onKbCreated,
  onKbUpdated,
  onKbDeleted,
}: {
  kbId: string | null;
  user: User;
  onKbChange: (id: string) => void;
  onLogout: () => void;
  immersive?: boolean;
  onToggleImmersive?: () => void;
  onKbCreated: (kb: KnowledgeBase) => void;
  onKbUpdated: (kb: KnowledgeBase) => void;
  onKbDeleted: () => void;
}) {
  const [shareOpen, setShareOpen] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [q, setQ] = useState('');

  const { data: kbs = [] } = useQuery({
    queryKey: ['kbs'],
    queryFn: kbApi.list,
    staleTime: 30000,
  });

  const kb = kbs.find((k) => k.id === kbId);

  const handleLogout = async () => {
    await authApi.logout();
    onLogout();
  };

  return (
    <>
      <header className="h-14 shrink-0 border-b border-border bg-card flex items-center justify-between px-2 md:px-5 gap-1">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 mr-1">
            <div className="w-7 h-7 rounded-md bg-gradient-to-br from-indigo-500 to-purple-500 flex items-center justify-center text-white">
              <svg viewBox="0 0 24 24" className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="6" cy="6" r="2.5" />
                <circle cx="18" cy="6" r="2.5" />
                <circle cx="12" cy="18" r="2.5" />
                <path d="M6 6L12 18M18 6L12 18M6 6L18 6" />
              </svg>
            </div>
            <span className="text-foreground font-medium">NoteLink</span>
          </div>

          <div className="w-px h-5 bg-border" />

          <Popover>
            <PopoverTrigger asChild>
              <button className="flex items-center gap-2 px-2.5 py-1.5 rounded-md hover:bg-accent transition-colors">
                {kb ? (
                  <>
                    <div className="w-4 h-4 rounded shrink-0" style={{ background: kb.color ?? '#6366f1' }} />
                    <span className="text-foreground text-sm max-w-[110px] md:max-w-[180px] truncate">{kb.title}</span>
                  </>
                ) : (
                  <span className="text-muted-foreground text-sm">选择知识库</span>
                )}
                <ChevronDown className="w-3.5 h-3.5 text-muted-foreground" />
              </button>
            </PopoverTrigger>
            <PopoverContent align="start" className="w-72 p-1">
              <div className="px-2 py-1.5">
                <div className="relative">
                  <Search className="w-3.5 h-3.5 absolute left-2 top-1/2 -translate-y-1/2 text-muted-foreground" />
                  <Input placeholder="搜索知识库…" value={q} onChange={(e) => setQ(e.target.value)} className="h-8 pl-7 text-sm" />
                </div>
              </div>
              <div className="max-h-64 overflow-auto">
                {kbs
                  .filter((k) => k.title.toLowerCase().includes(q.toLowerCase()))
                  .map((k) => (
                    <button
                      key={k.id}
                      onClick={() => onKbChange(k.id)}
                      className="w-full flex items-center gap-2 px-2 py-2 rounded-md hover:bg-accent text-left text-sm"
                    >
                      <div className="w-3.5 h-3.5 rounded shrink-0" style={{ background: k.color ?? '#6366f1' }} />
                      <div className="min-w-0 flex-1">
                        <div className="text-foreground truncate">{k.title}</div>
                        <div className="text-muted-foreground text-xs truncate">
                          {k.stats?.document_count ?? 0} 文档 · {k.stats?.concept_count ?? 0} 概念 · {k.stats?.relation_count ?? 0} 关系
                        </div>
                      </div>
                      {k.id === kbId && <Check className="w-3.5 h-3.5 text-indigo-600 shrink-0" />}
                    </button>
                  ))}
              </div>
              <div className="px-1 pt-1 border-t border-border">
                <button
                  onClick={() => setCreateOpen(true)}
                  className="w-full flex items-center gap-2 px-2 py-2 rounded-md hover:bg-accent text-sm text-foreground"
                >
                  <Plus className="w-3.5 h-3.5" />
                  新建知识库
                </button>
              </div>
            </PopoverContent>
          </Popover>

          {kb && (
            <div className="hidden md:flex items-center gap-2 ml-3 text-xs text-muted-foreground">
              <span>{kb.stats?.document_count ?? 0} 文档</span>
              <span>·</span>
              <span>{kb.stats?.chunk_count ?? 0} chunks</span>
              <span>·</span>
              <span>{kb.stats?.concept_count ?? 0} 概念</span>
              <span>·</span>
              <span>{kb.stats?.relation_count ?? 0} 关系</span>
            </div>
          )}
        </div>

        <div className="flex items-center gap-2">
          {onToggleImmersive && (
            <Button variant="ghost" size="icon" onClick={onToggleImmersive} title="沉浸式阅读">
              <Focus className="w-4 h-4" />
            </Button>
          )}
          {kb && (
            <Button variant="ghost" size="icon" onClick={() => setSettingsOpen(true)} title="知识库设置">
              <Settings className="w-4 h-4" />
            </Button>
          )}
          {kb && (
            <Button variant="outline" size="sm" onClick={() => setShareOpen(true)} className="px-2 md:px-3">
              <Share2 className="w-3.5 h-3.5 md:mr-1" />
              <span className="hidden md:inline">分享</span>
            </Button>
          )}
          <div className="w-px h-5 bg-border mx-1" />
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-full bg-gradient-to-br from-indigo-400 to-purple-500 flex items-center justify-center text-white text-xs font-medium">
              {user.name?.charAt(0) ?? user.username.charAt(0)}
            </div>
            <span className="text-sm text-foreground hidden md:inline">{user.name || user.username}</span>
          </div>
          <Button variant="ghost" size="icon" onClick={handleLogout} title="退出登录">
            <LogOut className="w-4 h-4" />
          </Button>
        </div>
      </header>

      {kbId && <ShareDialog open={shareOpen} onOpenChange={setShareOpen} kbId={kbId} />}
      <CreateKBDialog open={createOpen} onOpenChange={setCreateOpen} onCreate={onKbCreated} />
      {kb && (
        <KBSettingsDialog
          open={settingsOpen}
          onOpenChange={setSettingsOpen}
          kb={kb}
          onUpdate={onKbUpdated}
          onDelete={onKbDeleted}
        />
      )}
    </>
  );
}
