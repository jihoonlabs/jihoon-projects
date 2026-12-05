import { describe, expect, it } from 'vitest';

import { restoreDragPosition } from '../restoreDragPosition';

const list = (...ids: string[]) => {
  const el = document.createElement('div');
  for (const id of ids) {
    const child = document.createElement('article');
    child.dataset.ticketId = id;
    el.appendChild(child);
  }
  return el;
};

const order = (el: HTMLElement) =>
  Array.from(el.children).map((c) => (c as HTMLElement).dataset.ticketId);

describe('ドラッグ後の DOM を元の位置へ戻す', () => {
  it('同じ列で動かした場合、元の順番に戻すこと', () => {
    // a を末尾へ動かした直後の DOM: [b, c, a]
    const from = list('b', 'c', 'a');
    const item = from.children[2] as HTMLElement;

    restoreDragPosition(item, from, 0);

    expect(order(from)).toEqual(['a', 'b', 'c']);
  });

  it('別の列へ動かした場合、移動元の列に元の位置で戻すこと', () => {
    // 移動元 [a, b] から a を別の列へ動かした直後: 移動元は [b]、a は移動先にある
    const from = list('b');
    const target = list('x');
    const item = document.createElement('article');
    item.dataset.ticketId = 'a';
    target.appendChild(item);

    restoreDragPosition(item, from, 0);

    expect(order(from)).toEqual(['a', 'b']);
    expect(order(target)).toEqual(['x']);
  });

  it('末尾にあったカードは末尾に戻すこと', () => {
    // c を先頭へ動かした直後の DOM: [c, a, b]
    const from = list('c', 'a', 'b');
    const item = from.children[0] as HTMLElement;

    restoreDragPosition(item, from, 2);

    expect(order(from)).toEqual(['a', 'b', 'c']);
  });
});
