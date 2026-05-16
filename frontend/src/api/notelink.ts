import { api, unwrap } from './client';
import type {
  ChunkList,
  DocumentPreview,
  DocumentItem,
  GraphPayload,
  KnowledgeBase,
  QaResult,
  QaRun,
  QaTaskStart,
  PublicSharePayload,
  ShareLink,
  User,
  WikiPageDetail,
  WikiPageSummary,
  WikiTreeNode
} from '../types/api';

export const authApi = {
  me: () => unwrap<User>(api.get('/auth/me')),
  login: (payload: { username: string; password: string }) => unwrap<{ user: User }>(api.post('/auth/login', payload)),
  register: (payload: { username: string; name: string; password: string }) => unwrap<User>(api.post('/auth/register', payload)),
  logout: () => unwrap<{ ok: boolean }>(api.post('/auth/logout'))
};

export const kbApi = {
  list: () => unwrap<KnowledgeBase[]>(api.get('/kb')),
  create: (payload: { title: string; description?: string; tags?: string[]; color?: string }) =>
    unwrap<KnowledgeBase>(api.post('/kb', payload)),
  get: (kbId: string) => unwrap<KnowledgeBase>(api.get(`/kb/${kbId}`)),
  update: (kbId: string, payload: Partial<KnowledgeBase>) => unwrap<KnowledgeBase>(api.patch(`/kb/${kbId}`, payload)),
  remove: (kbId: string) => unwrap<{ deleted: boolean }>(api.delete(`/kb/${kbId}`)),
  metrics: (kbId: string) => unwrap<KnowledgeBase['stats']>(api.get(`/kb/${kbId}/metrics`))
};

export const documentsApi = {
  list: (kbId: string) => unwrap<DocumentItem[]>(api.get(`/kb/${kbId}/documents`)),
  upload: (kbId: string, files: Array<File | { file: File; name?: string }>) => {
    const body = new FormData();
    files.forEach((entry) => {
      const file = entry instanceof File ? entry : entry.file;
      const name = entry instanceof File
        ? ((file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name)
        : (entry.name || (file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name);
      body.append('files', file, name);
    });
    return unwrap<{ documents: DocumentItem[] }>(api.post(`/kb/${kbId}/documents`, body));
  },
  retry: (documentId: string) => unwrap<{ task_id: string; status: string }>(api.post(`/documents/${documentId}/retry`)),
  preview: (documentId: string) => unwrap<DocumentPreview>(api.get(`/documents/${documentId}/preview`)),
  chunks: (documentId: string, params?: { page?: number; page_size?: number }) =>
    unwrap<ChunkList>(api.get(`/documents/${documentId}/chunks`, { params }))
};

export const wikiApi = {
  index: (kbId: string) => unwrap<{ root_path: string; pages: WikiPageSummary[]; tree: WikiTreeNode[] }>(api.get(`/kb/${kbId}/wiki`)),
  page: (pageId: string) => unwrap<WikiPageDetail>(api.get(`/wiki/pages/${encodeURIComponent(pageId)}`)),
  compile: (kbId: string) => unwrap<{ task_id: string; status: string }>(api.post(`/kb/${kbId}/wiki/compile`, { mode: 'incremental' })),
  lint: (kbId: string) => unwrap<Record<string, unknown>>(api.post(`/kb/${kbId}/wiki/lint`))
};

export const graphApi = {
  get: (kbId: string, params?: Record<string, unknown>) => unwrap<GraphPayload>(api.get(`/kb/${kbId}/graph`, { params })),
  build: (kbId: string) => unwrap<{ task_id: string; status: string }>(api.post(`/kb/${kbId}/graph/build`)),
  concept: (conceptId: string) => unwrap<Record<string, unknown>>(api.get(`/concepts/${conceptId}`)),
  relation: (relationId: string) => unwrap<Record<string, unknown>>(api.get(`/relations/${relationId}`))
};

export const qaApi = {
  ask: (kbId: string, question: string) => unwrap<QaTaskStart>(api.post(`/kb/${kbId}/qa`, { question })),
  runs: (kbId: string) => unwrap<QaRun[]>(api.get(`/kb/${kbId}/qa/runs`)),
  history: (kbId: string) => unwrap<QaResult[]>(api.get(`/kb/${kbId}/qa`))
};

export const shareApi = {
  list: (kbId: string) => unwrap<ShareLink[]>(api.get(`/kb/${kbId}/share`)),
  create: (kbId: string, payload: Partial<ShareLink> & { password?: string }) => unwrap<ShareLink>(api.post(`/kb/${kbId}/share`, payload)),
  publicGet: (token: string) => unwrap<PublicSharePayload>(api.get(`/share/${token}`)),
  publicWikiPage: (token: string, pageId: string) => unwrap<WikiPageDetail>(api.get(`/share/${token}/wiki/pages/${encodeURIComponent(pageId)}`)),
  publicGraph: (token: string, params?: Record<string, unknown>) => unwrap<GraphPayload>(api.get(`/share/${token}/graph`, { params })),
  verifyPassword: (token: string, password: string, share_nonce: string) =>
    unwrap<{ verified: boolean; expires_in: number }>(api.post(`/share/${token}/verify-password`, { password, share_nonce }))
};
