import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { signInAs } from '~/test/auth/signInAs';
import { apiUrl } from '~/test/mocks/apiUrl';
import { overrideApi } from '~/test/mocks/overrideApi';

import { TicketApiError } from '../apiErrors';
import { BOARD_CHANGED_MESSAGE, useTicketMoveApi } from '../ticketMoveApi';
import { ticketFixture } from './ticketFixture';

describe('チケットの移動 API', () => {
  it('status・position・board_version を snake_case で送り、新しいボード版番号を返すこと', async () => {
    signInAs();
    let sent: unknown;
    overrideApi(
      http.patch(apiUrl('/api/tickets/1/move'), async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json({
          data: ticketFixture({ id: '1', status: 'DONE', position: 2 }),
          board_version: 8,
        });
      }),
    );

    const result = await useTicketMoveApi().moveTicket('1', {
      status: 'DONE',
      position: 2,
      boardVersion: 7,
    });

    expect(sent).toEqual({ status: 'DONE', position: 2, board_version: 7 });
    expect(result.boardVersion).toBe(8);
    expect(result.ticket.status).toBe('DONE');
  });

  it('409 はボードが変わったことを示す失敗として返すこと', async () => {
    signInAs();
    overrideApi(
      http.patch(apiUrl('/api/tickets/1/move'), () =>
        HttpResponse.json(
          { message: 'The ticket board has changed.' },
          { status: 409 },
        ),
      ),
    );

    const failure = await useTicketMoveApi()
      .moveTicket('1', { status: 'TODO', position: 0, boardVersion: 1 })
      .catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(TicketApiError);
    expect((failure as TicketApiError).status).toBe(409);
    expect((failure as Error).message).toBe(BOARD_CHANGED_MESSAGE);
  });

  it('board_version が無い応答は形式不正として失敗すること', async () => {
    signInAs();
    overrideApi(
      http.patch(apiUrl('/api/tickets/1/move'), () =>
        HttpResponse.json({ data: ticketFixture({ id: '1' }) }),
      ),
    );

    await expect(
      useTicketMoveApi().moveTicket('1', {
        status: 'TODO',
        position: 0,
        boardVersion: 1,
      }),
    ).rejects.toThrow('応答形式');
  });
});
