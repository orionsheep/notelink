import { useRef, useState } from 'react';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter,
} from '../ui/dialog';
import { Button } from '../ui/button';
import { Card } from '../ui/card';
import { Progress } from '../ui/progress';
import { Upload, FileText, Image as ImageIcon, Music, X, AlertCircle, CheckCircle2, FolderOpen } from 'lucide-react';
import { documentsApi } from '../../api/notelink';
import { apiMessage } from '../../api/client';

const ACCEPTED = ['.pdf', '.doc', '.docx', '.md', '.markdown', '.txt', '.png', '.jpg', '.jpeg', '.webp', '.mp3', '.m4a', '.wav', '.aac'];
const MAX_DOC_MB = 20;
const MAX_AUDIO_MB = 100;
const MAX_FILES = 120;

type UploadCandidate = {
  file: File;
  displayName: string;
};

type FileSystemEntryLike = {
  name: string;
  isFile: boolean;
  isDirectory: boolean;
};

type FileSystemFileEntryLike = FileSystemEntryLike & {
  file: (success: (file: File) => void, error?: (err: DOMException) => void) => void;
};

type FileSystemDirectoryEntryLike = FileSystemEntryLike & {
  createReader: () => {
    readEntries: (success: (entries: FileSystemEntryLike[]) => void, error?: (err: DOMException) => void) => void;
  };
};

type Item = {
  id: string;
  file: File;
  displayName: string;
  kind: 'doc' | 'image' | 'audio';
  status: 'queued' | 'uploading' | 'ready' | 'rejected';
  progress: number;
  error?: string;
};

function classify(ext: string): 'doc' | 'image' | 'audio' | null {
  if (['.pdf', '.doc', '.docx', '.md', '.markdown', '.txt'].includes(ext)) return 'doc';
  if (['.png', '.jpg', '.jpeg', '.webp'].includes(ext)) return 'image';
  if (['.mp3', '.m4a', '.wav', '.aac'].includes(ext)) return 'audio';
  return null;
}

function iconFor(kind: Item['kind']) {
  if (kind === 'image') return ImageIcon;
  if (kind === 'audio') return Music;
  return FileText;
}

const collator = new Intl.Collator('zh-Hans-CN', { numeric: true, sensitivity: 'base' });

function fileDisplayName(file: File) {
  return (file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name;
}

function isSystemFile(name: string) {
  return name.split('/').some((part) => part === '.DS_Store' || part.startsWith('._'));
}

async function readFileEntry(entry: FileSystemFileEntryLike, path: string): Promise<UploadCandidate[]> {
  return new Promise((resolve, reject) => {
    entry.file(
      (file) => resolve([{ file, displayName: path }]),
      (err) => reject(err)
    );
  });
}

async function readDirectoryEntry(entry: FileSystemDirectoryEntryLike, path: string): Promise<UploadCandidate[]> {
  const reader = entry.createReader();
  const children: FileSystemEntryLike[] = [];
  while (true) {
    const batch = await new Promise<FileSystemEntryLike[]>((resolve, reject) => {
      reader.readEntries(resolve, reject);
    });
    if (!batch.length) break;
    children.push(...batch);
  }
  const nested = await Promise.all(children.map((child) => readEntryFiles(child, `${path}/${child.name}`)));
  return nested.flat();
}

async function readEntryFiles(entry: FileSystemEntryLike, path: string): Promise<UploadCandidate[]> {
  if (entry.isFile) return readFileEntry(entry as FileSystemFileEntryLike, path);
  if (entry.isDirectory) return readDirectoryEntry(entry as FileSystemDirectoryEntryLike, path);
  return [];
}

async function readDroppedFiles(dataTransfer: DataTransfer): Promise<UploadCandidate[]> {
  const entries: FileSystemEntryLike[] = [];
  for (const item of Array.from(dataTransfer.items)) {
    const entry = (item as DataTransferItem & { webkitGetAsEntry?: () => FileSystemEntryLike | null })
      .webkitGetAsEntry?.();
    if (entry) entries.push(entry);
  }
  if (entries.length) {
    const nested = await Promise.all(entries.map((entry) => readEntryFiles(entry, entry.name)));
    return nested.flat();
  }
  return Array.from(dataTransfer.files).map((file) => ({ file, displayName: fileDisplayName(file) }));
}

export function UploadDialog({
  open,
  onOpenChange,
  kbId,
  onUploaded,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  kbId: string;
  onUploaded?: () => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const folderInputRef = useRef<HTMLInputElement>(null);
  const [items, setItems] = useState<Item[]>([]);
  const [dragOver, setDragOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');

  const add = (files: FileList | File[] | UploadCandidate[]) => {
    const arr = Array.from(files as ArrayLike<File | UploadCandidate>)
      .map((entry) => entry instanceof File ? { file: entry, displayName: fileDisplayName(entry) } : entry)
      .filter((entry) => !isSystemFile(entry.displayName))
      .sort((a, b) => collator.compare(a.displayName, b.displayName));
    const next: Item[] = [];
    for (const { file, displayName } of arr) {
      const ext = `.${displayName.split('.').pop()?.toLowerCase()}`;
      const kind = classify(ext);
      let error: string | undefined;
      if (!kind) error = '不支持的格式';
      else if (kind === 'audio' && file.size > MAX_AUDIO_MB * 1024 * 1024) error = `音频不能超过 ${MAX_AUDIO_MB}MB`;
      else if (kind !== 'audio' && file.size > MAX_DOC_MB * 1024 * 1024) error = `文档/图片不能超过 ${MAX_DOC_MB}MB`;
      next.push({
        id: `${Date.now()}-${displayName}-${Math.random()}`,
        file,
        displayName,
        kind: kind ?? 'doc',
        status: error ? 'rejected' : 'queued',
        progress: 0,
        error,
      });
    }
    if (!next.length) {
      setUploadError('没有发现可上传的文件');
      return;
    }
    setUploadError('');
    setItems((s) => {
      const merged = [...s, ...next];
      if (merged.length > MAX_FILES) {
        setUploadError(`单批最多 ${MAX_FILES} 个文件，已保留前 ${MAX_FILES} 个`);
        return merged.slice(0, MAX_FILES);
      }
      return merged;
    });
  };

  const startUpload = async () => {
    const queued = items.filter((i) => i.status === 'queued');
    if (!queued.length) return;
    setUploading(true);
    setUploadError('');

    const tickIds: Record<string, ReturnType<typeof setInterval>> = {};
    queued.forEach((it) => {
      setItems((s) => s.map((x) => x.id === it.id ? { ...x, status: 'uploading' } : x));
      tickIds[it.id] = setInterval(() => {
        setItems((s) => s.map((x) => {
          if (x.id !== it.id || x.status !== 'uploading') return x;
          const np = Math.min(90, x.progress + 6 + Math.random() * 8);
          return { ...x, progress: np };
        }));
      }, 200);
    });

    try {
      await documentsApi.upload(kbId, queued.map((i) => ({ file: i.file, name: i.displayName })));
      queued.forEach((it) => {
        clearInterval(tickIds[it.id]);
        setItems((s) => s.map((x) => x.id === it.id ? { ...x, progress: 100, status: 'ready' } : x));
      });
      onUploaded?.();
      setTimeout(() => {
        setItems([]);
        onOpenChange(false);
      }, 1200);
    } catch (err) {
      queued.forEach((it) => clearInterval(tickIds[it.id]));
      setUploadError(apiMessage(err));
      setItems((s) => s.map((x) => x.status === 'uploading' ? { ...x, status: 'queued', progress: 0 } : x));
    } finally {
      setUploading(false);
    }
  };

  const queuedCount = items.filter((i) => i.status === 'queued').length;
  const rejectedCount = items.filter((i) => i.status === 'rejected').length;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>上传资料</DialogTitle>
          <DialogDescription>
            支持 PDF / DOC / DOCX / MD / TXT / 图片 / 音频 · 文档 ≤ 20MB · 音频 ≤ 100MB · 单批最多 {MAX_FILES} 个文件
          </DialogDescription>
        </DialogHeader>

        <div
          onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
          onDragLeave={() => setDragOver(false)}
          onDrop={async (e) => {
            e.preventDefault();
            setDragOver(false);
            add(await readDroppedFiles(e.dataTransfer));
          }}
          onClick={() => inputRef.current?.click()}
          className={`rounded-lg border-2 border-dashed p-8 text-center cursor-pointer transition ${dragOver ? 'border-indigo-500 bg-indigo-50' : 'border-border hover:bg-accent/30'}`}
        >
          <div className="w-12 h-12 mx-auto rounded-full bg-accent flex items-center justify-center mb-3">
            <Upload className="w-5 h-5 text-muted-foreground" />
          </div>
          <div className="text-foreground mb-1">拖拽文件或文件夹到此处</div>
          <div className="text-muted-foreground text-xs">
            扫描 PDF / 图片自动 OCR · 音频自动 ASR · 经 Hermes 编译为 LLM Wiki
          </div>
          <div className="mt-4 flex justify-center gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={(e) => { e.stopPropagation(); inputRef.current?.click(); }}
            >
              <Upload className="w-4 h-4 mr-2" />
              选择文件
            </Button>
            <Button
              type="button"
              variant="outline"
              onClick={(e) => { e.stopPropagation(); folderInputRef.current?.click(); }}
            >
              <FolderOpen className="w-4 h-4 mr-2" />
              选择文件夹
            </Button>
          </div>
          <input
            ref={inputRef}
            type="file"
            multiple
            accept={ACCEPTED.join(',')}
            className="hidden"
            onChange={(e) => {
              if (e.target.files) add(e.target.files);
              e.currentTarget.value = '';
            }}
          />
          <input
            ref={folderInputRef}
            type="file"
            multiple
            accept={ACCEPTED.join(',')}
            className="hidden"
            onChange={(e) => {
              if (e.target.files) add(e.target.files);
              e.currentTarget.value = '';
            }}
            {...({ webkitdirectory: '', directory: '' } as Record<string, string>)}
          />
        </div>

        {items.length > 0 && (
          <div className="space-y-2 max-h-64 overflow-auto">
            {items.map((it) => {
              const Icon = iconFor(it.kind);
              return (
                <Card key={it.id} className="p-2.5 flex items-center gap-3">
                  <div className="w-8 h-8 rounded-md bg-accent flex items-center justify-center shrink-0">
                    <Icon className="w-4 h-4 text-muted-foreground" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="text-foreground text-sm truncate">{it.displayName}</span>
                      <span className="text-muted-foreground text-xs">{(it.file.size / 1024 / 1024).toFixed(2)} MB</span>
                    </div>
                    {it.status === 'rejected' && (
                      <div className="text-rose-600 text-xs flex items-center gap-1 mt-0.5">
                        <AlertCircle className="w-3 h-3" />{it.error}
                      </div>
                    )}
                    {it.status === 'uploading' && (
                      <div className="flex items-center gap-2 mt-1">
                        <Progress value={it.progress} className="h-1 flex-1" />
                        <span className="text-muted-foreground text-xs">{Math.round(it.progress)}%</span>
                      </div>
                    )}
                    {it.status === 'ready' && (
                      <div className="text-emerald-600 text-xs flex items-center gap-1 mt-0.5">
                        <CheckCircle2 className="w-3 h-3" />已上传，进入解析队列
                      </div>
                    )}
                    {it.status === 'queued' && <div className="text-muted-foreground text-xs mt-0.5">等待上传</div>}
                  </div>
                  <button
                    onClick={() => setItems((s) => s.filter((x) => x.id !== it.id))}
                    className="p-1 text-muted-foreground hover:text-foreground"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </Card>
              );
            })}
          </div>
        )}

        {uploadError && <div className="text-rose-600 text-sm">{uploadError}</div>}

        <div className="text-xs text-muted-foreground">
          {items.length}/{MAX_FILES} 文件 · {queuedCount} 待上传 · {rejectedCount} 被拒绝
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>取消</Button>
          <Button onClick={startUpload} disabled={queuedCount === 0 || uploading}>
            {uploading ? '上传中…' : '开始上传'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
