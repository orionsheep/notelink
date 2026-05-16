import { useState } from 'react';
import { Network } from 'lucide-react';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Label } from './ui/label';
import { Card } from './ui/card';
import { authApi } from '../api/notelink';
import { apiMessage } from '../api/client';

export function Login({ onLogin }: { onLogin: () => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [username, setUsername] = useState('');
  const [name, setName] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      if (mode === 'login') {
        await authApi.login({ username, password });
      } else {
        await authApi.register({ username, name, password });
      }
      onLogin();
    } catch (err) {
      setError(apiMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-slate-50 to-indigo-50 p-6">
      <Card className="w-full max-w-md p-8">
        <div className="flex items-center gap-2 mb-6">
          <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-indigo-500 to-purple-500 flex items-center justify-center">
            <Network className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="text-foreground font-medium">NoteLink</div>
            <div className="text-muted-foreground text-xs">把资料编译为可信知识资产</div>
          </div>
        </div>

        <h1 className="text-foreground text-2xl font-medium mb-1">
          {mode === 'login' ? '欢迎回来' : '创建账号'}
        </h1>
        <p className="text-muted-foreground text-sm mb-6">
          {mode === 'login' ? '登录后继续整理你的知识库' : '使用用户名注册，开始你的第一个知识库'}
        </p>

        <form className="space-y-4" onSubmit={submit}>
          {mode === 'register' && (
            <div className="space-y-1.5">
              <Label htmlFor="name">昵称</Label>
              <Input
                id="name"
                placeholder="如何称呼你"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="username">用户名</Label>
            <Input
              id="username"
              placeholder="用户名或邮箱"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="password">密码</Label>
            <Input
              id="password"
              type="password"
              placeholder="至少 8 位"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
          {error && (
            <div className="text-rose-600 text-sm bg-rose-50 border border-rose-200 rounded-md px-3 py-2">
              {error}
            </div>
          )}
          <Button type="submit" className="w-full" disabled={loading}>
            {loading ? '请稍候…' : mode === 'login' ? '登录' : '注册并登录'}
          </Button>
        </form>

        <div className="text-center mt-5 text-sm">
          <span className="text-muted-foreground">
            {mode === 'login' ? '还没有账号？' : '已有账号？'}
          </span>
          <button
            onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError(''); }}
            className="text-indigo-600 ml-1 hover:underline"
          >
            {mode === 'login' ? '立即注册' : '去登录'}
          </button>
        </div>
      </Card>
    </div>
  );
}
