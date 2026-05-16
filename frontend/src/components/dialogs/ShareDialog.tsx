import { useState } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '../ui/dialog';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { Label } from '../ui/label';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { Switch } from '../ui/switch';
import { Copy, QrCode, Trash2, Eye, Clock, Lock, RotateCw } from 'lucide-react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { shareApi } from '../../api/notelink';
import { apiMessage } from '../../api/client';
import type { ShareLink } from '../../types/api';

const SCOPE_LABEL: Record<string, string> = {
  kb_overview: '知识库概览',
  wiki_graph: 'Wiki + 图谱',
  graph_only: '仅图谱',
};
const THEME_LABEL: Record<string, string> = {
  default: '默认', academic: '学术', dark: '深色', minimal: '简洁',
};

export function ShareDialog({
  open,
  onOpenChange,
  kbId,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  kbId: string;
}) {
  const [scope, setScope] = useState<ShareLink['share_scope']>('wiki_graph');
  const [theme, setTheme] = useState<ShareLink['theme']>('default');
  const [expiry, setExpiry] = useState<'forever' | '7d' | '30d'>('30d');
  const [usePwd, setUsePwd] = useState(false);
  const [pwd, setPwd] = useState('');
  const [showQR, setShowQR] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState('');
  const qc = useQueryClient();

  const { data: links = [] } = useQuery({
    queryKey: ['share', kbId],
    queryFn: () => shareApi.list(kbId),
    enabled: open,
  });

  const create = useMutation({
    mutationFn: () => {
      const expiresAt = expiry === 'forever' ? undefined
        : expiry === '7d' ? new Date(Date.now() + 7 * 86400000).toISOString()
        : new Date(Date.now() + 30 * 86400000).toISOString();
      return shareApi.create(kbId, {
        share_scope: scope,
        theme,
        expires_at: expiresAt,
        ...(usePwd && pwd ? { password: pwd } : {}),
      });
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['share', kbId] }); setError(''); },
    onError: (err) => setError(apiMessage(err)),
  });

  const latestLink = links[0];

  const copyUrl = () => {
    if (!latestLink) return;
    navigator.clipboard.writeText(latestLink.share_url);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>分享知识库</DialogTitle>
          <DialogDescription>
            生成只读分享链接，匿名访问者可查看 Wiki 与图谱，但不能上传、删除或提问
          </DialogDescription>
        </DialogHeader>

        <div className="grid grid-cols-2 gap-5">
          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label>分享范围</Label>
              <div className="space-y-1.5">
                {(['kb_overview', 'wiki_graph', 'graph_only'] as const).map((s) => (
                  <button
                    key={s}
                    onClick={() => setScope(s)}
                    className={`w-full text-left px-3 py-2 rounded-md border text-sm transition ${scope === s ? 'border-indigo-500 bg-indigo-50 text-indigo-700' : 'border-border hover:bg-accent/50'}`}
                  >
                    {SCOPE_LABEL[s]}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-1.5">
              <Label>分享主题</Label>
              <div className="grid grid-cols-4 gap-1.5">
                {(['default', 'academic', 'dark', 'minimal'] as const).map((t) => (
                  <button
                    key={t}
                    onClick={() => setTheme(t)}
                    className={`px-2 py-1.5 rounded-md border text-xs transition ${theme === t ? 'border-indigo-500 bg-indigo-50 text-indigo-700' : 'border-border hover:bg-accent/50'}`}
                  >
                    {THEME_LABEL[t]}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-1.5">
              <Label>有效期</Label>
              <div className="grid grid-cols-3 gap-1.5">
                {(['forever', '7d', '30d'] as const).map((e) => (
                  <button
                    key={e}
                    onClick={() => setExpiry(e)}
                    className={`px-2 py-1.5 rounded-md border text-xs transition ${expiry === e ? 'border-indigo-500 bg-indigo-50 text-indigo-700' : 'border-border hover:bg-accent/50'}`}
                  >
                    {e === 'forever' ? '永久' : e === '7d' ? '7 天' : '30 天'}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <Label className="flex items-center gap-1.5">
                  <Lock className="w-3.5 h-3.5" />访问密码
                </Label>
                <Switch checked={usePwd} onCheckedChange={setUsePwd} />
              </div>
              {usePwd && <Input placeholder="设置访问密码" value={pwd} onChange={(e) => setPwd(e.target.value)} />}
            </div>
          </div>

          <div>
            <Card className="p-4 h-full flex flex-col">
              <div className="text-foreground text-sm mb-2">分享 URL</div>
              <div className="flex items-center gap-1">
                <Input readOnly value={latestLink?.share_url ?? '—'} className="text-xs" />
                <Button size="icon" variant="outline" onClick={copyUrl} disabled={!latestLink}>
                  <Copy className="w-4 h-4" />
                </Button>
                <Button size="icon" variant="outline" onClick={() => setShowQR((v) => !v)} disabled={!latestLink}>
                  <QrCode className="w-4 h-4" />
                </Button>
              </div>
              {copied && <div className="text-emerald-600 text-xs mt-1">已复制</div>}

              {showQR && latestLink && (
                <div className="mt-3 flex justify-center">
                  <img src={latestLink.qr_code_url} alt="QR" className="w-36 h-36 rounded-md border border-border" />
                </div>
              )}

              <div className="mt-4 pt-3 border-t border-border space-y-2 text-sm">
                <Row icon={Eye} k="访问次数" v={String(latestLink?.view_count ?? 0)} />
                <Row icon={Clock} k="过期时间" v={latestLink?.expires_at ? new Date(latestLink.expires_at).toLocaleDateString() : '永久'} />
                <Row icon={Lock} k="密码保护" v={latestLink?.has_password ? '已启用' : '未启用'} />
              </div>

              <div className="mt-auto pt-3">
                {error && <div className="text-rose-600 text-xs mb-2">{error}</div>}
                <Button className="w-full" onClick={() => create.mutate()} disabled={create.isPending}>
                  {create.isPending ? '生成中…' : '生成分享链接'}
                </Button>
              </div>
            </Card>
          </div>
        </div>

        {links.length > 0 && (
          <div className="border-t border-border pt-4">
            <div className="text-foreground text-sm mb-2">已有分享链接</div>
            <div className="space-y-2">
              {links.map((sl) => (
                <Card key={sl.id} className="p-3 flex items-center gap-3 text-sm">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <Badge variant="outline">{SCOPE_LABEL[sl.share_scope]}</Badge>
                      <Badge variant="outline">{THEME_LABEL[sl.theme]}</Badge>
                      {sl.has_password && <Badge variant="outline"><Lock className="w-3 h-3 mr-0.5" />密码</Badge>}
                    </div>
                    <div className="text-muted-foreground text-xs truncate">{sl.share_url}</div>
                  </div>
                  <div className="text-xs text-muted-foreground text-right shrink-0">
                    <div>访问 {sl.view_count} 次</div>
                    <div>{sl.expires_at ? `到期 ${new Date(sl.expires_at).toLocaleDateString()}` : '永久'}</div>
                  </div>
                  <Button size="icon" variant="ghost">
                    <RotateCw className="w-4 h-4" />
                  </Button>
                </Card>
              ))}
            </div>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

function Row({ icon: Icon, k, v }: { icon: any; k: string; v: string }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-muted-foreground flex items-center gap-1.5">
        <Icon className="w-3.5 h-3.5" />{k}
      </span>
      <span className="text-foreground">{v}</span>
    </div>
  );
}
