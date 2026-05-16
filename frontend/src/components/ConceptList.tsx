import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Input } from './ui/input';
import { Badge } from './ui/badge';
import { Search, Hash, Loader2 } from 'lucide-react';
import { graphApi } from '../api/notelink';
import type { GraphNode } from '../types/api';

const TYPE_COLOR: Record<string, string> = {
  method: '#818cf8', topic: '#34d399', term: '#fbbf24',
  tool: '#f87171', theory: '#c084fc', entity: '#60a5fa',
};
const DEFAULT_COLOR = '#94a3b8';

function Chip({ active, onClick, color, children }: { active: boolean; onClick: () => void; color?: string; children: any }) {
  return (
    <button onClick={onClick} className={`px-2 py-0.5 rounded text-xs flex items-center gap-1 ${active ? 'bg-foreground text-background' : 'bg-accent/50 hover:bg-accent text-foreground'}`}>
      {color && <span className="w-2 h-2 rounded-full" style={{ background: color }} />}
      {children}
    </button>
  );
}

function Bar({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <div className="flex justify-between text-xs text-muted-foreground mb-0.5">
        <span>{label}</span>
        <span>{(value * 100).toFixed(0)}%</span>
      </div>
      <div className="h-1.5 bg-accent rounded">
        <div className="h-full bg-indigo-500 rounded" style={{ width: `${Math.min(100, value * 100)}%` }} />
      </div>
    </div>
  );
}

export function ConceptList({ kbId }: { kbId: string }) {
  const [q, setQ] = useState('');
  const [type, setType] = useState<string | null>(null);
  const [sort, setSort] = useState<'weight' | 'freq' | 'degree'>('weight');
  const [selected, setSelected] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['graph', kbId],
    queryFn: () => graphApi.get(kbId),
    staleTime: 30000,
  });

  const concepts: GraphNode[] = data?.nodes ?? [];

  const types = Array.from(new Set(concepts.map((c) => c.type)));

  let list = concepts.filter((c) =>
    (!type || c.type === type) &&
    c.label.toLowerCase().includes(q.toLowerCase())
  );
  list = [...list].sort((a, b) =>
    sort === 'weight' ? b.weight - a.weight :
    sort === 'freq' ? b.frequency - a.frequency :
    b.degree - a.degree
  );

  const cur = concepts.find((c) => c.id === selected) ?? list[0] ?? null;

  if (isLoading) {
    return <div className="flex h-full items-center justify-center"><Loader2 className="w-6 h-6 animate-spin text-muted-foreground" /></div>;
  }

  return (
    <div className="flex h-full">
      <div className="w-56 shrink-0 border-r border-border flex flex-col">
        <div className="p-2 border-b border-border space-y-1.5">
          <div className="relative">
            <Search className="w-3.5 h-3.5 absolute left-2 top-1/2 -translate-y-1/2 text-muted-foreground" />
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="搜索概念…" className="h-7 text-xs pl-7" />
          </div>
          <div className="flex flex-wrap gap-1">
            <Chip active={!type} onClick={() => setType(null)}>全部</Chip>
            {types.map((t) => (
              <Chip key={t} active={type === t} onClick={() => setType(t)} color={TYPE_COLOR[t] ?? DEFAULT_COLOR}>{t}</Chip>
            ))}
          </div>
          <div className="flex items-center gap-1 text-xs">
            <span className="text-muted-foreground">排序</span>
            <Chip active={sort === 'weight'} onClick={() => setSort('weight')}>权重</Chip>
            <Chip active={sort === 'freq'} onClick={() => setSort('freq')}>频次</Chip>
            <Chip active={sort === 'degree'} onClick={() => setSort('degree')}>度</Chip>
          </div>
        </div>
        <div className="flex-1 overflow-auto p-1">
          {list.map((c) => (
            <button
              key={c.id}
              onClick={() => setSelected(c.id)}
              className={`w-full text-left px-2 py-1.5 rounded-md text-xs mb-0.5 flex items-center gap-2 ${(selected ?? cur?.id) === c.id ? 'bg-accent' : 'hover:bg-accent/50'}`}
            >
              <span className="w-2 h-2 rounded-full shrink-0" style={{ background: TYPE_COLOR[c.type] ?? DEFAULT_COLOR }} />
              <span className="text-foreground truncate flex-1">{c.label}</span>
              <span className="text-muted-foreground">×{c.frequency}</span>
            </button>
          ))}
          {list.length === 0 && <div className="text-center text-muted-foreground text-xs py-8">无匹配概念</div>}
        </div>
      </div>

      <div className="flex-1 overflow-auto p-5">
        {cur ? (
          <div>
            <div className="text-muted-foreground text-xs mb-1">概念详情</div>
            <h2 className="text-foreground text-lg font-medium mb-3">{cur.label}</h2>
            <div className="flex flex-wrap items-center gap-2 mb-4">
              <Badge style={{ backgroundColor: TYPE_COLOR[cur.type] ?? DEFAULT_COLOR, color: 'white' }}>{cur.type}</Badge>
              <Badge variant="outline">频次 {cur.frequency}</Badge>
              <Badge variant="outline">度数 {cur.degree}</Badge>
              <Badge variant="outline">权重 {cur.weight.toFixed(2)}</Badge>
            </div>
            {cur.summary && <div className="text-foreground mb-4 leading-relaxed">{cur.summary}</div>}

            <div className="text-foreground text-sm mb-1.5">权重组成</div>
            <div className="rounded-md border border-border p-3 space-y-1.5 text-sm">
              <Bar label={`频次 (${cur.frequency})`} value={cur.frequency / Math.max(30, cur.frequency)} />
              <Bar label={`度数 (${cur.degree})`} value={cur.degree / Math.max(8, cur.degree)} />
              <Bar label="综合权重" value={cur.weight} />
              <div className="pt-2 border-t border-border text-xs text-muted-foreground">
                weight = 综合频次 · 度数 · 标题加权
              </div>
            </div>
          </div>
        ) : (
          <div className="text-center text-muted-foreground text-sm py-12">选择左侧概念</div>
        )}
      </div>
    </div>
  );
}
