import { clsx } from 'clsx';
import { ButtonHTMLAttributes, HTMLAttributes, InputHTMLAttributes, ReactNode, TextareaHTMLAttributes } from 'react';

export function Button({ className, ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      className={clsx(
        'inline-flex h-9 shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-md border border-transparent bg-primary px-4 text-sm font-medium text-primary-foreground shadow-sm outline-none transition-all hover:bg-primary/90 disabled:pointer-events-none disabled:opacity-50',
        className
      )}
      {...props}
    />
  );
}

export function GhostButton({ className, ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <Button className={clsx('border-border bg-background text-foreground hover:bg-accent hover:text-accent-foreground', className)} {...props} />;
}

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={clsx('h-9 rounded-md border border-input bg-input-background px-3 text-sm text-foreground outline-none transition-[color,box-shadow] placeholder:text-muted-foreground focus:border-ring focus:ring-2 focus:ring-ring/30', className)} {...props} />;
}

export function Textarea({ className, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={clsx('min-h-24 rounded-md border border-input bg-input-background px-3 py-2 text-sm text-foreground outline-none transition-[color,box-shadow] placeholder:text-muted-foreground focus:border-ring focus:ring-2 focus:ring-ring/30', className)} {...props} />;
}

export function Card({ children, className, ...props }: HTMLAttributes<HTMLElement> & { children: ReactNode }) {
  return <section className={clsx('rounded-xl border border-border bg-card p-5 text-card-foreground shadow-sm', className)} {...props}>{children}</section>;
}

export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'good' | 'bad' | 'warn' }) {
  const tones = {
    neutral: 'bg-accent text-foreground',
    good: 'bg-moss/10 text-moss',
    bad: 'bg-signal/10 text-signal',
    warn: 'bg-yellow-100 text-yellow-800'
  };
  return <span className={clsx('inline-flex rounded-full px-2 py-1 text-xs font-semibold', tones[tone])}>{children}</span>;
}
