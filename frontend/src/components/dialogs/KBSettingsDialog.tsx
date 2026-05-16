import { useState } from 'react';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter,
} from '../ui/dialog';
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent,
  AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from '../ui/alert-dialog';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { Label } from '../ui/label';
import { Textarea } from '../ui/textarea';
import { Card } from '../ui/card';
import { Trash2, Database, FolderTree } from 'lucide-react';
import { kbApi } from '../../api/notelink';
import { apiMessage } from '../../api/client';
import type { KnowledgeBase } from '../../types/api';

const COLORS = ['#6366f1', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4', '#ec4899', '#64748b'];

export function KBSettingsDialog({
  open,
  onOpenChange,
  kb,
  onUpdate,
  onDelete,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  kb: KnowledgeBase;
  onUpdate: (kb: KnowledgeBase) => void;
  onDelete: () => void;
}) {
  const [name, setName] = useState(kb.title);
  const [desc, setDesc] = useState(kb.description ?? '');
  const [color, setColor] = useState(kb.color ?? COLORS[0]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const save = async () => {
    setLoading(true);
    setError('');
    try {
      const updated = await kbApi.update(kb.id, { title: name, description: desc, color });
      onUpdate(updated);
      onOpenChange(false);
    } catch (err) {
      setError(apiMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const remove = async () => {
    try {
      await kbApi.remove(kb.id);
      onDelete();
      onOpenChange(false);
    } catch (err) {
      setError(apiMessage(err));
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>知识库设置</DialogTitle>
          <DialogDescription>编辑名称、描述、颜色或删除知识库</DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <div className="space-y-1.5">
            <Label>名称</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} maxLength={60} />
          </div>
          <div className="space-y-1.5">
            <Label>描述</Label>
            <Textarea value={desc} onChange={(e) => setDesc(e.target.value)} maxLength={300} rows={2} />
          </div>
          <div className="space-y-1.5">
            <Label>颜色</Label>
            <div className="flex items-center gap-2">
              {COLORS.map((c) => (
                <button
                  key={c}
                  onClick={() => setColor(c)}
                  className={`w-7 h-7 rounded-full ${color === c ? 'ring-2 ring-offset-2 ring-foreground' : ''}`}
                  style={{ background: c }}
                />
              ))}
            </div>
          </div>

          <Card className="p-3 space-y-2 bg-muted/40">
            <div className="flex items-center gap-2 text-foreground text-sm">
              <FolderTree className="w-4 h-4" />
              数据目录
            </div>
            <code className="block text-xs text-muted-foreground bg-background border border-border rounded px-2 py-1.5">
              data/kbs/{kb.id}/
            </code>
            <div className="flex items-center gap-2 text-foreground text-sm pt-1">
              <Database className="w-4 h-4" />
              占用统计
            </div>
            <div className="text-xs text-muted-foreground">
              {kb.stats?.document_count ?? 0} 文档 · {kb.stats?.chunk_count ?? 0} chunks ·
              ~{((kb.stats?.chunk_count ?? 0) * 0.42).toFixed(1)} MB 文本 ·
              ~{((kb.stats?.chunk_count ?? 0) * 16).toFixed(0)} KB 向量
            </div>
          </Card>

          <Card className="p-3 border-rose-200 bg-rose-50/50">
            <div className="flex items-start gap-3">
              <div className="flex-1">
                <div className="text-rose-700 text-sm">危险操作</div>
                <div className="text-rose-600/80 text-xs mt-0.5">
                  删除知识库会同时清除所有文档、chunks、向量、概念、关系、Wiki 与问答记录
                </div>
              </div>
              <AlertDialog>
                <AlertDialogTrigger asChild>
                  <Button variant="destructive" size="sm">
                    <Trash2 className="w-3.5 h-3.5 mr-1" />
                    删除
                  </Button>
                </AlertDialogTrigger>
                <AlertDialogContent>
                  <AlertDialogHeader>
                    <AlertDialogTitle>确认删除「{kb.title}」？</AlertDialogTitle>
                    <AlertDialogDescription>
                      此操作不可撤销。所有文档、文本块、概念、关系、Wiki 页面与问答记录都将被永久删除。
                    </AlertDialogDescription>
                  </AlertDialogHeader>
                  <AlertDialogFooter>
                    <AlertDialogCancel>取消</AlertDialogCancel>
                    <AlertDialogAction className="bg-rose-600 hover:bg-rose-700" onClick={remove}>
                      永久删除
                    </AlertDialogAction>
                  </AlertDialogFooter>
                </AlertDialogContent>
              </AlertDialog>
            </div>
          </Card>

          {error && <div className="text-rose-600 text-sm">{error}</div>}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>取消</Button>
          <Button onClick={save} disabled={!name.trim() || loading}>
            {loading ? '保存中…' : '保存'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
