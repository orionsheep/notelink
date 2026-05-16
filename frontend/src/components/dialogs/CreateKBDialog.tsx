import { useState } from 'react';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter,
} from '../ui/dialog';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { Label } from '../ui/label';
import { Textarea } from '../ui/textarea';
import { kbApi } from '../../api/notelink';
import { apiMessage } from '../../api/client';
import type { KnowledgeBase } from '../../types/api';

const COLORS = ['#6366f1', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4', '#ec4899', '#64748b'];

export function CreateKBDialog({
  open,
  onOpenChange,
  onCreate,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  onCreate: (kb: KnowledgeBase) => void;
}) {
  const [name, setName] = useState('');
  const [desc, setDesc] = useState('');
  const [tags, setTags] = useState('');
  const [color, setColor] = useState(COLORS[0]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const submit = async () => {
    if (!name.trim()) return;
    setLoading(true);
    setError('');
    try {
      const tagArr = tags.split(',').map((t) => t.trim()).filter(Boolean);
      const kb = await kbApi.create({ title: name.trim(), description: desc.trim() || undefined, tags: tagArr, color });
      onCreate(kb);
      onOpenChange(false);
      setName(''); setDesc(''); setTags(''); setColor(COLORS[0]);
    } catch (err) {
      setError(apiMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>创建知识库</DialogTitle>
          <DialogDescription>围绕一个主题创建集合，例如「考研专业课复习」「岗位入门资料」</DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <div className="space-y-1.5">
            <Label>名称 *</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} maxLength={60} placeholder="知识库名称 (1-60 字)" />
          </div>
          <div className="space-y-1.5">
            <Label>描述</Label>
            <Textarea value={desc} onChange={(e) => setDesc(e.target.value)} maxLength={300} rows={2} placeholder="0-300 字" />
          </div>
          <div className="space-y-1.5">
            <Label>标签</Label>
            <Input value={tags} onChange={(e) => setTags(e.target.value)} placeholder="逗号分隔，例如：学习, 考研" />
          </div>
          <div className="space-y-1.5">
            <Label>颜色</Label>
            <div className="flex items-center gap-2">
              {COLORS.map((c) => (
                <button
                  key={c}
                  onClick={() => setColor(c)}
                  className={`w-7 h-7 rounded-full transition-shadow ${color === c ? 'ring-2 ring-offset-2 ring-foreground' : ''}`}
                  style={{ background: c }}
                />
              ))}
            </div>
          </div>
          {error && <div className="text-rose-600 text-sm">{error}</div>}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>取消</Button>
          <Button onClick={submit} disabled={!name.trim() || loading}>
            {loading ? '创建中…' : '创建'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
