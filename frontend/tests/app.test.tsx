import { describe, expect, it, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type React from 'react';
import { apiMessage } from '../src/api/client';
import { ContentPanel } from '../src/components/Workspace';
import type { WikiPageDetail, WikiPageSummary } from '../src/types/api';

vi.mock('../src/api/notelink', () => ({
  authApi: {
    login: vi.fn(),
    register: vi.fn(),
    me: vi.fn(async () => ({ id: 'user_1', username: 'notelink_demo', name: 'Demo User' })),
    logout: vi.fn()
  },
  kbApi: {
    list: vi.fn(async () => []),
    create: vi.fn()
  }
}));

function wrap(ui: React.ReactElement) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

describe('NoteLink frontend', () => {
  it('extracts API error message', () => {
    const message = apiMessage({ response: { data: { error: { message: 'VALIDATION_ERROR' } } } });
    expect(message).toBe('VALIDATION_ERROR');
  });

  it('falls back to default error message', () => {
    const message = apiMessage({});
    expect(typeof message).toBe('string');
    expect(message.length).toBeGreaterThan(0);
  });

  it('renders wiki markdown tables and clickable wikilinks', async () => {
    const onSelectPage = vi.fn();
    const pages: WikiPageSummary[] = [
      {
        id: 'wiki_current',
        title: '当前页面',
        slug: 'current',
        page_type: 'concept',
        relative_path: 'concepts/current.md',
        in_link_count: 0,
        out_link_count: 1,
        lint_status: 'ok',
        source_chunk_ids: ['chk_1']
      },
      {
        id: 'wiki_target',
        title: '目标页面',
        slug: 'target',
        page_type: 'concept',
        relative_path: 'concepts/target.md',
        in_link_count: 1,
        out_link_count: 0,
        lint_status: 'ok',
        source_chunk_ids: ['chk_2']
      }
    ];
    const selectedPage: WikiPageDetail = {
      id: 'wiki_current',
      title: '当前页面',
      slug: 'current',
      page_type: 'concept',
      relative_path: 'concepts/current.md',
      markdown: [
        '---',
        'title: 当前页面',
        '---',
        '',
        '| 字段 | 值 |',
        '| --- | --- |',
        '| 链接 | [[目标页面]] |'
      ].join('\n'),
      frontmatter: {},
      incoming_links: [],
      outgoing_links: [],
      sources: []
    };

    wrap(
      <ContentPanel
        pages={pages}
        selectedPage={selectedPage}
        selectedPageId={selectedPage.id}
        onSelectPage={onSelectPage}
        onCompile={vi.fn()}
      />
    );

    const table = screen.getByRole('table');
    expect(table).toBeInTheDocument();
    expect(screen.getByRole('columnheader', { name: '字段' })).toBeInTheDocument();
    await userEvent.click(within(table).getByRole('button', { name: '目标页面' }));
    expect(onSelectPage).toHaveBeenCalledWith('wiki_target');
  });

  it('does not show stale wiki content when the current page is cleared', () => {
    wrap(
      <ContentPanel
        pages={[
          {
            id: 'wiki_current',
            title: '当前页面',
            slug: 'current',
            page_type: 'concept',
            relative_path: 'concepts/current.md',
            in_link_count: 0,
            out_link_count: 0,
            lint_status: 'ok',
            source_chunk_ids: []
          }
        ]}
        selectedPage={null}
        selectedPageId={null}
        emptyMessage="这个文件还没有直接关联的 Wiki 页面"
        onSelectPage={vi.fn()}
        onCompile={vi.fn()}
      />
    );

    expect(screen.getByText('这个文件还没有直接关联的 Wiki 页面')).toBeInTheDocument();
    expect(screen.queryByText('当前页面', { selector: 'h1' })).not.toBeInTheDocument();
  });
});
