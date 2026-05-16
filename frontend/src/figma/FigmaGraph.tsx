import { useMemo, useState, useRef, useEffect, useCallback } from "react";
import { motion } from "motion/react";
import { Badge } from "./ui/badge";
import { Card } from "./ui/card";
import { Input } from "./ui/input";
import { Slider } from "./ui/slider";
import { Switch } from "./ui/switch";
import { Button } from "./ui/button";
import type { GraphPayload } from "../types/api";
import {
  Search, Filter, ZoomIn, ZoomOut, Maximize2, RotateCw,
  Globe, Target, ExternalLink, FileText, Expand, X,
} from "lucide-react";

const typeColor: Record<string, string> = {
  method: "#818cf8",
  topic: "#34d399",
  term: "#fbbf24",
  tool: "#f87171",
  theory: "#c084fc",
  concept: "#34d399",
  source: "#38bdf8",
  metric: "#fbbf24",
  entity: "#c084fc",
};

type GraphNode = {
  id: string;
  label: string;
  type: string;
  summary?: string;
  frequency?: number;
  degree?: number;
  weight: number;
  x: number;
  y: number;
};

type GraphEdge = {
  id?: string;
  source: string;
  target: string;
  type: string;
  label?: string;
  confidence?: number;
  weight?: number;
};

const edgeTypeLabel: Record<string, string> = {
  prerequisite: "前置",
  applies_to: "应用",
  contains: "包含",
  related_to: "相关",
  defines: "定义",
  contrasts: "对比",
  related: "相关",
  wiki_link: "互链",
};

const edgeTypeColor: Record<string, string> = {
  prerequisite: "#818cf8",
  applies_to: "#34d399",
  contains: "#fbbf24",
  related_to: "#94a3b8",
  defines: "#f472b6",
  contrasts: "#f87171",
  related: "#94a3b8",
  wiki_link: "#38bdf8",
};

// 单一弹簧：略欠阻尼 → 释放后产生 1 次轻微过冲，再快速静止
const REBOUND_SPRING = { type: "spring" as const, stiffness: 220, damping: 18, mass: 1 };
// 被拖节点：无弹簧，与光标 1:1 同步
const INSTANT = { type: false as const };
// 相机自动框定的过渡（更柔和）
const CAMERA_SPRING = { type: "spring" as const, stiffness: 140, damping: 24, mass: 1 };
// 位移衰减：被拖节点 1.0 → 一度邻居 0.3 → 二度邻居 0.08 → 其他 0
const FALLOFF_1HOP = 0.3;
const FALLOFF_2HOP = 0.08;

// viewBox 尺寸（与下方 SVG 的 viewBox 保持一致）
const VB_W = 840;
const VB_H = 560;

function normalizeGraphPayload(data?: GraphPayload): { nodes: GraphNode[]; edges: GraphEdge[] } {
  const sourceNodes = data?.nodes ?? [];
  if (!sourceNodes.length) return { nodes: [], edges: [] };

  const raw = sourceNodes.map((node, index) => {
    const angle = (Math.PI * 2 * index) / sourceNodes.length;
    return {
      id: node.id,
      label: node.label,
      type: node.type || "concept",
      summary: node.summary,
      frequency: node.frequency,
      degree: node.degree,
      weight: Math.max(0.15, Math.min(1, node.weight || 0.4)),
      x: Number.isFinite(node.x) ? node.x : Math.cos(angle) * 220,
      y: Number.isFinite(node.y) ? node.y : Math.sin(angle) * 160,
    };
  });

  const xs = raw.map((node) => node.x);
  const ys = raw.map((node) => node.y);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  const rangeX = Math.max(1, maxX - minX);
  const rangeY = Math.max(1, maxY - minY);
  const marginX = 90;
  const marginY = 70;

  const nodes = raw.map((node) => ({
    ...node,
    x: marginX + ((node.x - minX) / rangeX) * (VB_W - marginX * 2),
    y: marginY + ((node.y - minY) / rangeY) * (VB_H - marginY * 2),
  }));

  const edges = (data?.edges ?? []).map((edge) => ({
    id: edge.id,
    source: edge.source,
    target: edge.target,
    type: edge.type || "related_to",
    label: edge.label,
    confidence: edge.confidence,
    weight: edge.weight,
  }));

  return { nodes, edges };
}

function colorForType(type: string) {
  return typeColor[type] ?? "#94a3b8";
}

function colorForEdge(type: string) {
  return edgeTypeColor[type] ?? "#94a3b8";
}

function labelForEdge(edge: GraphEdge) {
  return edge.label || edgeTypeLabel[edge.type] || edge.type || "相关";
}

export function FigmaGraph({ data, compact = false, onExpand, onClose }: { data?: GraphPayload; compact?: boolean; onExpand?: () => void; onClose?: () => void } = {}) {
  const normalized = useMemo(() => normalizeGraphPayload(data), [data]);
  const graphEdges = normalized.edges;
  const [selected, setSelected] = useState<string | null>(null);
  const [transform, setTransform] = useState({ x: 0, y: 0, k: 1 });
  const [mode, setMode] = useState<"global" | "local">("global");
  const [query, setQuery] = useState("");
  const [graphNodes, setGraphNodes] = useState<GraphNode[]>([]);
  const [enabledTypes, setEnabledTypes] = useState<Record<string, boolean>>({
    method: true, topic: true, term: true, tool: true, theory: true,
  });
  const [enabledEdges, setEnabledEdges] = useState<Record<string, boolean>>({
    prerequisite: true, applies_to: true, contains: true, related_to: true, defines: true, contrasts: true,
  });
  const [minConfidence, setMinConfidence] = useState([0.45]);
  const [minDegree, setMinDegree] = useState([0]);
  const [hideIsolated, setHideIsolated] = useState(false);
  const [labelDensity, setLabelDensity] = useState([0.6]);
  const [edgeOpacity, setEdgeOpacity] = useState([0.5]);
  const [showFilters, setShowFilters] = useState(!compact);
  const canvasRef = useRef<HTMLDivElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  
  const [draggedNodeId, setDraggedNodeId] = useState<string | null>(null);
  // 拖拽期间的位移叠加层（不写入真实坐标，释放时一次性提交）
  const [dragOffset, setDragOffset] = useState<{ id: string; dx: number; dy: number } | null>(null);

  useEffect(() => {
    setGraphNodes(normalized.nodes);
    setSelected((current) => {
      if (current && normalized.nodes.some((node) => node.id === current)) return current;
      return normalized.nodes[0]?.id ?? null;
    });
  }, [normalized]);

  // 预计算邻接表（一度 / 二度邻居）
  const adjacency = useMemo(() => {
    const oneHop: Record<string, Set<string>> = {};
    graphNodes.forEach(n => { oneHop[n.id] = new Set(); });
    graphEdges.forEach(e => {
      oneHop[e.source]?.add(e.target);
      oneHop[e.target]?.add(e.source);
    });
    const twoHop: Record<string, Set<string>> = {};
    Object.keys(oneHop).forEach(id => {
      const two = new Set<string>();
      oneHop[id].forEach(nb => {
        oneHop[nb]?.forEach(nb2 => {
          if (nb2 !== id && !oneHop[id].has(nb2)) two.add(nb2);
        });
      });
      twoHop[id] = two;
    });
    return { oneHop, twoHop };
  }, [graphNodes, graphEdges]);

  // 渲染用显示位置 = 静止位置 + 衰减后的拖拽偏移
  const displayPos = useMemo(() => {
    const map: Record<string, { x: number; y: number }> = {};
    graphNodes.forEach(n => { map[n.id] = { x: n.x, y: n.y }; });
    if (dragOffset) {
      const { id, dx, dy } = dragOffset;
      const oneHop = adjacency.oneHop[id] ?? new Set();
      const twoHop = adjacency.twoHop[id] ?? new Set();
      graphNodes.forEach(n => {
        if (n.id === id) { map[n.id] = { x: n.x + dx, y: n.y + dy }; }
        else if (oneHop.has(n.id)) { map[n.id] = { x: n.x + dx * FALLOFF_1HOP, y: n.y + dy * FALLOFF_1HOP }; }
        else if (twoHop.has(n.id)) { map[n.id] = { x: n.x + dx * FALLOFF_2HOP, y: n.y + dy * FALLOFF_2HOP }; }
      });
    }
    return map;
  }, [graphNodes, dragOffset, adjacency]);

  // 控制 transform 动画风格：wheel/pan 用 instant，自动框定用 spring
  const transformAnimRef = useRef<"instant" | "spring">("instant");

  const dragRef = useRef({
    type: 'idle' as 'idle' | 'pan' | 'node',
    id: null as string | null,
    startX: 0, startY: 0,
    initX: 0, initY: 0,
    moved: false,
    pointerId: null as number | null
  });
  const lastClickTimeRef = useRef(0);
  const lastClickNodeRef = useRef<string | null>(null);

  const zoomTo = useCallback((targetK: number, clientX?: number, clientY?: number) => {
    transformAnimRef.current = "instant";
    setTransform(t => {
      const svg = svgRef.current;
      if (!svg) return t;
      const rect = svg.getBoundingClientRect();
      const px = clientX !== undefined ? clientX - rect.left : rect.width / 2;
      const py = clientY !== undefined ? clientY - rect.top : rect.height / 2;

      const newK = Math.max(0.1, Math.min(8, targetK));
      const svgX = (px - t.x) / t.k;
      const svgY = (py - t.y) / t.k;

      return { x: px - svgX * newK, y: py - svgY * newK, k: newK };
    });
  }, []);

  // 缩放处理
  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return;

    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const scaleAdjust = Math.exp(-e.deltaY * 0.005);
      zoomTo(transform.k * scaleAdjust, e.clientX, e.clientY);
    };

    svg.addEventListener('wheel', onWheel, { passive: false });
    return () => svg.removeEventListener('wheel', onWheel);
  }, [zoomTo, transform.k]);

  // 统一的指针事件处理
  const handlePointerDown = useCallback((e: React.PointerEvent) => {
    if (e.button !== 0) return;
    const svg = svgRef.current;
    if (svg) {
      svg.setPointerCapture(e.pointerId);
      svg.style.cursor = 'grabbing';
    }
    dragRef.current = {
      type: 'pan', id: null,
      startX: e.clientX, startY: e.clientY,
      initX: transform.x, initY: transform.y,
      moved: false, pointerId: e.pointerId
    };
  }, [transform]);

  const handlePointerMove = useCallback((e: React.PointerEvent) => {
    const drag = dragRef.current;
    if (drag.type === 'idle') return;

    const dx = e.clientX - drag.startX;
    const dy = e.clientY - drag.startY;

    if (!drag.moved && (Math.abs(dx) > 3 || Math.abs(dy) > 3)) {
      drag.moved = true;
    }

    if (drag.type === 'pan') {
      transformAnimRef.current = "instant";
      setTransform(t => ({ ...t, x: drag.initX + dx, y: drag.initY + dy }));
    } else if (drag.type === 'node' && drag.id) {
      const svgDx = dx / transform.k;
      const svgDy = dy / transform.k;
      // 只更新位移层，不改写真实坐标 → 释放时邻居可弹回原位
      setDragOffset({ id: drag.id, dx: svgDx, dy: svgDy });
    }
  }, [transform.k]);

  const handlePointerUp = useCallback((e: React.PointerEvent) => {
    const drag = dragRef.current;
    const svg = svgRef.current;
    if (svg && drag.pointerId) {
      try { svg.releasePointerCapture(drag.pointerId); } catch(err) {}
      svg.style.cursor = 'default';
    }

    if (!drag.moved) {
      if (drag.type === 'pan') {
        setSelected(null);
      } else if (drag.type === 'node' && drag.id) {
        const now = Date.now();
        if (now - lastClickTimeRef.current < 300 && lastClickNodeRef.current === drag.id) {
          setMode("local");
          setSelected(drag.id);
          lastClickTimeRef.current = 0;
        } else {
          setSelected(drag.id);
          lastClickTimeRef.current = now;
          lastClickNodeRef.current = drag.id;
        }
      }
    } else if (drag.type === 'node' && drag.id && dragOffset && dragOffset.id === drag.id) {
      // 提交被拖节点的新静止位置；邻居的偏移被清除 → spring 自然回弹振荡
      const { id, dx: odx, dy: ody } = dragOffset;
      setGraphNodes(nodes => nodes.map(n => n.id === id ? { ...n, x: n.x + odx, y: n.y + ody } : n));
    }
    setDragOffset(null);

    dragRef.current = { type: 'idle', id: null, startX: 0, startY: 0, initX: 0, initY: 0, moved: false, pointerId: null };
    setDraggedNodeId(null);
  }, [dragOffset]);

  const handleNodePointerDown = useCallback((e: React.PointerEvent, node: GraphNode) => {
    if (e.button !== 0) return;
    e.stopPropagation();
    const svg = svgRef.current;
    if (svg) svg.setPointerCapture(e.pointerId);
    dragRef.current = {
      type: 'node', id: node.id,
      startX: e.clientX, startY: e.clientY,
      initX: node.x, initY: node.y,
      moved: false, pointerId: e.pointerId
    };
    setDraggedNodeId(node.id);
  }, []);

  const visibleNodes = useMemo(() => {
    let nodes = graphNodes.filter((n) => enabledTypes[n.type] ?? true);
    if (mode === "local" && selected) {
      const oneHop = new Set<string>([selected]);
      graphEdges.forEach((e) => {
        if (e.source === selected) oneHop.add(e.target);
        if (e.target === selected) oneHop.add(e.source);
      });
      nodes = nodes.filter((n) => oneHop.has(n.id));
    }
    if (hideIsolated) {
      const connected = new Set<string>();
      graphEdges.forEach((e) => { connected.add(e.source); connected.add(e.target); });
      nodes = nodes.filter((n) => connected.has(n.id));
    }
    nodes = nodes.filter((n) => {
      const deg = graphEdges.filter((e) => e.source === n.id || e.target === n.id).length;
      return deg >= minDegree[0];
    });
    return nodes;
  }, [enabledTypes, mode, selected, hideIsolated, minDegree, graphNodes]);

  const visibleNodeIds = new Set(visibleNodes.map((n) => n.id));
  const visibleEdges = graphEdges.filter(
    (e) => (enabledEdges[e.type] ?? true) && visibleNodeIds.has(e.source) && visibleNodeIds.has(e.target)
  );

  const selectedNode = graphNodes.find((n) => n.id === selected);
  const neighborEdges = graphEdges.filter((e) => e.source === selected || e.target === selected);
  const queryMatch = query
    ? new Set(graphNodes.filter((n) => n.label.toLowerCase().includes(query.toLowerCase())).map((n) => n.id))
    : null;

  // 自动框定：选中节点变化时，把它和一度邻居整体框入视野
  useEffect(() => {
    if (!selected) return;
    const sel = graphNodes.find(n => n.id === selected);
    if (!sel) return;
    const related = [sel, ...graphNodes.filter(n => adjacency.oneHop[selected]?.has(n.id))];
    if (related.length === 0) return;

    // 估算每个节点的占地（含标签宽度），用 svg 坐标
    const boxes = related.map(n => {
      const r = 8 + n.weight * 18;
      const labelW = Math.max(40, n.label.length * 12 + 16);
      const halfW = Math.max(r, labelW / 2);
      return {
        minX: n.x - halfW, maxX: n.x + halfW,
        minY: n.y - r,     maxY: n.y + r + 30, // 标签在节点下方
      };
    });
    const minX = Math.min(...boxes.map(b => b.minX));
    const maxX = Math.max(...boxes.map(b => b.maxX));
    const minY = Math.min(...boxes.map(b => b.minY));
    const maxY = Math.max(...boxes.map(b => b.maxY));

    const bw = Math.max(1, maxX - minX);
    const bh = Math.max(1, maxY - minY);
    const margin = 60;
    // 0.6 下限避免框得太散；2.2 上限避免单节点占满全屏
    const k = Math.max(0.6, Math.min(2.2, Math.min((VB_W - 2 * margin) / bw, (VB_H - 2 * margin) / bh)));
    const cx = (minX + maxX) / 2;
    const cy = (minY + maxY) / 2;
    const tx = VB_W / 2 - cx * k;
    const ty = VB_H / 2 - cy * k;

    transformAnimRef.current = "spring";
    setTransform({ x: tx, y: ty, k });
    // 仅在 selected 变化时触发；不监听 transform 自身防回环
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected, mode]);

  // 标签碰撞剔除：按优先级从高到低放置，重叠的低优先级标签隐藏
  const labelVisibleMap = useMemo(() => {
    const placed: Array<{ x1: number; y1: number; x2: number; y2: number }> = [];
    const result: Record<string, boolean> = {};
    const priority = (n: GraphNode) => {
      if (n.id === selected) return 1000;
      if (selected && adjacency.oneHop[selected]?.has(n.id)) return 800;
      if (queryMatch?.has(n.id)) return 600;
      return n.weight * 100;
    };
    const sorted = [...visibleNodes].sort((a, b) => priority(b) - priority(a));
    for (const n of sorted) {
      const eligible =
        n.id === selected ||
        (!!selected && adjacency.oneHop[selected]?.has(n.id)) ||
        (queryMatch?.has(n.id) ?? false) ||
        n.weight >= 1 - labelDensity[0];
      if (!eligible) { result[n.id] = false; continue; }

      const r = 8 + n.weight * 18;
      const pos = displayPos[n.id] ?? { x: n.x, y: n.y };
      const w = Math.max(40, n.label.length * 12 + 16);
      const h = 22;
      const pad = 4;
      const box = {
        x1: pos.x - w / 2 - pad,
        y1: pos.y + r + 6 - pad,
        x2: pos.x + w / 2 + pad,
        y2: pos.y + r + 6 + h + pad,
      };
      const overlap = placed.some(p =>
        !(box.x2 < p.x1 || box.x1 > p.x2 || box.y2 < p.y1 || box.y1 > p.y2)
      );
      if (!overlap) { placed.push(box); result[n.id] = true; }
      else { result[n.id] = false; }
    }
    return result;
  }, [visibleNodes, selected, queryMatch, labelDensity, displayPos, adjacency]);



  return (
    <div className="flex h-full">
      {/* Canvas */}
      <div ref={canvasRef} className="flex-1 relative overflow-hidden" style={{ background: "#050505" }}>
        {/* top toolbar */}
        <div className="absolute top-3 left-3 right-3 z-10 flex items-center gap-2">
          {!compact && (
            <div className="flex items-center bg-slate-800/80 backdrop-blur rounded-md border border-slate-700 p-0.5">
              <button
                onClick={() => setMode("global")}
                className={`px-2.5 py-1 rounded text-xs flex items-center gap-1 ${
                  mode === "global" ? "bg-indigo-500 text-white" : "text-slate-300"
                }`}
              >
                <Globe className="w-3 h-3" />
                全局
              </button>
              <button
                onClick={() => setMode("local")}
                className={`px-2.5 py-1 rounded text-xs flex items-center gap-1 ${
                  mode === "local" ? "bg-indigo-500 text-white" : "text-slate-300"
                }`}
              >
                <Target className="w-3 h-3" />
                局部
              </button>
            </div>
          )}

          {!compact && (
            <div className="relative flex-1 max-w-xs">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <Input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="搜索概念…"
                className="pl-7 h-8 text-xs bg-slate-800/80 border-slate-700 text-slate-100 placeholder:text-slate-500"
              />
            </div>
          )}

          {!compact && (
            <button
              onClick={() => setShowFilters((v) => !v)}
              className={`px-2 py-1 rounded text-xs flex items-center gap-1 border ${
                showFilters
                  ? "bg-indigo-500/20 border-indigo-500 text-indigo-200"
                  : "bg-slate-800/80 border-slate-700 text-slate-300"
              }`}
            >
              <Filter className="w-3 h-3" />
              筛选
            </button>
          )}

          {compact && onExpand && (
            <button
              onClick={onExpand}
              className="ml-auto px-2 py-1 rounded text-xs flex items-center gap-1 bg-slate-800/80 backdrop-blur border border-slate-700 text-slate-200 hover:bg-slate-700"
            >
              <Expand className="w-3 h-3" />
              全屏
            </button>
          )}

          {onClose && (
            <button
              onClick={onClose}
              className="ml-auto px-2 py-1 rounded text-xs flex items-center gap-1 bg-slate-800/80 backdrop-blur border border-slate-700 text-slate-200 hover:bg-slate-700"
            >
              <X className="w-3 h-3" />
              退出全屏
            </button>
          )}
        </div>

        {/* zoom buttons */}
        <div className="absolute bottom-3 right-3 z-10 flex flex-col gap-1">
          <ToolBtn onClick={() => zoomTo(transform.k * 1.3)}><ZoomIn className="w-3.5 h-3.5" /></ToolBtn>
          <ToolBtn onClick={() => zoomTo(transform.k / 1.3)}><ZoomOut className="w-3.5 h-3.5" /></ToolBtn>
          <ToolBtn onClick={() => setTransform({ x: 0, y: 0, k: 1 })}><Maximize2 className="w-3.5 h-3.5" /></ToolBtn>
          <ToolBtn onClick={() => setTransform({ x: 0, y: 0, k: 1 })}><RotateCw className="w-3.5 h-3.5" /></ToolBtn>
        </div>

        {/* footer status */}
        <div className="absolute bottom-3 left-3 z-10 text-xs text-slate-400 bg-slate-900/60 backdrop-blur px-2.5 py-1 rounded-md border border-slate-800">
          {visibleNodes.length} 节点 · {visibleEdges.length} 边 · ForceAtlas2 · {mode === "global" ? "全局" : "局部"}
        </div>

        {/* SVG canvas */}
        <svg
          ref={svgRef}
          viewBox="0 0 840 560"
          className="w-full h-full"
          style={{ cursor: 'grab', touchAction: 'none' }}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerUp}
        >
          <defs>
            {/* 宇宙星空背景点阵 */}
            <pattern id="dots" x="0" y="0" width="60" height="60" patternUnits="userSpaceOnUse">
              <circle cx="3" cy="3" r="1" fill="rgba(255,255,255,0.15)" />
              <circle cx="30" cy="30" r="1.5" fill="rgba(255,255,255,0.08)" />
              <circle cx="45" cy="15" r="0.8" fill="rgba(255,255,255,0.12)" />
            </pattern>

            {/* 节点光晕效果 - 更强烈 */}
            <radialGradient id="nodeGlow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="white" stopOpacity="0.8" />
              <stop offset="50%" stopColor="white" stopOpacity="0.3" />
              <stop offset="100%" stopColor="white" stopOpacity="0" />
            </radialGradient>

            {/* 不同类型节点的彩色光晕 */}
            {Object.entries(typeColor).map(([type, color]) => (
              <radialGradient key={`glow-${type}`} id={`glow-${type}`} cx="50%" cy="50%" r="50%">
                <stop offset="0%" stopColor={color} stopOpacity="0.5" />
                <stop offset="30%" stopColor={color} stopOpacity="0.2" />
                <stop offset="100%" stopColor={color} stopOpacity="0" />
              </radialGradient>
            ))}

            {/* 发光滤镜 */}
            <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
              <feGaussianBlur stdDeviation="3" result="coloredBlur"/>
              <feMerge>
                <feMergeNode in="coloredBlur"/>
                <feMergeNode in="SourceGraphic"/>
              </feMerge>
            </filter>

            {/* 强烈发光滤镜 */}
            <filter id="strongGlow" x="-100%" y="-100%" width="300%" height="300%">
              <feGaussianBlur stdDeviation="5" result="blur1"/>
              <feGaussianBlur stdDeviation="10" result="blur2"/>
              <feMerge>
                <feMergeNode in="blur2"/>
                <feMergeNode in="blur1"/>
                <feMergeNode in="SourceGraphic"/>
              </feMerge>
            </filter>

            {/* 连线渐变定义 */}
            {Object.entries(edgeTypeColor).map(([type, color]) => (
              <linearGradient key={`edge-${type}`} id={`edge-gradient-${type}`} gradientUnits="userSpaceOnUse">
                <stop offset="0%" stopColor={color} stopOpacity="0.3" />
                <stop offset="50%" stopColor={color} stopOpacity="0.8" />
                <stop offset="100%" stopColor={color} stopOpacity="0.3" />
              </linearGradient>
            ))}
          </defs>
          <motion.g
            animate={{ x: transform.x, y: transform.y, scale: transform.k }}
            transition={transformAnimRef.current === "spring" ? CAMERA_SPRING : INSTANT}
            style={{ originX: 0, originY: 0 }}
          >
            {/* 宇宙背景点阵 */}
            <rect x="-5000" y="-5000" width="10000" height="10000" fill="url(#dots)" />
            {visibleEdges.map((e, i) => {
              const s = graphNodes.find((n) => n.id === e.source)!;
              const t = graphNodes.find((n) => n.id === e.target)!;
              const sp = displayPos[s.id] ?? { x: s.x, y: s.y };
              const tp = displayPos[t.id] ?? { x: t.x, y: t.y };
              const isActive = selected && (e.source === selected || e.target === selected);
              const baseOpacity = edgeOpacity[0] * 0.4;

              const sDragged = draggedNodeId === s.id;
              const tDragged = draggedNodeId === t.id;
              // 被拖端点 1:1 跟手；非拖端点用弹簧回弹
              const lineTransition = {
                x1: sDragged ? INSTANT : REBOUND_SPRING,
                y1: sDragged ? INSTANT : REBOUND_SPRING,
                x2: tDragged ? INSTANT : REBOUND_SPRING,
                y2: tDragged ? INSTANT : REBOUND_SPRING,
              };
              const textTransition = (sDragged || tDragged) ? INSTANT : REBOUND_SPRING;

              return (
                <g key={i}>
                  {/* 外层光晕线 */}
                  {isActive && (
                    <motion.line
                      animate={{ x1: sp.x, y1: sp.y, x2: tp.x, y2: tp.y }}
                      transition={lineTransition}
                      stroke={colorForEdge(e.type)}
                      strokeOpacity={0.3}
                      strokeWidth={6}
                      filter="url(#glow)"
                    />
                  )}
                  {/* 主线条 - 使用渐变 */}
                  <motion.line
                    animate={{ x1: sp.x, y1: sp.y, x2: tp.x, y2: tp.y }}
                    transition={lineTransition}
                    stroke={isActive ? `url(#edge-gradient-${e.type})` : colorForEdge(e.type)}
                    strokeOpacity={isActive ? 1 : baseOpacity}
                    strokeWidth={isActive ? 2 : 0.8}
                    filter={isActive ? "url(#glow)" : undefined}
                  />
                  {isActive && (
                    <motion.text
                      animate={{ x: (sp.x + tp.x) / 2, y: (sp.y + tp.y) / 2 - 4 }}
                      transition={textTransition}
                      fontSize={10} fill={colorForEdge(e.type)} textAnchor="middle"
                      filter="url(#glow)"
                    >
                      {labelForEdge(e)}
                    </motion.text>
                  )}
                </g>
              );
            })}
            {visibleNodes.map((n) => {
              const r = 8 + n.weight * 18;
              const isSel = n.id === selected;
              const isNeighbor = selected && graphEdges.some(
                (e) => (e.source === selected && e.target === n.id) || (e.target === selected && e.source === n.id)
              );
              const isMatch = queryMatch?.has(n.id);
              const dim = selected ? (!isSel && !isNeighbor) : (queryMatch ? !isMatch : false);
              const showLabel = labelVisibleMap[n.id] ?? false;
              const isDragged = draggedNodeId === n.id;
              const pos = displayPos[n.id] ?? { x: n.x, y: n.y };
              return (
                  <motion.g
                  key={n.id}
                  initial={false}
                  animate={{
                    x: pos.x,
                    y: pos.y,
                    scale: isDragged ? 1.1 : 1
                  }}
                  transition={{
                    x: isDragged ? INSTANT : REBOUND_SPRING,
                    y: isDragged ? INSTANT : REBOUND_SPRING,
                    scale: { type: "spring", stiffness: 300, damping: 22 },
                  }}
                  className="cursor-move"
                  opacity={dim ? 0.25 : 1}
                  onPointerDown={(e) => handleNodePointerDown(e, n)}
                  style={{ cursor: 'pointer' }}
                >
                  {/* 最外层大光晕 - 增强宇宙感 */}
                  <circle 
                    r={r * 4 + 10} 
                    fill={`url(#glow-${n.type})`} 
                    opacity={isSel ? 0.8 : isNeighbor ? 0.5 : 0.25} 
                    style={{ pointerEvents: 'none' }}
                  />
                  {isSel && (
                    <circle r={r * 2} fill="url(#nodeGlow)" opacity={0.4} style={{ pointerEvents: 'none' }} />
                  )}

                  {/* 主节点 - 选中时为环形，未选中为实心带渐变 */}
                  <circle
                    r={r}
                    fill={isSel ? "#050505" : colorForType(n.type)}
                    stroke={isSel ? colorForType(n.type) : "rgba(255,255,255,0.2)"}
                    strokeWidth={isSel ? 3 : 1}
                    filter={isSel ? "url(#strongGlow)" : isNeighbor ? "url(#glow)" : undefined}
                  />
                  {/* 节点内部高光 */}
                  {!isSel && (
                    <circle
                      r={r * 0.4}
                      cx={-r * 0.25}
                      cy={-r * 0.25}
                      fill="white"
                      opacity={0.3}
                      style={{ pointerEvents: 'none' }}
                    />
                  )}
                  {showLabel && (
                    <foreignObject x={-75} y={r + 6} width={150} height={40} style={{ overflow: 'visible', pointerEvents: 'none' }}>
                      <div className="flex justify-center">
                        <div 
                          className="px-2 py-1 rounded bg-[#0a0a0a]/90 backdrop-blur-sm border border-slate-700/60 shadow-lg"
                          style={{
                            color: isSel ? "#ffffff" : "#cbd5e1",
                            boxShadow: isSel ? `0 0 10px ${colorForType(n.type)}40` : 'none',
                            fontSize: '11px',
                            whiteSpace: 'nowrap'
                          }}
                        >
                          {n.label}
                        </div>
                      </div>
                    </foreignObject>
                  )}
                </motion.g>
              );
            })}
          </motion.g>
        </svg>

        {/* filter panel */}
        {showFilters && !compact && (
          <div className="absolute top-14 right-3 z-10 w-60 bg-slate-900/95 backdrop-blur border border-slate-700 rounded-md p-3 space-y-3 text-slate-100 text-xs">
            <div>
              <div className="text-slate-300 mb-1.5">节点类型</div>
              {Object.keys(typeColor).map((t) => (
                <label key={t} className="flex items-center gap-2 py-0.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={enabledTypes[t]}
                    onChange={(e) => setEnabledTypes((s) => ({ ...s, [t]: e.target.checked }))}
                  />
                  <span className="w-2.5 h-2.5 rounded-full" style={{ background: typeColor[t] }} />
                  <span>{t}</span>
                </label>
              ))}
            </div>
            <div className="border-t border-slate-700 pt-2">
              <div className="text-slate-300 mb-1.5">关系类型</div>
              {Object.keys(edgeTypeLabel).map((t) => (
                <label key={t} className="flex items-center gap-2 py-0.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={enabledEdges[t]}
                    onChange={(e) => setEnabledEdges((s) => ({ ...s, [t]: e.target.checked }))}
                  />
                  <span className="w-3 h-px" style={{ background: colorForEdge(t) }} />
                  <span>{edgeTypeLabel[t]}</span>
                </label>
              ))}
            </div>
            <div className="border-t border-slate-700 pt-2 space-y-2">
              <SliderRow label={`最小置信度 ${minConfidence[0].toFixed(2)}`} value={minConfidence} onChange={setMinConfidence} min={0} max={1} step={0.05} />
              <SliderRow label={`最小度数 ${minDegree[0]}`} value={minDegree} onChange={setMinDegree} min={0} max={6} step={1} />
              <SliderRow label={`标签密度 ${labelDensity[0].toFixed(1)}`} value={labelDensity} onChange={setLabelDensity} min={0} max={1} step={0.1} />
              <SliderRow label={`边透明度 ${edgeOpacity[0].toFixed(1)}`} value={edgeOpacity} onChange={setEdgeOpacity} min={0} max={1} step={0.1} />
            </div>
            <div className="border-t border-slate-700 pt-2 flex items-center justify-between">
              <span className="text-slate-300">隐藏孤立节点</span>
              <Switch checked={hideIsolated} onCheckedChange={setHideIsolated} />
            </div>
          </div>
        )}
      </div>

      {/* Details */}
      {!compact && (
      <div className="w-60 shrink-0 border-l border-border bg-card overflow-auto">
        {selectedNode ? (
          <div className="p-4">
            <div className="text-muted-foreground text-xs mb-1">概念详情</div>
            <h2 className="text-foreground mb-3">{selectedNode.label}</h2>
            <div className="flex items-center gap-2 mb-3 flex-wrap">
              <Badge style={{ backgroundColor: colorForType(selectedNode.type), color: "white" }}>
                {selectedNode.type}
              </Badge>
              <Badge variant="outline">权重 {selectedNode.weight.toFixed(2)}</Badge>
              <Badge variant="outline">度 {neighborEdges.length}</Badge>
            </div>

            <div className="flex items-center gap-1 mb-4">
              <Button size="sm" variant="outline" className="flex-1 h-7 text-xs" onClick={() => setMode("local")}>
                <Target className="w-3 h-3 mr-1" />
                局部聚焦
              </Button>
              <Button size="sm" variant="outline" className="flex-1 h-7 text-xs">
                <ExternalLink className="w-3 h-3 mr-1" />
                Wiki
              </Button>
            </div>

            <div className="mb-4">
              <div className="text-foreground text-sm mb-1.5">相关概念 ({neighborEdges.length})</div>
              <div className="space-y-1">
                {neighborEdges.map((e, i) => {
                  const isOut = e.source === selected;
                  const otherId = isOut ? e.target : e.source;
                  const other = graphNodes.find((n) => n.id === otherId)!;
                  return (
                    <div
                      key={i}
                      className="flex items-center gap-1.5 p-1.5 rounded text-xs cursor-pointer hover:bg-accent"
                      onClick={() => setSelected(otherId)}
                    >
                      <span className="text-muted-foreground whitespace-nowrap">
                        {isOut ? "→" : "←"} {labelForEdge(e)}
                      </span>
                      <span className="text-foreground truncate">{other.label}</span>
                    </div>
                  );
                })}
              </div>
            </div>

            <div>
              <div className="text-foreground text-sm mb-1.5">证据片段</div>
              <Card className="p-2.5 text-xs">
                <div className="flex items-center gap-1 text-muted-foreground mb-1">
                  <FileText className="w-3 h-3" />
                  <span>RAG论文综述.pdf · 第 3 页</span>
                </div>
                <div className="text-foreground leading-relaxed">
                  检索增强生成结合 LLM 的参数化知识与外部资料的非参数化知识，可显著降低幻觉率…
                </div>
              </Card>
            </div>
          </div>
        ) : (
          <div className="p-4 text-muted-foreground text-sm">点击图谱中的节点查看详情</div>
        )}
      </div>
      )}
    </div>
  );
}

function ToolBtn({ children, onClick }: { children: any; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      className="w-8 h-8 rounded-md bg-slate-800/80 backdrop-blur border border-slate-700 text-slate-200 hover:bg-slate-700 flex items-center justify-center"
    >
      {children}
    </button>
  );
}

function SliderRow({ label, value, onChange, min, max, step }: any) {
  return (
    <div>
      <div className="text-slate-300 mb-1">{label}</div>
      <Slider value={value} onValueChange={onChange} min={min} max={max} step={step} />
    </div>
  );
}
