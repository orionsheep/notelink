import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import ForceGraph2D from 'react-force-graph-2d';
import { forceCollide, forceRadial } from 'd3-force';
import { useQuery } from '@tanstack/react-query';
import { Badge } from './ui/badge';
import { Input } from './ui/input';
import { Slider } from './ui/slider';
import { Switch } from './ui/switch';
import { Button } from './ui/button';
import {
  Search,
  Filter,
  ZoomIn,
  ZoomOut,
  Maximize2,
  RotateCw,
  Globe,
  Target,
  Expand,
  X,
  Loader2,
  Settings2,
} from 'lucide-react';
import { graphApi, shareApi } from '../api/notelink';
import type { GraphNode, GraphEdge } from '../types/api';

const TYPE_COLOR: Record<string, string> = {
  source: '#60a5fa',
  method: '#818cf8',
  topic: '#34d399',
  term: '#fbbf24',
  tool: '#f87171',
  theory: '#c084fc',
  entity: '#60a5fa',
  concept: '#34d399',
  strategy: '#fb923c',
  framework: '#818cf8',
  person: '#38bdf8',
  event: '#fbbf24',
  place: '#4ade80',
  product: '#f87171',
  organization: '#a78bfa',
  process: '#fb923c',
};

const COLOR_PALETTE = [
  '#818cf8',
  '#34d399',
  '#fbbf24',
  '#f87171',
  '#c084fc',
  '#60a5fa',
  '#fb923c',
  '#a78bfa',
  '#4ade80',
  '#38bdf8',
];

const DEFAULT_COLOR = '#94a3b8';

const EDGE_COLOR: Record<string, string> = {
  prerequisite: '#818cf8',
  applies_to: '#34d399',
  contains: '#fbbf24',
  related_to: '#94a3b8',
  defines: '#f472b6',
  contrasts: '#f87171',
  wiki_link: '#818cf8',
  mentions: '#38bdf8',
  causes: '#fb923c',
  synonym: '#a78bfa',
  example_of: '#4ade80',
  part_of: '#fbbf24',
  step_of: '#60a5fa',
  evaluates: '#c084fc',
};

const EDGE_LABEL: Record<string, string> = {
  prerequisite: '前置',
  applies_to: '应用',
  contains: '包含',
  related_to: '相关',
  mentions: '提及',
  defines: '定义',
  contrasts: '对比',
  wiki_link: '链接',
  causes: '因果',
  synonym: '同义',
  example_of: '例证',
  part_of: '组成',
  step_of: '步骤',
  evaluates: '评价',
};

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
};

const EDGE_DASH: Record<string, number[] | undefined> = {
  prerequisite: [6, 4],
  defines: [2, 4],
  contrasts: [8, 4, 2, 4],
  mentions: [2, 5],
  causes: [8, 3],
  synonym: [3, 3],
  example_of: [5, 4],
  step_of: [4, 4],
  evaluates: [9, 3],
};

type GraphScope = 'global' | 'local';
type GraphDepth = 1 | 2 | 3;
type EdgeMode = 'skeleton' | 'related' | 'all';

type CanvasNode = GraphNode & {
  name: string;
  color: string;
  val: number;
  level: number;
  distance: number;
  x?: number;
  y?: number;
  fx?: number;
  fy?: number;
};

type CanvasLink = GraphEdge & {
  source: string | CanvasNode;
  target: string | CanvasNode;
  color: string;
};

const DEFAULT_EDGE_MODE: EdgeMode = 'skeleton';

function typeColor(type: string, allTypes: string[]): string {
  if (TYPE_COLOR[type]) return TYPE_COLOR[type];
  const idx = allTypes.indexOf(type);
  return idx >= 0 ? COLOR_PALETTE[idx % COLOR_PALETTE.length] : DEFAULT_COLOR;
}

function edgeColor(type: string) {
  return EDGE_COLOR[type] ?? DEFAULT_COLOR;
}

function idsWithinDepth(start: string | null, edges: GraphEdge[], depth: number) {
  const distances = new Map<string, number>();
  if (!start) return distances;
  distances.set(start, 0);
  let frontier = new Set([start]);
  for (let hop = 1; hop <= depth; hop += 1) {
    const next = new Set<string>();
    edges.forEach((edge) => {
      if (frontier.has(edge.source) && !distances.has(edge.target)) next.add(edge.target);
      if (frontier.has(edge.target) && !distances.has(edge.source)) next.add(edge.source);
    });
    next.forEach((id) => distances.set(id, hop));
    frontier = next;
    if (frontier.size === 0) break;
  }
  return distances;
}

function nodeSize(node: GraphNode, distance: number) {
  const weight = Number.isFinite(node.weight) ? node.weight : 0.5;
  const base = 5 + Math.min(12, weight * 11);
  if (distance === 0) return Math.max(14, base * 1.55);
  if (distance === 1) return Math.max(7, base);
  if (distance === 2) return Math.max(4.8, base * 0.7);
  return Math.max(4, base * 0.55);
}

function textWidth(label: string, fontSize: number) {
  let width = 0;
  for (const char of label) width += /[\u4e00-\u9fff]/.test(char) ? fontSize : fontSize * 0.58;
  return width;
}

function truncateLabel(ctx: CanvasRenderingContext2D, label: string, maxWidth: number) {
  if (ctx.measureText(label).width <= maxWidth) return label;
  let next = label;
  while (next.length > 2 && ctx.measureText(`${next}…`).width > maxWidth) {
    next = next.slice(0, -1);
  }
  return `${next}…`;
}

function stableHash(input: string) {
  let hash = 0;
  for (let i = 0; i < input.length; i += 1) {
    hash = (hash * 31 + input.charCodeAt(i)) >>> 0;
  }
  return hash;
}

function endpointId(endpoint: string | CanvasNode) {
  return typeof endpoint === 'string' ? endpoint : endpoint.id;
}

function readGraphStageSize(stage: HTMLDivElement | null) {
  if (!stage || typeof window === 'undefined') return { width: 0, height: 0 };
  let width = 0;
  let height = 0;

  let current: HTMLElement | null = stage;
  while (current && current !== document.body) {
    const rect = current.getBoundingClientRect();
    width = Math.max(width, rect.width, current.clientWidth, current.offsetWidth);
    height = Math.max(height, rect.height, current.clientHeight, current.offsetHeight);
    if (width > 1 && height > 1) break;
    current = current.parentElement;
  }

  if (width <= 1) width = Math.max(320, Math.round(window.innerWidth * 0.32));
  if (height <= 1) height = Math.max(280, Math.round(window.innerHeight - 112));

  return {
    width: Math.round(width),
    height: Math.round(height),
  };
}

function readViewportGraphSize(compact: boolean) {
  if (typeof window === 'undefined') {
    return { width: compact ? 420 : 1024, height: compact ? 360 : 720 };
  }
  return {
    width: Math.max(320, Math.round(window.innerWidth * (compact ? 0.32 : 0.96))),
    height: Math.max(280, Math.round(window.innerHeight - (compact ? 112 : 24))),
  };
}

function edgeScore(edge: GraphEdge, selected: string | null, distances: Map<string, number>) {
  const s = distances.get(edge.source) ?? 99;
  const t = distances.get(edge.target) ?? 99;
  const touchesFocus = selected && (edge.source === selected || edge.target === selected);
  const relationBoost = edge.type === 'contains' || edge.type === 'defines' || edge.type === 'prerequisite' ? 0.2 : 0;
  return (touchesFocus ? 4 : 0) + (4 - Math.min(s, t)) + edge.confidence + relationBoost;
}

function chooseSkeletonEdges(edges: GraphEdge[], selected: string | null, distances: Map<string, number>) {
  if (!selected) return edges.slice(0, Math.max(1, Math.min(edges.length, 80)));
  const chosen = new Map<string, GraphEdge>();
  const sorted = [...edges].sort((a, b) => edgeScore(b, selected, distances) - edgeScore(a, selected, distances));

  for (const edge of sorted) {
    if (edge.source === selected || edge.target === selected) chosen.set(edge.id, edge);
  }

  const nodeIds = new Set<string>();
  distances.forEach((distance, id) => {
    if (distance > 0) nodeIds.add(id);
  });

  nodeIds.forEach((nodeId) => {
    const distance = distances.get(nodeId) ?? 99;
    const best = sorted.find((edge) => {
      if (edge.source !== nodeId && edge.target !== nodeId) return false;
      const other = edge.source === nodeId ? edge.target : edge.source;
      const otherDistance = distances.get(other) ?? 99;
      return otherDistance < distance;
    });
    if (best) chosen.set(best.id, best);
  });

  return Array.from(chosen.values()).sort((a, b) => edgeScore(b, selected, distances) - edgeScore(a, selected, distances));
}

function filterEdgesByMode(
  edges: GraphEdge[],
  edgeMode: EdgeMode,
  selected: string | null,
  distances: Map<string, number>,
  nodeCount: number,
) {
  const skeleton = chooseSkeletonEdges(edges, selected, distances);
  if (edgeMode === 'skeleton') return skeleton;
  const skeletonIds = new Set(skeleton.map((edge) => edge.id));
  const sortedRest = edges
    .filter((edge) => !skeletonIds.has(edge.id))
    .sort((a, b) => edgeScore(b, selected, distances) - edgeScore(a, selected, distances));
  if (edgeMode === 'related') return [...skeleton, ...sortedRest.slice(0, Math.max(16, nodeCount))];
  return [...skeleton, ...sortedRest.slice(0, Math.max(80, nodeCount * 5))];
}

function initialPosition(node: GraphNode, distance: number, index: number, countInLevel: number) {
  if (distance === 0) return { x: 0, y: 0, fx: 0, fy: 0 };
  const radius = distance === 1 ? 175 : distance === 2 ? 330 : 450;
  const seed = stableHash(`${node.type}:${node.label}:${node.id}`);
  const jitter = ((seed % 19) - 9) * 0.018;
  const angle = (Math.PI * 2 * index) / Math.max(1, countInLevel) + jitter;
  return {
    x: Math.cos(angle) * radius,
    y: Math.sin(angle) * radius,
  };
}

function labelFontSize(node: CanvasNode, globalScale: number, compact: boolean) {
  const base = node.distance === 0 ? 15 : node.distance === 1 ? 12 : 10;
  const compactAdjust = compact ? -1 : 0;
  return Math.max(7, (base + compactAdjust) / Math.max(0.75, globalScale));
}

export function Graph({
  kbId,
  shareToken,
  centerWikiPageId,
  compact = false,
  defaultDepth = 2,
  onExpand,
  onClose,
  onSelectWikiPage,
}: {
  kbId?: string;
  shareToken?: string;
  centerWikiPageId?: string | null;
  compact?: boolean;
  defaultDepth?: GraphDepth;
  onExpand?: () => void;
  onClose?: () => void;
  onSelectWikiPage?: (wikiPageId: string) => void;
}) {
  const [mode, setMode] = useState<GraphScope>(() => (centerWikiPageId ? 'local' : 'global'));
  const [localDepth, setLocalDepth] = useState<GraphDepth>(defaultDepth);
  const [edgeMode, setEdgeMode] = useState<EdgeMode>(DEFAULT_EDGE_MODE);
  const [selected, setSelected] = useState<string | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [enabledTypes, setEnabledTypes] = useState<Record<string, boolean>>({});
  const [enabledEdges, setEnabledEdges] = useState<Record<string, boolean>>({});
  const [minDegree, setMinDegree] = useState([0]);
  const [hideIsolated, setHideIsolated] = useState(false);
  const [showFilters, setShowFilters] = useState(!compact);
  const [showLabels, setShowLabels] = useState(true);
  const [refreshKey, setRefreshKey] = useState(0);
  const [dimensions, setDimensions] = useState({ width: 0, height: 0 });
  const [viewportSize, setViewportSize] = useState(() => readViewportGraphSize(compact));
  const scopeTouchedRef = useRef(false);
  const stageRef = useRef<HTMLDivElement>(null);
  const fgRef = useRef<any>(null);
  const isFullscreen = !!onClose;
  const fitPadding = compact ? 46 : isFullscreen ? 180 : 120;
  const renderDimensions = useMemo(() => ({
    width: dimensions.width > 1 ? dimensions.width : viewportSize.width,
    height: dimensions.height > 1 ? dimensions.height : viewportSize.height,
  }), [dimensions.height, dimensions.width, viewportSize.height, viewportSize.width]);

  const effectiveMode: GraphScope = centerWikiPageId && mode === 'local' ? 'local' : 'global';
  const graphParams = useMemo(() => {
    const localNodeLimit = compact ? 56 : 120;
    const params: Record<string, unknown> = {
      mode: effectiveMode,
      limit_nodes: effectiveMode === 'local' ? localNodeLimit : 500,
      limit_edges: effectiveMode === 'local' ? (compact ? 160 : 260) : 2000,
    };
    if (effectiveMode === 'local') {
      params.center_wiki_page_id = centerWikiPageId;
      params.depth = localDepth;
    }
    return params;
  }, [centerWikiPageId, compact, effectiveMode, localDepth]);

  const { data, isLoading } = useQuery({
    queryKey: shareToken ? ['share-graph', shareToken, graphParams] : ['graph', kbId, graphParams],
    queryFn: () => shareToken ? shareApi.publicGraph(shareToken, graphParams) : graphApi.get(kbId!, graphParams),
    enabled: !!shareToken || !!kbId,
    staleTime: 30000,
  });

  const rawNodes: GraphNode[] = useMemo(() => data?.nodes ?? [], [data]);
  const rawEdges: GraphEdge[] = useMemo(() => data?.edges ?? [], [data]);
  const allNodeTypes = useMemo(() => Array.from(new Set(rawNodes.map((node) => node.type))), [rawNodes]);
  const allEdgeTypes = useMemo(() => Array.from(new Set(rawEdges.map((edge) => edge.type))), [rawEdges]);

  const setGraphMode = useCallback((nextMode: GraphScope) => {
    scopeTouchedRef.current = true;
    setMode(nextMode);
  }, []);

  const setGraphDepth = useCallback((nextDepth: GraphDepth) => {
    scopeTouchedRef.current = true;
    setLocalDepth(nextDepth);
    if (centerWikiPageId) setMode('local');
  }, [centerWikiPageId]);

  useEffect(() => {
    if (!centerWikiPageId) {
      setMode('global');
      setSelected(null);
      return;
    }
    scopeTouchedRef.current = false;
    setMode('local');
    setLocalDepth(defaultDepth);
    setEdgeMode(DEFAULT_EDGE_MODE);
    setSelected(null);
    setQuery('');
  }, [centerWikiPageId, defaultDepth]);

  useEffect(() => {
    const updateViewportSize = () => setViewportSize(readViewportGraphSize(compact));
    updateViewportSize();
    window.addEventListener('resize', updateViewportSize);
    window.addEventListener('orientationchange', updateViewportSize);
    return () => {
      window.removeEventListener('resize', updateViewportSize);
      window.removeEventListener('orientationchange', updateViewportSize);
    };
  }, [compact]);

  useLayoutEffect(() => {
    const stage = stageRef.current;
    if (!stage) return;
    let frame = 0;
    const timers: number[] = [];
    const measure = () => {
      const rect = readGraphStageSize(stage);
      setDimensions((current) => {
        const width = Math.round(rect.width);
        const height = Math.round(rect.height);
        if (width <= 1 || height <= 1) return current;
        return Math.abs(current.width - width) > 1 || Math.abs(current.height - height) > 1
          ? { width, height }
          : current;
      });
    };
    const update = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(measure);
    };
    measure();
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(update);
    observer?.observe(stage);
    let currentParent = stage.parentElement;
    while (currentParent && currentParent !== document.body) {
      observer?.observe(currentParent);
      currentParent = currentParent.parentElement;
    }
    window.addEventListener('resize', update);
    [40, 120, 260, 520, 1000, 1800].forEach((delay) => {
      timers.push(window.setTimeout(update, delay));
    });
    return () => {
      cancelAnimationFrame(frame);
      timers.forEach((timer) => window.clearTimeout(timer));
      observer?.disconnect();
      window.removeEventListener('resize', update);
    };
  }, [compact, centerWikiPageId]);

  useEffect(() => {
    if (rawNodes.length === 0) {
      setSelected(null);
      setEnabledTypes({});
      setEnabledEdges({});
      return;
    }
    setEnabledTypes((current) => {
      const next: Record<string, boolean> = {};
      allNodeTypes.forEach((type) => { next[type] = current[type] ?? true; });
      return next;
    });
    setEnabledEdges((current) => {
      const next: Record<string, boolean> = {};
      allEdgeTypes.forEach((type) => { next[type] = current[type] ?? true; });
      return next;
    });
    const focused = data?.focused_node_id;
    setSelected((current) => {
      if (focused && rawNodes.some((node) => node.id === focused)) return focused;
      if (current && rawNodes.some((node) => node.id === current)) return current;
      return rawNodes[0]?.id ?? null;
    });
  }, [rawNodes, allNodeTypes, allEdgeTypes, data?.focused_node_id]);

  const selectedDistances = useMemo(
    () => idsWithinDepth(selected, rawEdges, mode === 'local' ? localDepth : 2),
    [selected, rawEdges, mode, localDepth],
  );

  const graphData = useMemo(() => {
    const filteredByType = rawNodes.filter((node) => enabledTypes[node.type] ?? true);
    const queryLower = query.trim().toLowerCase();
    const filteredByQuery = queryLower
      ? filteredByType.filter((node) => node.label.toLowerCase().includes(queryLower) || node.summary?.toLowerCase().includes(queryLower))
      : filteredByType;
    const localFiltered = mode === 'local' && selected
      ? filteredByQuery.filter((node) => selectedDistances.has(node.id))
      : filteredByQuery;
    const localIds = new Set(localFiltered.map((node) => node.id));
    const connectedIds = new Set<string>();
    rawEdges.forEach((edge) => {
      connectedIds.add(edge.source);
      connectedIds.add(edge.target);
    });
    const nodesByDegree = localFiltered.filter((node) => {
      if (hideIsolated && !connectedIds.has(node.id)) return false;
      const degree = rawEdges.filter((edge) => edge.source === node.id || edge.target === node.id).length;
      return degree >= minDegree[0];
    });
    const visibleIds = new Set(nodesByDegree.map((node) => node.id));
    const candidateEdges = rawEdges.filter((edge) => (
      (enabledEdges[edge.type] ?? true) &&
      visibleIds.has(edge.source) &&
      visibleIds.has(edge.target) &&
      (mode !== 'local' || localIds.has(edge.source) || localIds.has(edge.target))
    ));
    const distances = selected ? selectedDistances : new Map<string, number>();
    const visibleEdges = filterEdgesByMode(candidateEdges, edgeMode, selected, distances, nodesByDegree.length);
    const linkedIds = new Set<string>();
    visibleEdges.forEach((edge) => {
      linkedIds.add(edge.source);
      linkedIds.add(edge.target);
    });
    const finalNodes = edgeMode === 'skeleton' && selected
      ? nodesByDegree.filter((node) => node.id === selected || linkedIds.has(node.id))
      : nodesByDegree;

    const levelBuckets = new Map<number, GraphNode[]>();
    finalNodes.forEach((node) => {
      const distance = distances.get(node.id) ?? (selected ? 3 : 1);
      const level = Math.min(distance, 3);
      levelBuckets.set(level, [...(levelBuckets.get(level) ?? []), node]);
    });

    const canvasNodes = finalNodes
      .map((node) => {
        const distance = distances.get(node.id) ?? (selected ? 3 : 1);
        const level = Math.min(distance, 3);
        const peers = (levelBuckets.get(level) ?? []).sort((a, b) => a.label.localeCompare(b.label));
        const index = Math.max(0, peers.findIndex((peer) => peer.id === node.id));
        const seeded = initialPosition(node, level, index, peers.length);
        return {
          ...node,
          ...seeded,
          name: node.label,
          color: typeColor(node.type, allNodeTypes),
          val: nodeSize(node, level),
          level,
          distance: level,
        } satisfies CanvasNode;
      });
    const canvasNodeIds = new Set(canvasNodes.map((node) => node.id));
    const canvasLinks = visibleEdges
      .filter((edge) => canvasNodeIds.has(edge.source) && canvasNodeIds.has(edge.target))
      .map((edge) => ({
        ...edge,
        source: edge.source,
        target: edge.target,
        color: edgeColor(edge.type),
      } satisfies CanvasLink));

    return { nodes: canvasNodes, links: canvasLinks };
  }, [
    rawNodes,
    rawEdges,
    enabledTypes,
    enabledEdges,
    query,
    mode,
    selected,
    selectedDistances,
    hideIsolated,
    minDegree,
    edgeMode,
    allNodeTypes,
  ]);

  const selectedNode = useMemo(
    () => graphData.nodes.find((node) => node.id === selected) ?? rawNodes.find((node) => node.id === selected),
    [graphData.nodes, rawNodes, selected],
  );

  const emptyMessage = useMemo(() => {
    if (isLoading) return null;
    if (rawNodes.length > 0 && (renderDimensions.width <= 0 || renderDimensions.height <= 0)) {
      return '图谱数据已返回，但右侧面板尺寸为 0。请展开面板或刷新布局。';
    }
    if (rawNodes.length === 0) {
      const reason = data?.stats?.empty_reason;
      if (reason === 'center_page_missing_concept') return '当前 Vkey 还没有入图概念，请重新编译或重建图谱。';
      if (reason === 'center_page_not_graphable') return '当前页面不是 Vkey，图谱只展示 Vkey/Concept。';
      if (reason === 'center_page_not_found') return '当前 Vkey 页面不存在或没有权限访问。';
      if (reason === 'center_concept_filtered_or_missing') return '当前 Vkey 的概念节点没有进入图谱。';
      return '还没有可显示的 Vkey 图谱，请先编译 Vkey。';
    }
    if (graphData.nodes.length === 0) return '当前筛选条件下没有可显示节点。';
    if (rawNodes.length > 0 && graphData.nodes.length > 0 && graphData.links.length === 0) {
      return null;
    }
    return null;
  }, [data?.stats?.empty_reason, graphData.links.length, graphData.nodes.length, isLoading, rawNodes.length, renderDimensions.height, renderDimensions.width]);

  const neighborEdges = useMemo(
    () => rawEdges
      .filter((edge) => edge.source === selected || edge.target === selected)
      .sort((a, b) => b.confidence - a.confidence),
    [rawEdges, selected],
  );

  const fitGraph = useCallback((duration = 500) => {
    const graph = fgRef.current;
    if (!graph || graphData.nodes.length === 0) return;
    if (graphData.nodes.length <= 2) {
      graph.centerAt(0, 0, duration);
      graph.zoom(1.5, duration);
      return;
    }
    graph.zoomToFit(duration, fitPadding);
  }, [fitPadding, graphData.nodes.length]);

  useEffect(() => {
    const graph = fgRef.current;
    if (!graph || graphData.nodes.length === 0 || renderDimensions.width <= 0 || renderDimensions.height <= 0) return;
    const charge = compact ? -650 : -950;
    const radialScale = compact ? 0.78 : 1;
    graph.d3Force('charge')?.strength(charge);
    graph.d3Force('center')?.strength(0.08);
    graph.d3Force('link')?.distance((link: any) => {
      const source = typeof link.source === 'object' ? link.source : null;
      const target = typeof link.target === 'object' ? link.target : null;
      const distance = Math.max(source?.distance ?? 1, target?.distance ?? 1);
      if (distance <= 1) return compact ? 105 : 150;
      if (distance === 2) return compact ? 82 : 115;
      return compact ? 72 : 96;
    }).strength((link: any) => {
      const source = typeof link.source === 'object' ? link.source : null;
      const target = typeof link.target === 'object' ? link.target : null;
      const touchesFocus = source?.distance === 0 || target?.distance === 0;
      return touchesFocus ? 0.9 : 0.42;
    });
    graph.d3Force('radial', forceRadial((node: any) => {
      if (node.distance === 0) return 0;
      if (node.distance === 1) return 175 * radialScale;
      if (node.distance === 2) return 330 * radialScale;
      return 460 * radialScale;
    }).strength((node: any) => (node.distance === 0 ? 1 : node.distance === 1 ? 0.18 : 0.1)));
    graph.d3Force('collide', forceCollide((node: any) => {
      const label = node.name ?? '';
      const labelPadding = showLabels && node.distance <= 1 ? Math.min(88, textWidth(label, 11) / 2) : 0;
      return Math.max(node.val + 18, labelPadding + 14);
    }).strength(1).iterations(5));
    graph.d3ReheatSimulation();
    const timers = [
      window.setTimeout(() => fitGraph(250), 80),
      window.setTimeout(() => fitGraph(450), 280),
      window.setTimeout(() => fitGraph(650), 900),
      window.setTimeout(() => fitGraph(700), 1600),
      window.setTimeout(() => fitGraph(800), 2600),
    ];
    return () => timers.forEach((timer) => window.clearTimeout(timer));
  }, [graphData, compact, renderDimensions.width, renderDimensions.height, fitGraph, showLabels, refreshKey]);

  const handleNodeClick = useCallback((node: CanvasNode) => {
    setSelected(node.id);
    if (node.wiki_page_id) onSelectWikiPage?.(node.wiki_page_id);
    if (mode === 'global') setMode('local');
  }, [mode, onSelectWikiPage]);

  const drawLink = useCallback((link: CanvasLink, ctx: CanvasRenderingContext2D, globalScale: number) => {
    const source = link.source as CanvasNode;
    const target = link.target as CanvasNode;
    if (!source || !target || typeof source === 'string' || typeof target === 'string') return;
    const sourceId = endpointId(link.source);
    const targetId = endpointId(link.target);
    const isSelectedEdge = selected && (sourceId === selected || targetId === selected);
    const isHoveredEdge = hovered && (sourceId === hovered || targetId === hovered);
    const alpha = isSelectedEdge || isHoveredEdge ? 0.9 : edgeMode === 'skeleton' ? 0.42 : 0.24;
    const width = (isSelectedEdge || isHoveredEdge ? 2.2 : 1.1) / Math.max(0.75, globalScale);
    ctx.save();
    ctx.strokeStyle = link.color;
    ctx.globalAlpha = alpha;
    ctx.lineWidth = width;
    const dash = EDGE_DASH[link.type];
    if (dash) ctx.setLineDash(dash.map((item) => item / Math.max(0.85, globalScale)));
    ctx.beginPath();
    ctx.moveTo(source.x ?? 0, source.y ?? 0);
    ctx.lineTo(target.x ?? 0, target.y ?? 0);
    ctx.stroke();
    ctx.restore();
  }, [edgeMode, hovered, selected]);

  const drawNode = useCallback((node: CanvasNode, ctx: CanvasRenderingContext2D, globalScale: number) => {
    if (node.distance === 0) {
      node.fx = 0;
      node.fy = 0;
    }
    const x = node.x ?? 0;
    const y = node.y ?? 0;
    const isSelected = node.id === selected;
    const isHovered = node.id === hovered;
    const isNeighbor = !!hovered && graphData.links.some((link) => (
      (endpointId(link.source) === hovered && endpointId(link.target) === node.id) ||
      (endpointId(link.target) === hovered && endpointId(link.source) === node.id)
    ));
    const dim = hovered && !isHovered && !isNeighbor ? 0.38 : 1;
    const radius = node.val * (isHovered ? 1.18 : isSelected ? 1.12 : 1);
    const glowRadius = radius * (node.distance === 0 ? 4.2 : node.distance === 1 ? 3.4 : 2.5);
    const glow = ctx.createRadialGradient(x, y, 0, x, y, glowRadius);
    glow.addColorStop(0, node.color);
    glow.addColorStop(1, 'rgba(0,0,0,0)');

    ctx.save();
    ctx.globalAlpha = (node.distance === 0 ? 0.62 : node.distance === 1 ? 0.46 : 0.28) * dim;
    ctx.fillStyle = glow;
    ctx.beginPath();
    ctx.arc(x, y, glowRadius, 0, Math.PI * 2);
    ctx.fill();

    ctx.globalAlpha = dim;
    ctx.fillStyle = node.color;
    ctx.shadowColor = isSelected || isHovered ? node.color : 'transparent';
    ctx.shadowBlur = isSelected || isHovered ? 22 : 0;
    ctx.beginPath();
    ctx.arc(x, y, radius, 0, Math.PI * 2);
    ctx.fill();
    ctx.shadowBlur = 0;
    ctx.strokeStyle = isSelected ? 'rgba(241,245,249,0.92)' : 'rgba(255,255,255,0.22)';
    ctx.lineWidth = (isSelected ? 3 : 1) / Math.max(0.8, globalScale);
    ctx.stroke();

    ctx.globalAlpha = (isSelected ? 0.42 : 0.32) * dim;
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.arc(x - radius * 0.25, y - radius * 0.25, radius * (isSelected ? 0.42 : 0.36), 0, Math.PI * 2);
    ctx.fill();

    if (isSelected) {
      ctx.globalAlpha = 0.18 * dim;
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 2 / Math.max(0.9, globalScale);
      ctx.beginPath();
      ctx.arc(x, y, radius * 1.38, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.restore();

    const labelShouldShow = showLabels && (
      node.distance === 0 ||
      node.distance === 1 ||
      isSelected ||
      isHovered ||
      globalScale > 1.18 ||
      (!compact && node.weight > 0.76)
    );
    if (!labelShouldShow) return;

    const fontSize = labelFontSize(node, globalScale, compact);
    const labelOffset = radius + fontSize + (node.distance === 0 ? 10 : 7);
    const angle = node.distance === 0 ? Math.PI / 2 : Math.atan2(y, x);
    const labelX = node.distance === 0 ? x : x + Math.cos(angle) * labelOffset;
    const labelY = node.distance === 0 ? y + labelOffset : y + Math.sin(angle) * labelOffset;
    const maxLabelWidth = compact ? 92 / Math.max(0.85, globalScale) : 160 / Math.max(0.85, globalScale);

    ctx.save();
    ctx.font = `${node.distance === 0 ? '700 ' : '600 '}${fontSize}px system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`;
    const label = truncateLabel(ctx, node.name, maxLabelWidth);
    const metrics = ctx.measureText(label);
    const padX = 6 / Math.max(0.85, globalScale);
    const padY = 4 / Math.max(0.85, globalScale);
    const boxWidth = metrics.width + padX * 2;
    const boxHeight = fontSize * 1.45 + padY;
    ctx.globalAlpha = dim;
    ctx.fillStyle = 'rgba(6, 10, 18, 0.92)';
    ctx.fillRect(labelX - boxWidth / 2, labelY - boxHeight / 2, boxWidth, boxHeight);
    ctx.strokeStyle = isSelected ? node.color : 'rgba(148, 163, 184, 0.38)';
    ctx.lineWidth = 1 / Math.max(0.9, globalScale);
    ctx.strokeRect(labelX - boxWidth / 2, labelY - boxHeight / 2, boxWidth, boxHeight);
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#e5edf7';
    ctx.fillText(label, labelX, labelY);
    ctx.restore();
  }, [compact, graphData.links, hovered, selected, showLabels]);

  if (isLoading) {
    return (
      <div className="flex h-full items-center justify-center bg-[#050505]">
        <Loader2 className="w-8 h-8 text-slate-400 animate-spin" />
      </div>
    );
  }

  return (
    <div className="flex h-full min-h-[280px]">
      <div ref={stageRef} className="flex-1 relative overflow-hidden bg-[#030406] min-h-[280px]">
        <div className="absolute inset-0 pointer-events-none bg-[radial-gradient(circle_at_center,rgba(30,41,59,0.46),transparent_45%)]" />
        <div className="absolute inset-0 pointer-events-none opacity-40" style={{ backgroundImage: 'radial-gradient(rgba(148,163,184,0.28) 1px, transparent 1px)', backgroundSize: '42px 42px' }} />

        <div className="absolute top-3 left-3 right-3 z-10 flex items-center gap-2">
          <div className="flex items-center bg-slate-900/86 backdrop-blur rounded-md border border-slate-700 p-0.5">
            <ModeBtn active={mode === 'local'} onClick={() => setGraphMode('local')}><Target className="w-3 h-3" />当前页</ModeBtn>
            <ModeBtn active={mode === 'global'} onClick={() => setGraphMode('global')}><Globe className="w-3 h-3" />全局</ModeBtn>
          </div>
          {!compact && mode === 'local' && (
            <div className="flex items-center bg-slate-900/86 backdrop-blur rounded-md border border-slate-700 p-0.5">
              {([1, 2, 3] as GraphDepth[]).map((depth) => (
                <ModeBtn key={depth} active={localDepth === depth} onClick={() => setGraphDepth(depth)}>{depth}跳</ModeBtn>
              ))}
            </div>
          )}
          {!compact && (
            <div className="flex items-center bg-slate-900/86 backdrop-blur rounded-md border border-slate-700 p-0.5">
              <ModeBtn active={edgeMode === 'skeleton'} onClick={() => setEdgeMode('skeleton')}>骨架</ModeBtn>
              <ModeBtn active={edgeMode === 'related'} onClick={() => setEdgeMode('related')}>相关</ModeBtn>
              <ModeBtn active={edgeMode === 'all'} onClick={() => setEdgeMode('all')}>全部</ModeBtn>
            </div>
          )}
          {!compact && (
            <div className="relative flex-1 max-w-xs">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="搜索概念…" className="pl-7 h-8 text-xs bg-slate-900/86 border-slate-700 text-slate-100 placeholder:text-slate-500" />
            </div>
          )}
          {!compact && (
            <button onClick={() => setShowFilters((value) => !value)} className={`px-2 py-1 rounded text-xs flex items-center gap-1 border ${showFilters ? 'bg-indigo-500/20 border-indigo-500 text-indigo-200' : 'bg-slate-900/86 border-slate-700 text-slate-300'}`}>
              <Filter className="w-3 h-3" />筛选
            </button>
          )}
          {compact && onExpand && (
            <button onClick={onExpand} className="ml-auto px-2 py-1 rounded text-xs flex items-center gap-1 bg-slate-900/86 backdrop-blur border border-slate-700 text-slate-200 hover:bg-slate-800">
              <Expand className="w-3 h-3" />全屏
            </button>
          )}
          {onClose && (
            <button onClick={onClose} className="ml-auto px-2 py-1 rounded text-xs flex items-center gap-1 bg-slate-900/86 backdrop-blur border border-slate-700 text-slate-200 hover:bg-slate-800">
              <X className="w-3 h-3" />退出全屏
            </button>
          )}
        </div>

        {renderDimensions.width > 0 && renderDimensions.height > 0 && (
          <div data-testid="knowledge-graph-svg" className="absolute inset-0">
            <ForceGraph2D
              key={`${effectiveMode}-${centerWikiPageId ?? 'global'}-${localDepth}-${edgeMode}-${refreshKey}`}
              ref={fgRef}
              width={renderDimensions.width}
              height={renderDimensions.height}
              graphData={graphData}
              backgroundColor="rgba(0,0,0,0)"
              nodeId="id"
              nodeLabel={() => ''}
              nodeVal={(node: CanvasNode) => node.val}
              linkWidth={1}
              cooldownTicks={120}
              warmupTicks={80}
              d3VelocityDecay={0.22}
              d3AlphaDecay={0.018}
              nodePointerAreaPaint={(node: CanvasNode, color: string, ctx: CanvasRenderingContext2D) => {
                ctx.fillStyle = color;
                ctx.beginPath();
                ctx.arc(node.x ?? 0, node.y ?? 0, Math.max(10, node.val + 12), 0, Math.PI * 2);
                ctx.fill();
              }}
              linkCanvasObject={drawLink as any}
              nodeCanvasObject={drawNode as any}
              onNodeHover={(node: CanvasNode | null) => setHovered(node?.id ?? null)}
              onNodeClick={handleNodeClick as any}
              onNodeDragEnd={(node: CanvasNode) => {
                if (node.distance === 0) {
                  node.fx = 0;
                  node.fy = 0;
                }
              }}
              onEngineStop={() => fitGraph(420)}
            />
          </div>
        )}

        {emptyMessage && (
          <div className="absolute inset-0 z-10 flex items-center justify-center pointer-events-none">
            <div className="max-w-xs rounded-md border border-slate-700 bg-slate-950/82 px-4 py-3 text-center text-sm text-slate-300 shadow-xl">
              {emptyMessage}
            </div>
          </div>
        )}

        <div className="absolute bottom-3 right-3 z-10 flex flex-col gap-1">
          <ToolBtn onClick={() => fgRef.current?.zoom((fgRef.current?.zoom() ?? 1) * 1.25, 300)}><ZoomIn className="w-3.5 h-3.5" /></ToolBtn>
          <ToolBtn onClick={() => fgRef.current?.zoom((fgRef.current?.zoom() ?? 1) / 1.25, 300)}><ZoomOut className="w-3.5 h-3.5" /></ToolBtn>
          <ToolBtn onClick={() => fitGraph()}><Maximize2 className="w-3.5 h-3.5" /></ToolBtn>
          <ToolBtn onClick={() => { setRefreshKey((value) => value + 1); setTimeout(() => fitGraph(), 220); }}><RotateCw className="w-3.5 h-3.5" /></ToolBtn>
        </div>

        <div className="absolute bottom-3 left-3 z-10 text-xs text-slate-300 bg-slate-950/72 backdrop-blur px-2.5 py-1 rounded-md border border-slate-800">
          {graphData.nodes.length} 节点 · {graphData.links.length} 边 · {effectiveMode === 'global' ? '全局' : `当前页 ${localDepth}跳`} · {edgeMode === 'skeleton' ? '骨架' : edgeMode === 'related' ? '相关边' : '全部边'}
        </div>

        {showFilters && !compact && (
          <div className="absolute top-14 right-3 z-10 w-64 bg-slate-950/95 backdrop-blur border border-slate-700 rounded-md p-3 space-y-3 text-slate-100 text-xs max-h-[calc(100%-5rem)] overflow-auto">
            <div className="flex items-center gap-1 text-slate-300">
              <Settings2 className="w-3.5 h-3.5" />
              <span>图谱设置</span>
            </div>
            <div>
              <div className="text-slate-300 mb-1.5">节点类型</div>
              {Object.keys(enabledTypes).map((type) => (
                <label key={type} className="flex items-center gap-2 py-0.5 cursor-pointer">
                  <input type="checkbox" checked={enabledTypes[type]} onChange={(event) => setEnabledTypes((state) => ({ ...state, [type]: event.target.checked }))} />
                  <span className="w-2.5 h-2.5 rounded-full" style={{ background: typeColor(type, allNodeTypes) }} />
                  <span>{TYPE_LABEL[type] ?? type}</span>
                </label>
              ))}
            </div>
            <div className="border-t border-slate-700 pt-2">
              <div className="text-slate-300 mb-1.5">关系类型</div>
              {Object.keys(enabledEdges).map((type) => (
                <label key={type} className="flex items-center gap-2 py-0.5 cursor-pointer">
                  <input type="checkbox" checked={enabledEdges[type]} onChange={(event) => setEnabledEdges((state) => ({ ...state, [type]: event.target.checked }))} />
                  <span className="w-5 h-0" style={{ borderTop: `2px ${EDGE_DASH[type] ? 'dashed' : 'solid'} ${edgeColor(type)}` }} />
                  <span>{EDGE_LABEL[type] ?? type}</span>
                </label>
              ))}
            </div>
            <div className="border-t border-slate-700 pt-2 space-y-2">
              <SliderRow label={`最小度数 ${minDegree[0]}`} value={minDegree} onChange={setMinDegree} min={0} max={6} step={1} />
            </div>
            <div className="border-t border-slate-700 pt-2 flex items-center justify-between">
              <span className="text-slate-300">隐藏孤立节点</span>
              <Switch checked={hideIsolated} onCheckedChange={setHideIsolated} />
            </div>
            <div className="border-t border-slate-700 pt-2 flex items-center justify-between">
              <span className="text-slate-300">显示标签</span>
              <Switch checked={showLabels} onCheckedChange={setShowLabels} />
            </div>
          </div>
        )}
      </div>

      {!compact && !isFullscreen && (
        <div className="w-60 shrink-0 border-l border-border bg-card overflow-auto">
          {selectedNode ? (
            <div className="p-4">
              <div className="text-muted-foreground text-xs mb-1">概念详情</div>
              <h2 className="text-foreground text-lg font-medium mb-3">{selectedNode.label}</h2>
              <div className="flex items-center gap-2 mb-3 flex-wrap">
                <Badge style={{ backgroundColor: typeColor(selectedNode.type, allNodeTypes), color: 'white' }}>{TYPE_LABEL[selectedNode.type] ?? selectedNode.type}</Badge>
                <Badge variant="outline">权重 {selectedNode.weight.toFixed(2)}</Badge>
                <Badge variant="outline">度 {neighborEdges.length}</Badge>
              </div>
              <div className="flex items-center gap-1 mb-4">
                <Button size="sm" variant="outline" className="flex-1 h-7 text-xs" onClick={() => setGraphMode('local')}>
                  <Target className="w-3 h-3 mr-1" />当前页聚焦
                </Button>
              </div>
              {selectedNode.summary && <p className="text-foreground text-sm mb-4 leading-relaxed">{selectedNode.summary}</p>}
              <div className="mb-4">
                <div className="text-foreground text-sm mb-1.5">相关概念 ({neighborEdges.length})</div>
                <div className="space-y-1">
                  {neighborEdges.slice(0, 80).map((edge) => {
                    const isOut = edge.source === selected;
                    const otherId = isOut ? edge.target : edge.source;
                    const other = rawNodes.find((node) => node.id === otherId);
                    if (!other) return null;
                    return (
                      <div
                        key={edge.id}
                        className="flex items-center gap-1.5 p-1.5 rounded text-xs cursor-pointer hover:bg-accent"
                        onClick={() => {
                          setSelected(otherId);
                          if (other.wiki_page_id) onSelectWikiPage?.(other.wiki_page_id);
                        }}
                      >
                        <span className="w-4 h-0 shrink-0" style={{ borderTop: `2px ${EDGE_DASH[edge.type] ? 'dashed' : 'solid'} ${edgeColor(edge.type)}` }} />
                        <span className="text-muted-foreground whitespace-nowrap">{isOut ? '→' : '←'} {EDGE_LABEL[edge.type] ?? edge.type}</span>
                        <span className="text-foreground truncate">{other.label}</span>
                      </div>
                    );
                  })}
                </div>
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

function ToolBtn({ children, onClick }: { children: React.ReactNode; onClick: () => void }) {
  return (
    <button onClick={onClick} className="w-8 h-8 rounded-md bg-slate-900/86 backdrop-blur border border-slate-700 text-slate-200 hover:bg-slate-800 flex items-center justify-center">
      {children}
    </button>
  );
}

function ModeBtn({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button onClick={onClick} className={`px-2.5 py-1 rounded text-xs flex items-center gap-1 ${active ? 'bg-indigo-500 text-white' : 'text-slate-300 hover:text-white'}`}>
      {children}
    </button>
  );
}

function SliderRow({ label, value, onChange, min, max, step }: {
  label: string;
  value: number[];
  onChange: (value: number[]) => void;
  min: number;
  max: number;
  step: number;
}) {
  return (
    <div>
      <div className="text-slate-300 mb-1">{label}</div>
      <Slider value={value} onValueChange={onChange} min={min} max={max} step={step} />
    </div>
  );
}
