import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import * as loginApi from '@/features/auth/api/login';
import { useAuthStore } from '@/features/auth/store/useAuthStore';
import { server } from '@/test/mocks/server';

import { DEMO_ACCOUNTS } from '../DemoAccountPicker';
import { LoginForm } from '../LoginForm';

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

const { replaceMock } = vi.hoisted(() => ({
  replaceMock: vi.fn(),
}));

vi.mock('next/navigation', () => ({
  useRouter: () => ({
    replace: replaceMock,
  }),
}));

describe('LoginForm 表示・入力検証', () => {
  beforeEach(() => {
    replaceMock.mockReset();
    useAuthStore.setState({
      user: null,
      isAuthenticated: false,
      isInitialized: true,
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
  });

  it('ログインフォームが表示されること', () => {
    render(<LoginForm />);

    expect(
      screen.getByRole('heading', { name: 'タスク管理' }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText('メールアドレス')).toBeInTheDocument();
    expect(screen.getByLabelText('パスワード')).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'ログイン' }),
    ).toBeInTheDocument();
  });

  it('公開デモで管理者アカウントを選択できること', async () => {
    vi.stubEnv('NEXT_PUBLIC_DEMO_MODE', 'true');
    const user = userEvent.setup();
    render(<LoginForm />);

    const adminChoice = screen.getByRole('button', {
      name: /管理者.*2プロジェクト/,
    });
    await user.click(adminChoice);

    expect(screen.getByLabelText('メールアドレス')).toHaveValue(
      'demo-admin@example.com',
    );
    expect(screen.getByLabelText('パスワード')).toHaveValue('TicketAdmin2026!');
    expect(adminChoice).toHaveAttribute('aria-pressed', 'true');
  });

  it('公開デモで一般ユーザーを選択すると認証情報が補完され、自動送信されないこと', async () => {
    vi.stubEnv('NEXT_PUBLIC_DEMO_MODE', 'true');
    const loginRequest = vi.spyOn(loginApi, 'loginApi');
    const user = userEvent.setup();
    render(<LoginForm />);

    const adminChoice = screen.getByRole('button', { name: /管理者/ });
    const standardChoice = screen.getByRole('button', { name: /一般ユーザー/ });
    await user.click(adminChoice);
    expect(adminChoice).toHaveAttribute('aria-pressed', 'true');
    await user.click(standardChoice);

    expect(screen.getByLabelText('メールアドレス')).toHaveValue(
      'demo@example.com',
    );
    expect(screen.getByLabelText('パスワード')).toHaveValue(
      DEMO_ACCOUNTS.user.password,
    );
    expect(standardChoice).toHaveAttribute('aria-pressed', 'true');
    expect(adminChoice).toHaveAttribute('aria-pressed', 'false');
    expect(loginRequest).not.toHaveBeenCalled();
  });

  it('通常モードでデモアカウントの選択肢を表示しないこと', () => {
    vi.stubEnv('NEXT_PUBLIC_DEMO_MODE', 'false');
    render(<LoginForm />);

    expect(
      screen.queryByRole('group', { name: 'デモ用アカウント' }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: /一般ユーザー|管理者/ }),
    ).not.toBeInTheDocument();
  });

  it('ログインの応答待ちはデモアカウントを選べず、失敗後に再選択できること', async () => {
    vi.stubEnv('NEXT_PUBLIC_DEMO_MODE', 'true');
    const user = userEvent.setup();
    let completeLogin!: (response: Response) => void;
    const pendingLogin = new Promise<Response>((resolve) => {
      completeLogin = resolve;
    });
    const loginRequest = vi.fn(() => pendingLogin);
    server.use(http.post(`${API_URL}/api/auth/login`, loginRequest));
    render(<LoginForm />);

    const standardChoice = screen.getByRole('button', { name: /一般ユーザー/ });
    const adminChoice = screen.getByRole('button', { name: /管理者/ });
    await user.click(screen.getByRole('button', { name: 'ログイン' }));

    try {
      await waitFor(() => expect(loginRequest).toHaveBeenCalledTimes(1));
      expect(standardChoice).toBeDisabled();
      expect(adminChoice).toBeDisabled();
    } finally {
      completeLogin(
        HttpResponse.json(
          { errors: { email: ['ログインできませんでした。'] } },
          { status: 422 },
        ),
      );
    }

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'ログインできませんでした。',
    );
    expect(standardChoice).toBeEnabled();
    expect(adminChoice).toBeEnabled();
  });

  it('未入力の場合、エラーを表示してログインAPIを呼び出さないこと', async () => {
    const user = userEvent.setup();

    render(<LoginForm />);

    await user.click(screen.getByRole('button', { name: 'ログイン' }));

    expect(
      screen.getByText('メールアドレスを入力してください。'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('パスワードを入力してください。'),
    ).toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalled();
  });

  it('目のアイコンから入力値を保ったままパスワードを表示・非表示にできること', async () => {
    const user = userEvent.setup();
    render(<LoginForm />);
    const password = screen.getByLabelText('パスワード');
    await user.type(password, 'example123');
    const toggle = screen.getByRole('button', { name: 'パスワードを表示' });
    expect(password).toHaveAttribute('type', 'password');
    expect(toggle).toHaveAttribute('aria-pressed', 'false');
    expect(toggle.querySelector('svg')).toHaveAttribute('aria-hidden', 'true');
    expect(toggle).toHaveAttribute('type', 'button');
    await user.click(toggle);
    expect(password).toHaveAttribute('type', 'text');
    expect(password).toHaveValue('example123');
    expect(
      screen.getByRole('button', { name: 'パスワードを隠す' }),
    ).toHaveAttribute('aria-pressed', 'true');
    await user.click(toggle);
    expect(password).toHaveAttribute('type', 'password');
    expect(password).toHaveValue('example123');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('ブランドアイコンを表示してもソーシャルログインボタンの名前が変わらないこと', () => {
    render(<LoginForm />);
    for (const name of ['Googleでログイン', 'LINEでログイン']) {
      const button = screen.getByRole('button', { name });
      expect(button).toHaveAttribute('type', 'button');
      expect(button).toBeEnabled();
      expect(button.querySelector('img')).toHaveAttribute('alt', '');
      expect(button.querySelector('img')).toHaveAttribute(
        'aria-hidden',
        'true',
      );
    }
  });
});
