import { useQuery } from '@tanstack/react-query';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '../ui/dialog';
import { Card } from '../ui/card';
import { Badge } from '../ui/badge';
import { CheckCircle2, Loader2, AlertCircle, Clock, ArrowDown } from 'lucide-react';
import { api } from '../../api/client';

type TaskStatus = {
  task_id: string;
  status: string;
  document_id: string;
  steps?: Array<{ name: string; status: string; duration_ms?: number; tool?: string; message?: string }>;
};

export function AgentRunDialog({
  open,
  onOpenChange,
  documentId,
  documentName,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  documentId: string | null;
  documentName?: string;
}) {
  const { data } = useQuery<TaskStatus | null>({
    queryKey: ['doc-task', documentId],
    queryFn: async () => {
      if (!documentId) return null;
      const res = await api.get(`/tasks/document/${documentId}`);
      return res.data.data;
    },
    enabled: open && !!documentId,
    refetchInterval: 5000,
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl max-h-[80vh] overflow-auto">
        <DialogHeader>
          <DialogTitle>处理流水线 · Hermes Agent</DialogTitle>
          <DialogDescription>
            {documentName ? `${documentName} · llm-wiki/ingest` : '选择文件查看处理细节'}
          </DialogDescription>
        </DialogHeader>

        {data?.steps && data.steps.length > 0 ? (
          <>
            <div className="grid grid-cols-3 gap-2 text-sm">
              <Info k="Agent" v="NoteLink Ingest Agent" />
              <Info k="Skill" v="llm-wiki/ingest" />
              <Info k="Status" v={data.status} />
            </div>
            <div className="space-y-2 mt-2">
              {data.steps.map((s, i) => (
                <div key={i}>
                  <StepRow step={s} />
                  {i < data.steps!.length - 1 && (
                    <div className="ml-4 my-0.5 text-muted-foreground/50">
                      <ArrowDown className="w-3 h-3" />
                    </div>
                  )}
                </div>
              ))}
            </div>
          </>
        ) : (
          <div className="text-muted-foreground text-sm py-8 text-center">
            {documentId ? '暂无详细步骤信息' : '无运行记录'}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

function Info({ k, v }: { k: string; v: string }) {
  return (
    <div className="rounded-md bg-muted/50 px-3 py-2 text-xs">
      <div className="text-muted-foreground mb-0.5">{k}</div>
      <div className="text-foreground font-medium">{v}</div>
    </div>
  );
}

function StepRow({ step }: { step: any }) {
  const icons = {
    ready: <CheckCircle2 className="w-4 h-4 text-emerald-600" />,
    running: <Loader2 className="w-4 h-4 text-amber-600 animate-spin" />,
    queued: <Clock className="w-4 h-4 text-muted-foreground" />,
    failed: <AlertCircle className="w-4 h-4 text-rose-600" />,
    skipped: <Clock className="w-4 h-4 text-muted-foreground/50" />,
  };
  return (
    <Card className="p-3 flex items-start gap-3">
      <div className="mt-0.5">{icons[step.status as keyof typeof icons] ?? icons.queued}</div>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-foreground text-sm">{step.name}</span>
          {step.tool && <Badge variant="outline" className="text-xs">{step.tool}</Badge>}
          {step.duration_ms && (
            <span className="text-muted-foreground text-xs">{step.duration_ms}ms</span>
          )}
        </div>
        {step.message && (
          <div className="text-muted-foreground text-xs mt-0.5">{step.message}</div>
        )}
      </div>
    </Card>
  );
}
