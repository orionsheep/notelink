export interface ApiResponse<T> {
  data: T;
  request_id: string;
}

export interface ApiErrorPayload {
  error: { code: string; message: string; details?: Record<string, unknown> };
  request_id: string;
}

export interface User {
  id: string;
  username: string;
  name: string;
}

export interface KnowledgeBaseStats {
  document_count: number;
  chunk_count: number;
  concept_count: number;
  wiki_page_count: number;
  wiki_link_count: number;
  relation_count: number;
  graph_density?: number;
}

export interface KnowledgeBase {
  id: string;
  title: string;
  description?: string;
  tags?: string[];
  color?: string;
  updated_at: string;
  stats: KnowledgeBaseStats;
}

export type DocumentStatus =
  | 'uploaded'
  | 'parsing'
  | 'ocr_processing'
  | 'transcribing'
  | 'parsed'
  | 'embedding'
  | 'embedded'
  | 'extracting'
  | 'wiki_compiling'
  | 'link_building'
  | 'graph_building'
  | 'ready'
  | 'failed'
  | 'deleted';

export interface DocumentItem {
  id: string;
  knowledge_base_id: string;
  filename: string;
  original_filename: string;
  file_ext: string;
  source_type: string;
  size_bytes: number;
  status: DocumentStatus;
  error_message?: string;
  chunk_count: number;
  concept_count: number;
  relation_count: number;
  created_at: string;
  task_id?: string;
}

export interface ChunkItem {
  id: string;
  chunk_index: number;
  text: string;
  page_start?: number;
  page_end?: number;
  paragraph_start?: number;
  paragraph_end?: number;
  section_path?: string;
  source_type?: string;
  ocr_confidence?: number;
  time_start?: number;
  time_end?: number;
  bbox?: Record<string, unknown>;
}

export interface ChunkList {
  items: ChunkItem[];
  total: number;
}

export interface RelatedVkeySummary {
  id: string;
  title: string;
  slug: string;
  page_type: string;
  display_type?: string;
  relative_path: string;
  overlap_chunk_count?: number;
  source_chunk_ids?: string[];
}

export interface DocumentPreview {
  document: DocumentItem;
  raw_extract_path: string;
  raw_excerpt: string;
  chunks: ChunkItem[];
  chunk_total: number;
  related_vkeys: RelatedVkeySummary[];
}

export interface WikiPageSummary {
  id: string;
  concept_id?: string | null;
  title: string;
  slug: string;
  page_type: string;
  display_type?: string;
  page_role?: 'vkey' | 'query';
  relative_path: string;
  in_link_count: number;
  out_link_count: number;
  lint_status: string;
  source_chunk_ids: string[];
  source_document_ids?: string[];
}

export interface WikiTreeNode {
  type: 'folder' | 'page';
  id?: string;
  name: string;
  display_name?: string;
  path: string;
  children?: WikiTreeNode[];
  page?: WikiPageSummary;
}

export interface WikiPageDetail {
  id: string;
  concept_id?: string | null;
  title: string;
  slug: string;
  page_type: string;
  display_type?: string;
  page_role?: 'vkey' | 'query';
  relative_path: string;
  markdown: string;
  frontmatter: Record<string, unknown>;
  incoming_links: WikiLink[];
  outgoing_links: WikiLink[];
  sources: Citation[];
}

export interface WikiLink {
  id: string;
  source_page_id: string;
  target_page_id?: string;
  target_slug: string;
  anchor_text: string;
  link_type: string;
  wikilink: string;
  markdown_link: string;
  source_chunk_ids: string[];
  confidence: number;
  is_broken: boolean;
}

export interface GraphNode {
  id: string;
  wiki_page_id?: string | null;
  label: string;
  type: string;
  summary?: string;
  frequency: number;
  degree: number;
  weight: number;
  x: number;
  y: number;
  pinned: boolean;
  cluster_id?: string;
  label_priority: number;
}

export interface GraphEdge {
  id: string;
  wiki_link_id?: string;
  source: string;
  target: string;
  type: string;
  label: string;
  confidence: number;
  weight: number;
}

export interface GraphPayload {
  layout: { layout_id?: string; algorithm: string; version: number; scope: string };
  focused_node_id?: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  stats: { node_count: number; edge_count: number; is_sampled: boolean; query?: string; depth?: number | null; center_wiki_page_id?: string | null; empty_reason?: string | null };
}

export interface Citation {
  chunk_id: string;
  document_id?: string;
  filename?: string;
  page_start?: number;
  page_end?: number;
  time_start?: number;
  time_end?: number;
  section_path?: string;
  snippet: string;
  score?: number;
}

export interface QaResult {
  id: string;
  question: string;
  answer: string;
  insufficient: boolean;
  citations: Citation[];
  wiki_references?: Array<{ page_id: string; title: string; slug: string; excerpt: string }>;
  tool_trace?: Array<{ tool: string; status: string; count?: number; scope?: string }>;
  created_at?: string;
}

export interface QaTaskStart {
  task_id: string;
  status: string;
  progress: number;
}

export interface QaRun {
  id: string;
  task_id: string;
  status: 'queued' | 'running' | 'succeeded' | 'failed' | string;
  progress: number;
  message?: string;
  error_message?: string;
  question: string;
  qa_log_id?: string;
  result?: QaResult | null;
  created_at?: string;
  updated_at?: string;
  started_at?: string;
  finished_at?: string;
}

export interface ShareLink {
  id: string;
  knowledge_base_id?: string;
  share_token: string;
  share_url: string;
  share_path?: string;
  qr_code_url: string;
  qr_code_path?: string;
  share_scope: 'kb_overview' | 'wiki_graph' | 'graph_only';
  theme: 'default' | 'academic' | 'dark' | 'minimal';
  has_password: boolean;
  expires_at?: string;
  status: string;
  view_count: number;
  first_viewed_at?: string;
  last_viewed_at?: string;
}

export interface PublicSharePayload {
  share: ShareLink;
  knowledge_base: {
    id: string;
    title: string;
    description?: string | null;
    stats: KnowledgeBaseStats;
  };
  wiki_index: {
    root_path: string;
    pages: WikiPageSummary[];
    tree?: WikiTreeNode[];
  };
  graph: GraphPayload;
}
